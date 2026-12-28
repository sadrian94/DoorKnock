<p align="center">
  <img src="docs/images/doorknock-cover-v4.png" alt="DoorKnock. Your next move, backed by proof. An amber doorway and paper evidence, illustrated from the app icon's shapes in an editorial print style." width="100%">
</p>

# DoorKnock

**[Start here for the Round 8.2 handoff · 繁體中文](HANDOFF.md)** · [Release record](docs/development-log.md) · [Restart priorities](docs/roadmap.md#restart-priorities)

Feature development paused on 2026-12-28. The handoff covers the published baseline, resolved historical Git differences, private data boundaries and a read-only first session in a new editor.

Start with the [daily plan](workflow.md#daily-plan) for deadlines, reminders and saved roles. For reviewed browser form filling and local PDF attachments, use the [current form guide](docs/apply.md).

### Development handoff

Run `python backend/scripts/preflight.py` before editing. The local report checks branch, HEAD, pending files, tracked private paths and cached divergence. Add `--live` to compare the configured upstream without fetching. Exit 1 means review the report, including expected local edits. Exit 2 means the checkout could not be inspected. A cached zero does not confirm the remote. If automatic detection is inconclusive, set `DOORKNOCK_ENV` to `local` or `cloud` for that session only. The report labels declarations separately.

Share the branch and HEAD, intended changes, test results and outstanding work when changing agents. Confirm the next checkout contains the changes. Uncommitted edits stay in one checkout. Never put personal files or credentials in the handoff.

DoorKnock is a local-first workspace for job applications. Compare a role with your experience, prepare a resume and outreach draft, then keep track of replies and follow-ups.

Your evidence, documents, contacts, and application history stay together, whether you work in the app or with an agent.

[See the workflow](#from-evidence-to-a-conversation) · [Run it locally](#run-it-locally) · [Read the philosophy](docs/philosophy.md) · [中文理念](docs/philosophy-ZH.md)

![DoorKnock Dashboard in Calm light mode, showing a daily task queue and the selected application's next action. All records are fictional.](docs/images/dashboard.png)

*The actual interface, in Calm light mode. All companies, roles, and application records shown here are synthetic demonstration data.*

## Why knock?

A job application is an exchange of value. Start with what the role needs, then show the work that makes you a credible candidate.

Tailoring should describe what you actually did. Coursework and portfolio work must not become employment history, and unsupported requirements stay visible as gaps.

AI helps with analysis and drafts. You review the claims and decide what to send.

## From evidence to a conversation

The name comes from 叩門: take the initiative and knock. The workflow has five stages:

| Practice | The question it answers | What you work with |
| --- | --- | --- |
| **淬金 · Refine** | What can I actually back up? | A reusable evidence bank of experience, projects, skills, and sources. |
| **辨門 · Scout** | What does this role need, and who knows the work? | Job analysis, company context, and research on recruiters, managers, and peers. |
| **鑄磚 · Tailor** | Which proof belongs in this application? | Resumes and cover letters compiled with Typst, with separate version histories. |
| **叩門 · Knock** | How do I start a useful conversation? | Short outreach drafts grounded in the role and the person receiving them. |
| **候應 · Cadence** | What is the next sensible move? | Confirmed events, follow-up dates, interview preparation, and room to step away. |

Use the part you need. Reviewing a role can end with a decision to pass.

### Open it and know what to do today

The Dashboard puts dated actions in order and keeps the selected application's history, documents, and drafts close at hand. Record what happened, save it, and move to the next task. Postpone a reminder or pause tracking when it makes sense. Silence alone never closes an application.

The pipeline gives you the wider view, from saved roles through interviews and outcomes.

![DoorKnock Pipeline Kanban in Calm light mode, with fictional applications grouped by their confirmed stage.](docs/images/pipeline.png)

*The same synthetic records in the pipeline. Application stage and next action are tracked separately.*

### Discover new openings

Open **Saved → Discovery Inbox → Search preferences** after restarting the backend. Nothing runs by default.

1. Enter public search criteria for **Search HiringCafe** or add up to 12 employer boards from Greenhouse, Lever or Ashby. Paste a supported board link or select a suggestion derived from your local links. Check the employer name and select **Add board**.
2. Choose local filters. A title such as `analyst` matches a whole word. Commas separate alternatives. Unknown work mode, industry, location or annual USD pay stays visible. Industry comes from board labels. Use your HiringCafe query for industry searches across employers.
3. Save preferences. **Search HiringCafe** sends the search text on demand and retrieves up to 20 results. **Check boards now** checks only configured employers. For daily checks, choose an hour in the DoorKnock timezone and keep the backend running. The browser can be closed. A start after that hour catches up for the current day. A manual board check after that hour counts as today's check.
4. **Review & save** opens an editable draft. Fetch or paste the full description if missing. Check the posting and possible duplicates before saving. Fit Score uses the existing optional AI analysis with your evidence. Discovery itself never calls the AI provider, applies, or updates your HiringCafe account.

The inbox shows the latest successful results per source with local filters applied. A failed check labels the previous results and allows a manual retry. Removing a board or changing the HiringCafe query clears that source's old results. **Dismiss** hides a link across refreshes. **Restore** brings it back while still listed. **Clear dismissal history** also removes past links and employer names. Optional employer preferences use saves and dismissals to break ties. They do not alter Fit Scores.

### Prioritize the inbox

In **Saved → Discovery Inbox → Search preferences**, enter local cities under **Locations**, choose **Remote work state** and enable **Local cities or remote work**. This replaces the work mode filter. The inbox keeps remote roles visible for review when the listing suggests a different state. State checks use available listing fields and can miss restrictions buried in a full description. Verify eligibility on the employer site.

**Rank by my local profile** uses the target roles, levels and industries under `career_preferences` in the local profile. The search prompt stays separate. Open **Why this score?** to see earned, missed and unknown criteria. With other factors equal, 7/9 (78%) ranks above 4/4 (100%) because 7 earned minus 2 missed gives +5, compared with +4. Unknown preferences do not change the net points. Missing details for active filters can still lower the listing's position. AI Fit Score is a separate assessment.

Use **Sort by** to switch between **Picks first** and **Newest first**. Changing the order keeps the same picks without running another search. Newest first uses the local posting day. Missing and future dates appear last.

**Today's picks** highlights up to five distinct roles from current results. A posting 30 days old or more, a failed refresh, or a snapshot at least seven days old needs a fresh check. An unknown posting date remains unknown. Duplicate warnings compare all pages and keep alternate links. The date checks do not establish that a role is still open.

If direct HiringCafe access fails, ChatGPT can [preview public HiringCafe results in DoorKnock](workflow.md#hiringcafe-search-handoff). Adding them to the inbox requires a separate explicit request. This does not import them into Saved.

### Prepare for an interview

Open **Dashboard → Coming up next → Open interview record → Interview prep**. You can also open the brief from the scheduled task or job details. Use **Update progress → Interview scheduled** only for a confirmed invitation. Enter the date and, if known, the start time in the displayed time zone.

Compare role keywords with local examples and the resume recorded at submission. Choose **One question** or **Five-question mock**, then **Copy practice request** and paste it into DoorKnock chat. Answers stay in the conversation. Use **Refresh prep** to see available feedback after practice. See the [interview guide](workflow.md#interview-preparation-and-feedback).

### Make a case you can defend

Open **Saved → Job discovery** to search job descriptions across all stages, including closed applications. Enable **Possible duplicates only** to compare similar listings and open their original records.

Use **Check new links** to compare up to 50 public HTTPS links with local history and earlier rows. Paste one URL per line or four tab-separated spreadsheet columns in the order URL, title, company, location. Leave out signed links and private notes. **Prepare import** fills a draft for one listing. Comparison never fetches a page, calls AI or saves a job.

Import a job URL or paste its description, review the extracted text, and compare it with your evidence. The analysis distinguishes direct experience, transferable work, and gaps. Use the score to guide your review. It does not estimate interview probability.

Saving an existing listing URL reopens the original record without changing its stage or queuing research. Other similarities prompt review. Choose **Save as separate job** only for a distinct opening. A shared application link or similar role can point to several openings.

Tailor a resume or a cover letter from that evidence. Keyword alignment guides rewrites of relevant source statements using supported terms from the job description, preserving the original work, scope, and results. The evidence bank keeps its original wording. Claim review checks the rewritten claims before publication. Typst handles the layout; published versions stay available when you revise. PDFs use selectable text and standard sections. Content and visual checks are still part of the work.

### Work in the app, or with your agent

The web app handles job intake, analysis, document generation, outreach drafts, and application tracking. Choose Gemini or Codex in Settings for its AI features.

For closer collaboration, the repository includes focused [agent skills](.agents/skills/). Ask your agent to review a role, refine an evidence claim, draft an introduction, or practice one interview answer at a time. Company and contact research can use separately configured MCP connections; those services are optional, not included accounts.

The two paths share the same private candidate workspace. Researching a person, saving a draft, sending it, and recording a reply are separate decisions.

## Your evidence stays yours

DoorKnock separates the reusable system from the person using it:

```text
backend/ + frontend/ + .agents/skills/    The shared tools
workspace/                              Your evidence and documents
data/jobs.db                            Your application records
```

`workspace/`, `data/`, and `.env` are excluded from Git. Candidate identity and accomplishments are loaded from private files rather than built into the application.

AI features send relevant job and candidate context to the provider you select. Gemini and Codex/ChatGPT have their own account requirements and data-handling terms. Review those before using sensitive information. Optional connected services have their own permissions too.

DoorKnock prepares documents and outreach drafts. You submit applications and send messages. Progress records follow confirmed events; copying a draft or preparing for an interview does not count as completing either action.

## Run it locally

DoorKnock is an early project with a developer-oriented setup. You will need **Python 3.11+**, [uv](https://docs.astral.sh/uv/), and **Node.js 20.19+ or 22.12+** with npm for the [Vite 8 frontend](https://vite.dev/guide/#scaffolding-your-first-vite-project). AI features also need a Gemini API key or an authenticated Codex CLI account. See [prerequisites](docs/prerequisites.md) for supporting services and optional MCP setup.

From the repository root:

```sh
uv sync --extra dev
```

Copy `.env.example` to `.env`. For Gemini, set `GEMINI_API_KEY`. For Codex, install and sign in to Codex CLI, then select Codex in the app's Settings.

Build the interface and start the app:

```sh
cd frontend
npm ci
npm run build
cd ..
uv run uvicorn app.main:app --app-dir backend --reload --port 8000
```

Open [localhost:8000](http://localhost:8000).

### Add your candidate workspace

Before using analysis and tailoring, create these private files:

```text
workspace/profile.yaml                         Identity, contact details, links
workspace/master_evidence/master_evidence.yaml    Experience, projects, skills, claims
```

Start with the [workspace setup examples](docs/code-data-separation.md#3-how-to-set-up-a-new-candidate-workspace) and the [master evidence schema](docs/evidence-schema.md). The v2 schema defines sources, claim status, stable evidence IDs, conservative migration, and numeric claim references for publication. Existing v1 evidence banks remain readable. Workspace setup is manual; there is no first-run wizard.

The `doorknock-*` skills are discovered by compatible agents from `.agents/skills/`. [Sepia](https://github.com/Nanako0129/sepia) is an optional third-party writing skill, installed separately; see the [installation notes](docs/prerequisites.md#2-optional-sepia-agent-skill).

## Working on DoorKnock

See the [development log](docs/development-log.md) for completed work and verification, and the [roadmap](docs/roadmap.md) for priorities, open decisions and acceptance criteria.

The stack is **FastAPI · SQLite · React · TypeScript · Tailwind · Typst**. Keep contributions candidate-agnostic and use fictional fixtures. Read [AGENTS.md](AGENTS.md) before changing the system or handling application records.

Run the full backend suite, including the candidate-data leak guard:

```sh
uv run pytest tests
```

For frontend development, run `npm run dev` from `frontend/` alongside the backend. Vite proxies `/api` to port 8000. Run `npm run build` to check types and produce the served frontend.

<details>
<summary>Appearance, dates, and document settings</summary>

In **Settings → Appearance**, choose **Grove** (the default dark style, with olive-black surfaces, warm gold, and sage) or **Calm** (Light, Dark, or Follow system). Grove replaces Classic; existing Calm choices stay unchanged. Appearance is saved in the current browser; without browser storage it lasts for the session. Switching styles preserves the current page and in-progress inputs. The screenshots above use Calm Light.

Both styles use a 125% root font size. Use shared `ui-*` color roles and `rem` dimensions when extending the interface. Theme roles live in `frontend/tailwind.config.js` and `frontend/src/appearance.css`; Vite inlines `frontend/src/appearance-init.js` in the HTML so preferences are applied before React and stay in sync with the current build.

Choose a time zone in **Settings → Time zone**, or use the device time zone and save. The default is `America/Chicago`; the setting is stored in the private `workspace/time-settings.json`. Calendar dates keep their recorded day. New timestamps include an offset; older timestamps without one are marked “time zone not recorded” rather than assigned a guessed offset. Published documents retain their dates and dimensions.

Resume v001 permits multiple pages. Later resume versions follow the saved one-page preference. Cover letters fit on one page. Resumes and cover letters are published and versioned independently. See the [document workflow](workflow.md#5-application-documents-agent-conversation-and-web-ui) for checks and version paths.

</details>

## Read further

- [Philosophy](docs/philosophy.md) · [中文原文](docs/philosophy-ZH.md)
- [Workflow manual](workflow.md): app and agent paths, documents, Gmail review, and application progress
- [Follow-up policy](docs/cadence.md): timing, confirmed events, and when to pause
- [Prerequisites and optional services](docs/prerequisites.md)
- [System and candidate-data separation](docs/code-data-separation.md)
- [Master evidence schema](docs/evidence-schema.md)

MIT licensed. See [LICENSE](LICENSE).
