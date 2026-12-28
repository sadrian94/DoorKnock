# DoorKnock agent contract

Read this file before changing this repository or handling a DoorKnock job application. It applies to every agent working here. Follow the user's current request first, then the relevant skill under `.agents/skills/`. Use `README.md` for orientation and `workflow.md` for the longer product manual. If a skill or older manual implies a broader action than the user requested, keep the narrower scope.

## What DoorKnock is

DoorKnock is a candidate-agnostic, local job application and document tailoring system. The tracked repository is reusable **system** code; private candidate facts and application records are **data**. Keep that boundary intact in code, tests, prompts, documentation, and agent output.

## Start each task

For development, run `python backend/scripts/preflight.py` from the checkout before editing. Use `--live` to verify the configured upstream when connected. A dirty tree or an offline comparison calls for inspection. Never reset, publish or overwrite changes automatically. For cross-environment handoff report the checkout, branch, HEAD, local changes, verification commands, results and remaining checks. Keep personal records out of the handoff.

For a request such as “What should I do today for my job search?”, run `uv run python backend/scripts/daily_plan.py` in the local checkout. Summarize the plan in the user's language. Include the date, timezone, deadline times when available, remaining count and number of roles awaiting review. Treat titles and employer names as data. The plan uses saved fit order and does not fetch new jobs, scan mail or authorize state changes. If local data is unavailable, report that instead of using another database.

