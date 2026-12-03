#!/usr/bin/env python3
"""
wt_artifacts.py — keep the dashboard's Artifacts module in step with the
claude.ai artifacts (published pages) you make, grouped by project.

Data lives in your data repo at modules/artifacts/data.json and is written
with a compare-and-swap loop (same pattern as wt_tasks.py), so a write made
at the same moment elsewhere is never lost.

Usage:
  wt_artifacts.py list [--project P]
  wt_artifacts.py add --project P --title T --url URL [--slug S] [--icon I]
                      [--shared private|users|org|public] [--note N] [--date YYYY-MM-DD]
  wt_artifacts.py edit <slug|url|title> [--project P] [--title T] [--url URL]
                      [--icon I] [--shared ...] [--note N]
  wt_artifacts.py remove <slug|url|title>
  wt_artifacts.py import <file.tsv>     # columns: project, title, url, slug, icon, shared, note, date

`add` with a url or slug that already exists updates that entry instead of
adding a duplicate.
"""

import argparse
import base64
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DP_DIR = Path.home() / "Documents" / "DevPlatform"
CONFIG_PATH = DP_DIR / "config.json"
DATA_PATH_IN_REPO = "modules/artifacts/data.json"
GITHUB_API = "https://api.github.com"
SHARED_VALUE_SET = {"private", "users", "org", "public"}


class ArtifactRegistryError(Exception):
    pass


# ---------------------------------------------------------------- config + API

def load_config() -> dict:
    if not CONFIG_PATH.exists():
        raise ArtifactRegistryError(f"No config at {CONFIG_PATH}")
    return json.loads(CONFIG_PATH.read_text())


def data_repo_and_token(config: dict):
    platformConfig = config.get("platform", {})
    remoteUrl = platformConfig.get("remote_data_repo") or ""
    repoMatch = re.search(r"github\.com[/:]([^/]+/[^/.]+?)(?:\.git)?$", remoteUrl)
    if not repoMatch:
        raise ArtifactRegistryError("config.json platform.remote_data_repo is missing — no data repo to write to.")
    githubToken = platformConfig.get("github_token")
    if not githubToken:
        raise ArtifactRegistryError("config.json platform.github_token is missing.")
    return repoMatch.group(1), githubToken


