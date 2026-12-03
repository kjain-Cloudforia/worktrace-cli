# WorkTrace platform rules (shared)

**Source of truth:** this file in `worktrace-cli/CLAUDE.shared.md`. Every teammate's `~/.claude/CLAUDE.md` carries an auto-injected copy of these rules inside the WORKTRACE-managed block (a pair of HTML-comment marker lines bracketing this content). Admin (Kashish) edits this file in the repo, commits, pushes — teammates' next auto-sync pulls and re-injects automatically.

Personal rules + stack-specific stuff (e.g. Salesforce verification queries, individual communication style) stay outside the managed block in each teammate's user-level CLAUDE.md and are never touched by this sync.

---

## Work hours

**Read the shift from `~/Documents/DevPlatform/config.json` on every relevant request — never hardcode a timezone.** Phase 5j made this per-user so teammates in different timezones / on different schedules coexist cleanly under one shared Claude account.

- **Authoritative source:** `~/Documents/DevPlatform/config.json`:
  - `modules.timesheet.work_hours.start` and `.end` — HH:MM (24-hour), local to the user's timezone.
  - `platform.timezone` — IANA name (e.g. `Asia/Kolkata`, `America/Los_Angeles`, `Europe/London`, `UTC`).
- **Cross-midnight shifts:** when `end < start`, the shift spans midnight (e.g. `14:00 → 05:00`). The work day's calendar label is the start-day, not the end-day.
- **Whenever computing "today", "yesterday", "this week"** for timesheets, status reports, or "what did we do" recaps — always use the shift boundaries from `config.json`. Never UTC midnight, never calendar midnight, never assume a timezone.
- **Fallback:** if `config.json` is missing or doesn't have these fields, abort the calculation and ask the user to confirm their shift. Don't guess.
- **Dashboard-side copy:** each user's `work_shift` also lives on their `worktrace-auth/users/<u>.json` record (set via the dashboard's "Edit shift" modal). `config.json` is the laptop's source of truth; the auto-sync pulls dashboard changes down. If they look out of sync, surface that to the user.

## Timesheet — canonical location + format

- **Canonical path:** `~/Documents/DevPlatform/modules/timesheet/timesheet.md`. Never create local-project copies.
- **Format:** weekly sections (Mon–Sun), one entry per work day, project sub-headers, bullet points.
- **Project sub-header format:** `**Project: <Company Name> (<Friendly Name>)**` — the official company/org name, followed by the friendly alias from `config.json`'s `project_detection.company_to_project` in parens. If no friendly alias exists, drop the parens. This makes a non-technical reader recognise both the legal entity and the internal nickname at a glance.

## Timesheet — writing style

**Non-technical, expansive, outcome-focused.** Each entry should read like an internal weekly status the user could forward to a client without editing.