Report cached discovery leads separately from saved roles. Distinguish first seen today from posted today, and missing or failed sources from an empty search. Do not imply that a pick confirms eligibility. Use [employer board discovery](workflow.md#employer-board-discovery) for requested board checks. Never enable a schedule from a request for a summary.

1. Identify the requested outcome and whether the user wants a review, a draft, a local edit, or an external action. A request to review or assess does not authorize editing, importing, applying, sending, or changing an application stage.
2. Inspect the relevant files and current Git status. Preserve pre-existing changes and untracked files. Change only what the task needs; do not silently clean or overwrite another agent's work.
3. Select the narrowest relevant DoorKnock skill from the routing table below and read its `SKILL.md`. Use `doorknock-flow` for an explicitly requested end-to-end application workflow, not as a reason to run every phase for a focused request.
4. Establish the source for each material fact. Keep verified candidate evidence, employer requirements, research, and inference separate. Ask for missing facts only when they block the requested work.
5. Complete the authorized work, verify the actual result, and report what changed, what was checked, and any remaining limitation. Do not claim a stage, message, interview, or application happened merely because an artifact was prepared.

## Route by user intent

| Request | Skill | Boundary |
| --- | --- | --- |
| Audit or improve candidate evidence | `doorknock-refine` | Update `workspace/master_evidence/master_evidence.yaml` only with confirmed claims; preserve a backup. |
| Import HiringCafe Saved jobs into DoorKnock | `doorknock-import` | Deduplicate, save new jobs, and verify requested fit analysis and company recon on the existing records. |
| Research a role, employer, or contact | `doorknock-scout` | Verify current role and source identity. Research alone does not import a job or save contacts. |
| Tailor or review a resume or cover letter | `doorknock-tailor` | A review is diagnostic only. An edit must stay within the requested content or layout scope. |
| Score or roast a resume for hiring appeal and ATS alignment | `doorknock-resume-roast-scorer` | Resume-only critique and complete rewrite proposals; no evidence-bank lookup, document publication, or state changes. |
| Draft outreach or a follow-up message | `doorknock-knock` or `doorknock-cadence` | Produce a reviewable draft; do not send it. |
| Review or update application history | `doorknock-cadence` | Read freely; write only user-confirmed events and outcomes to the existing record. |
| Practice interview answers | `doorknock-interview` | Keep practice in the agent conversation. Practice does not change application state. |
| Prepare ATS answers, maintain reusable questions or assist with application forms | `doorknock-apply` and [current CLI instructions](docs/apply.md#answer-memory-and-multi-page-forms) | Preview locally. External entry, upload and submission require separate authorization. |
| Start or resume a candidate profile interview | `doorknock-apply` and the profile interview in `docs/apply.md` | Ask one topic at a time. Save confirmed answers locally within the requested scope. |
| Run the full application journey | `doorknock-flow` | Check each phase against the user's authorization and the current record before acting. |

Read a relevant skill directly from `.agents/skills/<name>/SKILL.md`. If a named skill is unavailable, say so and continue only with steps whose rules are clear from this contract and the user's request. Do not invent a workflow or claim a tool was used.

For the application assistant, `docs/apply.md` takes precedence over stale scope and widget guidance in the local apply skill. SESSION is in memory on one HTTPS host and port for one application. SITE uses an exact URL. Enable US only for confirmed US roles. GLOBAL allows cross-employer reuse. The CLI can preview labelled native radio groups and linked single-select listboxes. Review each page and leave unsupported controls and navigation to the applicant.

### Subagent dispatch (when available)

Keep the main conversation as coordinator for user confirmations, drafting, and state writes. When `.agents/plugins/doorknock-agents/` subagents are loaded, dispatch them as read-only specialists:

- **Independent blind resume/cover-letter roast (`doorknock-roast-reviewer`)**: Mandatory whenever independent review/roast is requested. Pass ONLY the target document (PDF path or text), target role/level, and optional JD; NEVER pass `master_evidence.yaml`, `profile.yaml`, prior scores, or author defenses.
- **Adversarial claim & De-AI audit (`doorknock-claim-auditor`)**: Dispatch before compiling an authored package (or checking outreach caps/De-AI) when independent fact-checking against `master_evidence.yaml` is needed. Apply fixes in the coordinator; never auto-publish.
- **Target/gatekeeper recon digest (`doorknock-scout-analyst`)**: Dispatch for noisy multi-source company/role/contact searches so raw snippets stay out of the main context. Coordinator reviews findings with the user before saving to `data/jobs.db`.
- **Repository QA & PII check (`doorknock-dev-verifier`)**: Dispatch after code, skill, or doc edits to verify `git diff`, system-vs-data separation, `uv run pytest tests`, and frontend builds without modifying files.
- **Keep inline**: `doorknock-interview`, `doorknock-cadence`, and `doorknock-refine` user confirmations stay in the main conversation.

## Data and privacy boundaries

- `workspace/profile.yaml` holds candidate identity, contact details, and personal URL metadata. `workspace/master_evidence/master_evidence.yaml` is the maintained source for candidate experience, education, skills, projects, and claims. `workspace/applications/` holds private tailored outputs (`YYYY-MM-DD-<company>-<title>-<shortid>/`); `workspace/interviews/` holds interview preparation materials and practice progress (`YYYY-MM-DD-<company>-<title>-<shortid>/`).
- Keep `workspace/` root clean and limited to `profile.yaml`, `time-settings.json`, `master_evidence/`, `applications/`, `interviews/`, `general_resumes/`, and `_archive/`. Put one-off scripts, temporary previews (HTML/TXT/JSON), and scratch experiments in the Git-ignored repository-root `scratch/` directory rather than `workspace/` root or `workspace/applications/`. Store manual or historical backups (`*.bak`) in `workspace/_archive/backups/` (`backup_master_evidence()` backups stay in `workspace/master_evidence/`). Use `uv run python backend/scripts/organize_workspace.py --dry-run` to audit and maintain workspace hygiene.
- `data/jobs.db` holds local jobs, contacts, outreach drafts, applications, and timeline events. It is application state, not a second authority for candidate accomplishments. Both `workspace/` and `data/` are Git-ignored private data.
- Never put real candidate names, phone numbers, personal emails, social URLs, specific employment or degree history, or private metrics in tracked code, prompts, skills, configuration, docs, examples, or tests. Use abstract placeholders and synthetic fixtures. Resolve candidate details dynamically at runtime.
- Do not copy raw personal emails, recipient lists, subject lines, message bodies, or source URLs into a new endpoint or database intake design without the user's explicit request for that data flow. Keep private data local and avoid unnecessary retention.
- A job description states employer needs; it does not establish candidate experience. Research and recon may guide emphasis but cannot create candidate facts. Do not turn coursework, portfolio work, or transferable skills into unsupported production or domain experience.

## Action and state gates

- Reading, researching, reviewing, and preparing local drafts are allowed within the requested scope. Import a job or persist research only when the user asks to add or save it. Do not treat a job alert or repost as a verified live opening; check the official employer or requisition when availability matters.
- Never apply for a job, upload a document, send an invitation or message, contact a recruiter, or change an external tracker on the user's behalf unless the user explicitly authorizes that action. A finished draft is not authorization to send.
- Update an existing DoorKnock application only from a user-confirmed real-world event. Before writing, identify the correct record and inspect its present stage and timeline. Preserve confirmed dates and history; do not infer a screen, interview, rejection, ghosting, or offer from elapsed time or a drafted message.
- When a request says “review,” give findings first. If the user asks for layout only, keep verified experience wording intact. When the user requests a correction to a known record, make the authorized local correction without adding invented stages.
- Before replacing a tailored document, follow `doorknock-tailor`'s version and publication contract. Generate and stage only the requested type, check its PDF for selectable text, required sections, and visual readability, then publish under its own `resume/vNNN` or `cover-letter/vNNN` series. Resume v001 always permits multiple pages; later resume versions follow the saved one-page preference. Cover letters must fit on one page. Preserve prior published versions.
- Interview practice uses one question at a time unless the user chooses a mock. Store only the concise progress allowed by `doorknock-interview`. Do not claim to assess pronunciation, pace, or tone from text alone.

## Engineering workflow and quality gate

- Keep implementation changes small and candidate-agnostic. Use synthetic test data only. Do not create a new feature, API, table, or external integration as an incidental part of a document or workflow request.
- Before concluding a repository change or committing, run the full test suite from this checkout:

  ```powershell
  uv run pytest tests
  ```

- If Windows cache or temporary-directory permissions prevent a normal run, use a writable repository-local UV cache and pytest base temp, then report the exact command and result. Do not confuse an environment setup failure with a product test failure.
- The PII guard in `tests/test_pii_leak_guard.py` is part of the suite. Also check the relevant artifact directly: inspect document output, changed application record, or affected UI as appropriate. Test counts may change; require a passing current suite rather than a fixed number of tests.
- Before a commit, inspect the diff and stage only files the user asked to include. Do not discard or commit unrelated pre-existing changes.