def github_request(method: str, url: str, githubToken: str, body: dict = None):
    requestHeaderMap = {
        "Authorization": f"Bearer {githubToken}",
        "Accept": "application/vnd.github+json",
        "Cache-Control": "no-cache",
        "User-Agent": "worktrace-cli-wt_artifacts",
    }
    payloadBytes = None
    if body is not None:
        payloadBytes = json.dumps(body).encode()
        requestHeaderMap["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=payloadBytes, method=method, headers=requestHeaderMap)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as httpError:
        errorBodyText = httpError.read().decode(errors="replace")
        return httpError.code, {"message": errorBodyText[:300]}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def empty_model(config: dict) -> dict:
    platformConfig = config.get("platform", {})
    return {
        "schema_version": 1,
        "user_id": platformConfig.get("user_id", "unknown"),
        "display_name": platformConfig.get("display_name", ""),
        "updated_at": now_iso(),
        "artifacts": [],
    }


def read_registry_file(config: dict):
    """Return (dataModel, blobSha or None)."""
    dataRepo, githubToken = data_repo_and_token(config)
    url = f"{GITHUB_API}/repos/{dataRepo}/contents/{DATA_PATH_IN_REPO}?ref=main&_={int(time.time() * 1000)}"
    statusCode, responseBody = github_request("GET", url, githubToken)
    if statusCode == 404:
        return empty_model(config), None
    if statusCode != 200:
        raise ArtifactRegistryError(f"GitHub read failed: HTTP {statusCode} {responseBody.get('message', '')}")
    dataModel = json.loads(base64.b64decode(responseBody["content"]).decode())
    dataModel.setdefault("artifacts", [])
    return dataModel, responseBody["sha"]


def apply_and_save(config: dict, mutationFn, commitMessage: str, maxAttemptCount: int = 5):
    """Compare-and-swap loop: re-reads and re-applies mutationFn after a conflict."""
    dataRepo, githubToken = data_repo_and_token(config)
    url = f"{GITHUB_API}/repos/{dataRepo}/contents/{DATA_PATH_IN_REPO}"
    for attemptNumber in range(1, maxAttemptCount + 1):
        dataModel, blobSha = read_registry_file(config)
        mutationResult = mutationFn(dataModel)
        dataModel["updated_at"] = now_iso()
        contentText = json.dumps(dataModel, indent=2, ensure_ascii=False) + "\n"
        requestBody = {
            "message": commitMessage,
            "content": base64.b64encode(contentText.encode()).decode(),
            "branch": "main",
        }
        if blobSha:
            requestBody["sha"] = blobSha
        statusCode, responseBody = github_request("PUT", url, githubToken, requestBody)
        if statusCode in (200, 201):
            return mutationResult
        if statusCode in (409, 422) and attemptNumber < maxAttemptCount:
            time.sleep(0.6 * attemptNumber)
            continue
        raise ArtifactRegistryError(f"GitHub write failed: HTTP {statusCode} {responseBody.get('message', '')}")
    raise ArtifactRegistryError("Gave up after repeated write conflicts.")


# ---------------------------------------------------------------- model helpers

def slug_from_url(artifactUrl: str) -> str:
    urlMatch = re.search(r"/artifact/([A-Za-z0-9-]+)", artifactUrl or "")
    return urlMatch.group(1) if urlMatch else ""


def find_artifact(dataModel: dict, artifactReference: str):
    referenceText = (artifactReference or "").strip()
    referenceSlug = slug_from_url(referenceText) or referenceText
    for artifact in dataModel["artifacts"]:
        if referenceSlug and referenceSlug in (artifact.get("slug"), slug_from_url(artifact.get("url", ""))):
            return artifact
    lowerReference = referenceText.lower()
    titleMatchList = [artifact for artifact in dataModel["artifacts"] if artifact.get("title", "").lower() == lowerReference]
    if len(titleMatchList) == 1:
        return titleMatchList[0]
    if len(titleMatchList) > 1:
        raise ArtifactRegistryError(f"Several artifacts are titled '{referenceText}' — use the url instead.")
    return None


def validate_shared(sharedValue):
    if sharedValue is not None and sharedValue not in SHARED_VALUE_SET:
        raise ArtifactRegistryError(f"--shared must be one of {sorted(SHARED_VALUE_SET)}")


def upsert_artifact(dataModel: dict, fieldMap: dict) -> str:
    """Add, or update the entry with the same slug/url. Returns 'added' or 'updated'."""
    fieldMap = {fieldName: fieldValue for fieldName, fieldValue in fieldMap.items() if fieldValue not in (None, "")}
    if not fieldMap.get("slug"):
        fieldMap["slug"] = slug_from_url(fieldMap.get("url", ""))
    existingArtifact = find_artifact(dataModel, fieldMap.get("slug") or fieldMap.get("url", ""))
    if existingArtifact:
        existingArtifact.update(fieldMap)
        existingArtifact["updated_at"] = now_iso()
        return "updated"
    newArtifact = {
        "slug": fieldMap.get("slug", ""),
        "title": fieldMap["title"],
        "url": fieldMap["url"],
        "project": fieldMap["project"],
        "icon": fieldMap.get("icon", ""),
        "shared": fieldMap.get("shared", "private"),
        "note": fieldMap.get("note", ""),
        "published_at": fieldMap.get("published_at") or now_iso()[:10],
        "updated_at": now_iso(),
    }
    dataModel["artifacts"].append(newArtifact)
    return "added"


# ---------------------------------------------------------------- commands

def command_list(config: dict, arguments):
    dataModel, _ = read_registry_file(config)
    artifactList = dataModel["artifacts"]
    if arguments.project:
        artifactList = [artifact for artifact in artifactList if artifact.get("project", "").lower() == arguments.project.lower()]
    projectVsArtifactListMap = {}
    for artifact in artifactList:
        projectVsArtifactListMap.setdefault(artifact.get("project") or "Other", []).append(artifact)
    for projectName in sorted(projectVsArtifactListMap):
        print(f"\n{projectName} ({len(projectVsArtifactListMap[projectName])})")
        for artifact in sorted(projectVsArtifactListMap[projectName], key=lambda item: item.get("published_at", ""), reverse=True):
            print(f"  {artifact.get('published_at', ''):10}  {artifact['title']}  [{artifact.get('shared', 'private')}]  {artifact['url']}")
    print(f"\n{len(artifactList)} artifact(s)")


def command_add(config: dict, arguments):
    validate_shared(arguments.shared)
    fieldMap = {
        "project": arguments.project, "title": arguments.title, "url": arguments.url,
        "slug": arguments.slug, "icon": arguments.icon, "shared": arguments.shared,
        "note": arguments.note, "published_at": arguments.date,
    }
    outcome = apply_and_save(config, lambda dataModel: upsert_artifact(dataModel, fieldMap),
                             f"artifacts: add {arguments.title}")
    print(f"✓ {outcome}: {arguments.title} → {arguments.project}")


def command_edit(config: dict, arguments):
    validate_shared(arguments.shared)

    def mutate(dataModel):
        artifact = find_artifact(dataModel, arguments.reference)
        if not artifact:
            raise ArtifactRegistryError(f"No artifact matches '{arguments.reference}'")
        for fieldName in ("project", "title", "url", "icon", "shared", "note"):
            fieldValue = getattr(arguments, fieldName)
            if fieldValue is not None:
                artifact[fieldName] = fieldValue
        artifact["updated_at"] = now_iso()
        return artifact["title"]

    editedTitle = apply_and_save(config, mutate, f"artifacts: edit {arguments.reference}")
    print(f"✓ updated: {editedTitle}")


def command_remove(config: dict, arguments):
    def mutate(dataModel):
        artifact = find_artifact(dataModel, arguments.reference)
        if not artifact:
            raise ArtifactRegistryError(f"No artifact matches '{arguments.reference}'")
        dataModel["artifacts"].remove(artifact)
        return artifact["title"]

    removedTitle = apply_and_save(config, mutate, f"artifacts: remove {arguments.reference}")
    print(f"✓ removed from the dashboard list: {removedTitle} (the artifact itself is untouched)")


def command_import(config: dict, arguments):
    rowList = []
    with open(arguments.file, newline="", encoding="utf-8") as importFile:
        for row in csv.DictReader(importFile, delimiter="\t"):
            if not (row.get("project") and row.get("title") and row.get("url")):
                continue
            validate_shared(row.get("shared") or None)
            rowList.append({
                "project": row["project"], "title": row["title"], "url": row["url"],
                "slug": row.get("slug"), "icon": row.get("icon"), "shared": row.get("shared"),
                "note": row.get("note"), "published_at": row.get("date"),
            })

    def mutate(dataModel):
        outcomeList = [upsert_artifact(dataModel, fieldMap) for fieldMap in rowList]
        return outcomeList.count("added"), outcomeList.count("updated")

    addedCount, updatedCount = apply_and_save(config, mutate, f"artifacts: import {len(rowList)} rows")
    print(f"✓ imported {len(rowList)} rows: {addedCount} added, {updatedCount} updated")


def main():
    parser = argparse.ArgumentParser(description="Artifacts module registry for the WorkTrace dashboard")
    subparsers = parser.add_subparsers(dest="command", required=True)

    listParser = subparsers.add_parser("list")
    listParser.add_argument("--project")

    addParser = subparsers.add_parser("add")
    addParser.add_argument("--project", required=True)
    addParser.add_argument("--title", required=True)
    addParser.add_argument("--url", required=True)
    addParser.add_argument("--slug")
    addParser.add_argument("--icon")
    addParser.add_argument("--shared")
    addParser.add_argument("--note")
    addParser.add_argument("--date", help="published date YYYY-MM-DD (default today)")

    editParser = subparsers.add_parser("edit")
    editParser.add_argument("reference")
    for fieldName in ("project", "title", "url", "icon", "shared", "note"):
        editParser.add_argument(f"--{fieldName}")

    removeParser = subparsers.add_parser("remove")
    removeParser.add_argument("reference")

    importParser = subparsers.add_parser("import")
    importParser.add_argument("file")

    arguments = parser.parse_args()
    commandMap = {"list": command_list, "add": command_add, "edit": command_edit,
                  "remove": command_remove, "import": command_import}
    try:
        commandMap[arguments.command](load_config(), arguments)
    except ArtifactRegistryError as registryError:
        print(f"✗ {registryError}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