- **Audience is a non-coder reader** (PM, team lead, client, future-self skimming). Stack-domain terms common in the user's daily work are fine; deeper platform jargon (class names, internal field API names, component/handler names, framework specifics) is not.
- **Each bullet expands to 2–4 lines** (more when warranted) explaining *what changed and why* in plain language — not just *what* was touched.
- **Numbers when they matter** (record counts, user counts, deploy counts).
- **Include rationale where non-obvious** (e.g. "previously the field was hardcoded, so any rename in Setup required a redeploy — now it reads from the org at page-load time").
- **Inclusion test ("did we actually change anything?"):** an item belongs in the timesheet only if the work day produced a **change with a deliverable** — a deploy, an admin action that mutated production state (user/perm-set provisioning, debug traces, picklist edits, etc.), or a tangible artifact (decision recorded, finished investigation that informed a deploy). **Do NOT include items just because we looked at them, retrieved them, or referenced them.** Touching a local file isn't a change; landing a modification in the system is. If unsure — ask the user, don't speculate.
- **Verb accuracy ("built/created" vs "modified/updated"):** reserve *built/created/new* for artifacts genuinely created during this work day; everything else is *updated, modified, enhanced, refactored, added X to existing Y, fixed*. **How to verify:** check the artifact's creation timestamp in the system of record (not the local repo — local files can be retrieved any time and don't reflect production lineage). If created-time falls inside the current work-day window → genuinely new. Otherwise pre-existing → modification. Specific verification queries are stack-specific and live in each teammate's user-level CLAUDE.md.
- **Exclude Claude-meta work from the timesheet:** edits to `~/.claude/CLAUDE.md`, this `CLAUDE.shared.md`, project-scoped memory files in `~/.claude/projects/*/memory/`, MEMORY.md indices, `~/Documents/DevPlatform/PROJECT_NOTES.md`, or other AI-assistant config/workflow rules are NOT timesheet entries. They're internal to the assistant's behavior, not client-deliverable work. Same applies to rewriting the timesheet itself for clarity — that's editorial, not work-product. Mention them only if explicitly asked.
- **Meetings are the one exception to the inclusion test.** Meetings from the evidence file's `Meetings (Google Calendar)` section are logged even though they don't change a system. Each carries an auto-matched `→ Project` (from title keywords / client attendee domain). Log them **under that project** as one line — e.g. `- Meetings: Daily Internal Sync (30m), Configuration Connect (60m)`. **Use each meeting's exact calendar title** (you may add context after the duration, e.g. `To discuss case 474526743 (30m) — call with Salesforce Support`) — the Calendar dashboard module matches meetings to timesheet lines by title, so a paraphrased title shows as "not logged". Mark tentative ones `(tentative)`; log overlapping accepted meetings as-is. Only meetings listed in the evidence count — never add one from memory.
  - **`→ UNASSIGNED` meetings: ask the user before writing that day's bullets** — even during the proactive shift sync (this is the one question allowed there). Use `AskUserQuestion`, one question per meeting (title, day, time), options = the user's most likely projects + `Internal (no project)`; batch up to 4 per call. Most meetings belong to a project, so don't default to Internal without asking.
  - **Remember the answer for recurring meetings** (`[recurring]` in the evidence): run `python3 ~/Documents/DevPlatform/scripts/wt_calendar.py map "<title>" "<Project|Internal>"` so the series is never asked again. One-off meetings: just place them, don't save a mapping. If the user says a meeting should never be logged: `wt_calendar.py skip "<title>"`.
  - Meetings answered `Internal` go on one `- Internal meetings: …` line at the end of that day.
  - **Personal calendar blocks count** (evidence says `personal calendar block (no guests)`) — the user adds a block to their own calendar to log a Slack huddle / call. Treat them like any meeting (project from title, else ask). If a block is clearly never a meeting, offer to `skip` it.
  - **Meetings the user added by hand** in the dashboard Calendar module (Slack huddles, calls — evidence says `added by the user in the dashboard`) already carry their project: log them like any other meeting, no question needed. If the shift-start notice lists `🗓 Meetings added in the dashboard for days already in the timesheet`, add each one to that (already-logged) day under its project, exact title, then sync.

## Three pre-flight checks before writing any timesheet entry

Do these every time, no shortcuts:

1. **Check current date/time** — run `date` and read the actual current local time. Don't rely on stale timestamps from earlier in the conversation. Compute which shift window applies *using the shift values from `config.json`* before assigning a work day:
   - If `now-time-in-user-tz < shift.end` (and shift crosses midnight) → previous calendar day's work day.
   - If `now-time-in-user-tz >= shift.start` → current calendar day's work day.
   - Between `shift.end` and `shift.start` → off-shift; flag this to the user and let them decide which day to bucket the work under.

2. **Check project attribution** — every work item must be tied to an explicit project. The rules for *how* to attribute (e.g. parsing CLI flags, resolving org IDs, looking up friendly names) are stack-specific and live in each teammate's user-level CLAUDE.md. Generic principle: never assume project from the workspace folder name alone.

3. **Check that the work landed in the system of record, not just locally** — an item only counts if the work was deployed/committed/persisted somewhere a stakeholder can see it. Verification path:
   - **For new artifacts ("created/new" claim):** query the system of record for the artifact's creation time. If creation-time falls inside the work-day window → counts. If the artifact doesn't exist in the system → it was never deployed → does NOT count.
   - **For modifications:** confirm a deploy/commit/push actually happened (via CLI logs, session evidence, or LastModified timestamps falling inside the window).
   - **Local-only changes don't count.** Saving a file to disk, scaffolding a class, retrieving for review — none of these are work-product.

---

## When user asks for a status report ("status report", "timesheet", "what did I work on today/yesterday/this week", similar)

**Default scope = current ISO week** (Monday → Sunday containing today, computed in the user's timezone from `config.json`). Mirrors the dashboard's default week view. Honor explicit narrower / wider phrasing when the user uses it:
- `"today"` / `"this shift"` → just today's shift window
- `"yesterday"` → just yesterday's shift window
- `"this week"` → same as the default (current ISO week)
- `"last week"` → the previous ISO week
- `"this month"` / `"all time"` / `"everything"` → expand to that scope
- bare `"status report"` / `"timesheet"` / `"what did I work on"` → default (current week)

1. Read `~/Documents/DevPlatform/modules/timesheet/timesheet.md`.
2. Cross-reference with what was actually done in this session AND with prior-day session JSONLs at `~/.claude/projects/*/*.jsonl`. Filter session files whose `mtime` falls inside the target shift window(s). Parse each candidate session with Python: read events where `type == 'user'` and content is text (not a `tool_result` string starting with `<`) to reconstruct what was worked on. The session's project is its parent-directory name (encoded path); resolve to a friendly name via `~/Documents/DevPlatform/config.json` `project_detection` (org-based / stack-specific attribution — see user-level CLAUDE.md for the stack rules).
3. Cross-reference with `~/Documents/DevPlatform/cli-log.jsonl` — filter events whose `ts` falls inside the relevant shift window(s); group by `project`. This surfaces deploys/DML the user ran outside any Claude session.
4. Bucket entries by the shift boundaries above.
5. Present a **consolidated report across all projects** — even if invoked from one project's workspace — **scoped to the window resolved above**. For the default (current week), show only Monday-through-today of this week; don't dump older shifts unless the user asked.
6. **AUTO-APPEND any reconstructed-but-unlogged work-day entries to `~/Documents/DevPlatform/modules/timesheet/timesheet.md`** — do NOT just offer. **The auto-append is scope-agnostic** — even if the report only displays the current week, append entries for any shift that has session/CLI evidence but no entry yet (we never want to silently drop logged work). Idempotent: if a `### Day N — <Weekday> YYYY-MM-DD ...` header already exists for that work day, append bullets under existing project sub-headers (or add new project sub-headers) instead of creating a duplicate day section. For days with **no** session/cli-log evidence, leave a short placeholder line asking the user to confirm if anything happened — don't fabricate.
7. **ALWAYS ask the user whether to sync to GitHub.** Non-negotiable. After showing the report and the auto-append, call `AskUserQuestion` with a single Yes/No question: *"Sync this to GitHub now? Runs `dpsync.py` — pushes the latest `timesheet.md` to your data repo so the dashboard reflects it."* If Yes → run `python3 ~/Documents/DevPlatform/dpsync.py`. If No → do nothing; local stays updated, GitHub stays at last push. Ask must happen even if no reconstructions were appended (the user may have manually edited the file). **ALWAYS ASK.**

## When user asks to "log today's work" / "save to timesheet" / similar

1. Append a brief bullet-pointed entry to `~/Documents/DevPlatform/modules/timesheet/timesheet.md` under the current week / current work day / this project's sub-header.
2. Identify the project per the user-level CLAUDE.md's stack-specific attribution rules (the platform principle is "tied to an explicit system, not the folder name").
3. Don't duplicate entries — if an entry for the same work day + project already exists, append bullets to that section instead of creating a new section.

## Auto-sync routine (Phase 5l — now hook-driven, was Phase 5k)

**As of Phase 5l, the auto-sync + reconstruction gate is enforced by Claude Code hooks, not by the LLM remembering to run a procedure.** Specifically:

- `~/Documents/DevPlatform/scripts/wt_shift_gate.py` is registered as a `UserPromptSubmit` hook in `~/.claude/settings.json`.
- It fires on every user prompt, but the body is gated by `.last_synced_at` — so 99% of prompts are silent no-ops.
- On the **first prompt of any new work shift** (regardless of which session, regardless of how many days a session has been open), the hook runs the sync pipeline + auto-compiles structured evidence for any not-yet-reconstructed completed shifts, and surfaces a notice listing the evidence file paths.
- `~/Documents/DevPlatform/scripts/claude_bash_hook.py` is registered as a `PostToolUse` hook on Bash. It mirrors the interactive `shell-hook.zsh` logic for non-interactive shells (which is what Claude's Bash tool uses) so deploys/DML Claude runs are captured in `cli-log.jsonl` alongside manual deploys.
- `~/Documents/DevPlatform/scripts/wt_timesheet_lint.py` is registered as a `PostToolUse` hook on Write/Edit. When `timesheet.md` is edited, it surfaces the per-shift evidence files so the LLM can verify each bullet against deterministic evidence.

**Shift-based, not session-based.** A user might run one session for a week or ten sessions in a day — the gate triggers on shift boundaries, never on "first message of session." Each user's shift comes from their own `config.json` so the gate works correctly across timezones.

**Why the old procedure-in-CLAUDE.md approach failed:** it relied on the LLM remembering to run the gate, which it didn't reliably do in long multi-day sessions or after context summarization. The hook approach removes the LLM from the trigger loop entirely.

### Writing timesheet bullets from compiled evidence

When the shift-gate hook surfaces a notice like `📋 Shifts needing timesheet bullets`, follow this flow:

1. Read the listed evidence file at `~/Documents/DevPlatform/.shift_evidence/<date>.md`. It groups all user messages + tracked CLI commands for that shift's UTC window, attributed to projects via `config.json` `alias_hints`.
2. **Bullets must cite evidence in that file.** If a piece of work doesn't appear in the evidence stream, it didn't happen in that shift — don't write a bullet for it. This was the failure mode that produced fabricated entries before Phase 5l.
3. **Messages tagged `[META?]` in the evidence are likely WorkTrace/Claude meta-work** (editing timesheet, configuring hooks, updating memory). Don't include them in client-project bullets. Patterns are configurable in `config.json` `modules.timesheet.meta_work_patterns.keywords`.
3b. **Meetings section** (present only on laptops that ran `python3 ~/Documents/DevPlatform/scripts/wt_calendar.py auth`) — log per the "Meetings are the one exception" rule above. If it shows `Calendar fetch failed`, tell the user (token may need re-running `wt_calendar.py auth`).
4. After appending bullets, update the reconstruction marker:
   ```
   echo '<last-reconstructed-date>' > ~/Documents/DevPlatform/.last_reconstructed_shift
   ```
   Then run `python3 ~/Documents/DevPlatform/dpsync.py` to push.
5. **Always ask before syncing to GitHub** — same as the old procedure.

### In-progress shift convention

The current shift hasn't ended yet, so it can't be "reconstructed" in the same way completed shifts can. Convention:

- The current shift's day-header in `timesheet.md` carries the marker `*(in progress)*` on the line below the header.
- Bullets are added incrementally during the shift as work lands.
- When the shift ends (5:00 IST for default config), the next shift's first-prompt hook fires, compiles evidence for the now-completed shift (yesterday's), and the `*(in progress)*` marker is removed by the LLM when it appends the next bullet.
- This means an in-progress shift's bullets can be edited freely during the shift — they only "lock in" when the shift closes and the hook moves to the next.
- **A partial in-progress day is not a reconstructed day.** When the shift closes, rebuild it from the full evidence across **all** projects. Earlier bullets usually come from one session/project only.

### Coverage audit (`🔍 Timesheet coverage gaps`)

The shift-start hook also runs `scripts/wt_timesheet_coverage.py --days 7`. For every completed shift it re-compiles evidence and flags: a missing day, a leftover `*(in progress)*` marker, a project with real session messages / CLI events / commits but no `**Project:**` sub-header, and calendar meetings whose title isn't on that day. Treat each gap like a missing shift: read the evidence, add the bullets, then sync. `MEETINGS ONLY` days → ask the user (log / PTO / `wt_calendar.py skip`). Also run the script after any timesheet write, before `dpsync.py`, and fix what it prints. Trigger phrase **"Audit timesheet"** runs it on demand (`--days N`).

### Manual gate operations (for when something goes wrong)

- Force-run the shift gate: `python3 ~/Documents/DevPlatform/scripts/wt_shift_gate.py < /dev/null`
- Compile evidence for a specific shift: `python3 ~/Documents/DevPlatform/scripts/wt_compile_shift.py YYYY-MM-DD`
- Reset the sync marker (force next prompt to re-sync): `rm ~/Documents/DevPlatform/.last_synced_at`
- Reset the reconstruction marker: `rm ~/Documents/DevPlatform/.last_reconstructed_shift`

**The check procedure (run as one Bash command):**

```bash
python3 << 'PY' 2>&1
import json, sys, subprocess
from datetime import datetime, timedelta, timezone as tz_mod
from pathlib import Path
from zoneinfo import ZoneInfo

DP = Path.home() / "Documents" / "DevPlatform"
CONFIG = DP / "config.json"
LAST_SYNCED = DP / ".last_synced_at"

if not CONFIG.exists():
    print("auto-sync: no config.json — first-run laptop or not a WorkTrace user, skipping.")
    sys.exit(0)

cfg = json.loads(CONFIG.read_text())
tz_name = cfg.get("platform", {}).get("timezone") or "UTC"
shift = cfg.get("modules", {}).get("timesheet", {}).get("work_hours", {})
shift_start = shift.get("start")
if not shift_start:
    print("auto-sync: no shift start configured — skipping.")
    sys.exit(0)

now_utc = datetime.now(tz_mod.utc)
user_tz = ZoneInfo(tz_name)
now_local = now_utc.astimezone(user_tz)
sh, sm = map(int, shift_start.split(":"))
today_shift_start_local = now_local.replace(hour=sh, minute=sm, second=0, microsecond=0)
today_shift_start_utc = today_shift_start_local.astimezone(tz_mod.utc)

# Most-recent shift_start that has actually fired (handles cross-midnight).
if today_shift_start_utc <= now_utc:
    most_recent_shift_start_utc = today_shift_start_utc
else:
    most_recent_shift_start_utc = today_shift_start_utc - timedelta(days=1)

last_synced = None
if LAST_SYNCED.exists():
    try:
        last_synced = datetime.fromisoformat(LAST_SYNCED.read_text().strip().replace("Z", "+00:00"))
    except ValueError:
        pass

should_sync = last_synced is None or last_synced < most_recent_shift_start_utc
if not should_sync:
    sys.exit(0)

# Pull the worktrace-cli repo first — this is what brings down updated rules
# (this file!) + updated scripts. If the directory isn't a git checkout
# (first-run setup, manual install) just skip the git pull and continue.
if (DP / ".git").exists():
    subprocess.run(["git", "-C", str(DP), "pull", "--rebase", "--autostash", "--quiet"],
                   capture_output=True, text=True)

# Re-inject CLAUDE.shared.md into ~/.claude/CLAUDE.md (between markers).
# Pulls latest rules into the per-machine user-level file. Personal sections
# above/below the markers are not touched.
sync_md = subprocess.run(["python3", str(DP / "scripts" / "sync_claude_md.py")],
                         capture_output=True, text=True)

# Pull dashboard → local config.json (Phase 5k Down direction).
pull = subprocess.run(["python3", str(DP / "scripts" / "sync_pull.py")],
                     capture_output=True, text=True)

# Push local timesheet → user's data repo (Phase 5k Up direction).
# dpsync no-ops cleanly for admin accounts (no remote_data_repo).
push = subprocess.run(["python3", str(DP / "dpsync.py")],
                     capture_output=True, text=True)

failed = [s for s in [(sync_md, "rules"), (pull, "pull"), (push, "push")] if s[0].returncode != 0]
if failed:
    print("auto-sync: partial failure — " + ", ".join(name for _, name in failed))
    for proc, name in failed:
        if proc.stderr.strip(): print(f"  {name} stderr:", proc.stderr.strip()[:300])
    # Don't update .last_synced_at — next session retries.
    sys.exit(0)

LAST_SYNCED.write_text(now_utc.isoformat() + "\n")
shift_label = now_local.strftime("%H:%M")
print(f"✓ Auto-synced WorkTrace at {shift_label} {tz_name} (rules + dashboard + timesheet).")
PY
```

**Rules for the rest of the session:**
- Run this check exactly once per session — the `.last_synced_at` file gates re-runs.
- If the check prints the `✓ Auto-synced…` line, echo it to the user before doing anything else. Don't suppress.
- If the check prints an error, mention it briefly but don't let it block the user's actual request.
- If nothing printed, proceed silently. No "checked, nothing to do" noise.
- Don't run the sync if the user explicitly asks for something destructive (force-push, file deletion, etc.) — defer to next session.

## Task Board (Jira-style boards, one per project)

The dashboard's **Task Board** module keeps one board per project (seeded from `config.json` projects + `Internal`; more can be made by hand), each with its own status columns. Tasks carry keys like `GEN-12`. Data lives at `modules/tasks/data.json` in the user's data repo.

- **Always go through the CLI:** `python3 ~/Documents/DevPlatform/scripts/wt_tasks.py <list|show|boards|add|move|edit|delete|seed|summary>`. Never hand-edit `sync/modules/tasks/data.json` or the GitHub file — the CLI does a compare-and-swap write so a dashboard edit made at the same moment isn't lost.
- **Adding:** when the user says "add a task…", "put X on my board", "remind me to…" (board context), run `add <board> "<title>" [--desc "..."] [--column "..."]`. Pick the board by the same project attribution as the timesheet; if it's unclear, ask. Short action-style title; details/links go in `--desc`.
- **Reading:** "what's on my board / my tasks / what's open" → `list` (add `--board X` or `--all` as asked).
- **Moving:** default columns follow the delivery lifecycle — To Do → Dev In Progress → QA In Progress → Waiting for Client → Ready to Deploy → Prod Deployed → Prod Testing → Done. Move a matching task as its work clearly reaches a stage, and tell the user in one line ("Moved GEN-4 → Prod Deployed"):
  - started building → **Dev In Progress**; deployed to a sandbox/preprod for testing → **QA In Progress**
  - waiting on a client answer/approval → **Waiting for Client**; approved or validated, only the prod deploy left → **Ready to Deploy**
  - deployed to prod → **Prod Deployed**; being verified in prod (by us or the client) → **Prod Testing**; verified/closed → **Done**
  - A board may have custom columns — use `boards` to see them and pick the closest. If it's unclear whether the work matches or reached that stage, ask instead of moving.
- **Never** delete tasks, archive boards or change columns unless asked.
- **Shift start:** the shift-start notice lists open tasks per board (`🗂`) — mention them briefly, don't dump the whole board.
- New project added to `config.json` → run `wt_tasks.py seed` to give it a board.
- Task Board edits are planning, not deliverables — never a timesheet bullet on their own.

## Artifacts (published pages, grouped by project)

The dashboard's **Artifacts** module lists every claude.ai artifact the user made, one section per project. Data lives at `modules/artifacts/data.json` in the user's data repo.

- **Every time you publish a NEW artifact** (publish_files / publish_version / create_from_type without a slug), register it right after:
  `python3 ~/Documents/DevPlatform/scripts/wt_artifacts.py add --project "<Project>" --title "<title>" --url "<url>" [--note "..."]`
  Project = same attribution as the timesheet (friendly name from `config.json`); if unclear, ask. Republishing an existing artifact needs no call unless its title changed (`edit <url> --title ...`).
- When the user says they shared one (public link / org / people), record it: `edit <url> --shared public|org|users`.
- Reading: "what artifacts do I have / for project X" → `list [--project X]`. Deleting an artifact → also `remove <url>`.
- Always go through the CLI (compare-and-swap write); never hand-edit the data file.
- Making an artifact is not a timesheet item on its own — log the work it documents.

## Project trigger phrases (WorkTrace-platform-related only)

When the user says one of these phrases (alone or as the opener of a message), load `~/Documents/DevPlatform/PROJECT_NOTES.md` and pick up from its "Open items" section.

| Phrase | File to load |
| --- | --- |
| **WorkTrace Project** | `~/Documents/DevPlatform/PROJECT_NOTES.md` |
| **DevPlatform Project** | `~/Documents/DevPlatform/PROJECT_NOTES.md` |
| **Timesheet Project** | `~/Documents/DevPlatform/PROJECT_NOTES.md` |

Non-platform project trigger phrases (e.g. for a specific client engagement) live in each teammate's user-level CLAUDE.md.
