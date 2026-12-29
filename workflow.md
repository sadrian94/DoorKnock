# DoorKnock Workflow

For the paused release, environment checks and documentation index, begin with the [handoff](HANDOFF.md). The [roadmap](docs/roadmap.md#restart-priorities) keeps proposed work separate from current workflows.

This guide describes the operating paths supported by the current system. Use it when working on a job opportunity in the Web UI or an agent conversation. `AGENTS.md` sets the cross-agent boundaries; the relevant `.agents/skills/doorknock-*/SKILL.md` and current code provide task-specific details. Run only the steps needed for the user's request. Selecting a job does not start every phase automatically.

## Daily plan

Open **Dashboard → Today’s plan** or ask the local agent what to do today. Run `uv run python backend/scripts/daily_plan.py` for the same saved-fit order as JSON. The command opens an existing local SQLite database read-only. An absent database means the records are unavailable. It never creates an empty pipeline.

The plan follows the configured timezone. It puts interview preparation and assessments first when their preparation windows open, then due reminders and undated reviews. Deadlines use the event date. Other reminders use the action date. Each job appears once. The first three suggestions expand to keep all active deadlines visible. Eligible saved jobs fill spare slots. Browser-only ranking preferences affect the shortlist comparison. A fit score cannot establish eligibility or current availability.

Open a row to inspect the timeline or saved job. Refresh after a date change. Report elapsed interviews as needing confirmation until the applicant records what happened. The plan does not start searches, inspect email, submit applications or send messages.

## 1. Choose the path by intent

| Goal | Path | Done when |
| --- | --- | --- |
| Assess a role or review a resume | Read, research, and identify evidence and gaps | Findings are delivered; no job, document, or application record is changed |
| Improve candidate evidence | `doorknock-refine` | Only confirmed facts are added to the private evidence file |
| Save a job | Job import flow | A confirmed job and a `saved` application are created |
| Research an employer or contact | `doorknock-scout` | Sources and uncertainty are clear; findings are saved only when requested |
| Create an application document | `doorknock-tailor` | The requested resume or cover letter passes content and PDF checks before its own version is published |
| Draft outreach | `doorknock-knock` | The draft is ready for review; nothing has been sent |
| Track a real application event | `doorknock-cadence` | Only user-confirmed events and outcomes are recorded |
| Practice an interview | `doorknock-interview` | Practice takes place in the agent conversation without changing the application stage |

Use `doorknock-flow` to coordinate multiple phases only when the user asks for an end-to-end application workflow. Check the existing record and the requested scope at each phase.

## 2. Data ownership

- `workspace/profile.yaml` holds candidate identity, contact details, and personal links.
- `workspace/master_evidence/master_evidence.yaml` is the maintained source for candidate experience, education, skills, and projects. A job requirement or AI inference cannot become a candidate fact.
- `workspace/applications/` holds private document inputs, compiled output, and version metadata. `workspace/interviews/` holds concise practice progress.
- `data/jobs.db` holds jobs, match analyses, company research, contacts, outreach drafts, application stages, and timeline events. It records local application state; it is not another source of candidate accomplishments.

Both `workspace/` and `data/` are ignored by Git. Tracked code, docs, prompts, and tests must remain candidate-agnostic and use synthetic examples. Reading or analyzing private data does not authorize importing, updating, or sending it.

## 3. Job research, analysis, and import

### Employer board discovery

Open **Saved Jobs → Discovery Inbox → Search preferences**. Add employer boards, then check the results with **Check boards now**. Daily checks remain optional. They run once per local calendar day at or after the selected hour while the backend is running. The local time zone applies to both the check and the **New today** view.

- **New today** shows matches first observed today in retained snapshots. A listing can have an older publication date. A listing that disappeared from every snapshot can be counted again if it returns.
- **Picks** shows up to five recommendations from the full ranking before pagination. Unknown eligibility still needs verification. Review remote restrictions, location and pay before saving.
- **Retry failed boards** contacts only configured employer boards with a recorded error. It leaves successful sources and HiringCafe alone. Respect provider rate limits before retrying. Failed sources keep their previous snapshot for review and cannot supply new matches or picks until they recover.
- The local plan command includes cached picks and source counts separately from saved jobs. It never runs a search. Saved ranking preferences can use the local profile only if that option is enabled.

For a connectivity check, `uv run python backend/scripts/discover.py --probe` tests three fixed public board samples and a generic public HiringCafe search. It never reads saved criteria or writes listings. A failing sample can reflect an unavailable board, response size or network failure. Verify the actual configured employers as well.

For an already enabled check, `uv run python backend/scripts/discover.py --run-due` uses the existing database, local schedule and same daily claim as the backend. It runs once and exits. A second invocation the same day cannot repeat the scheduled check. It never enables daily checks or schedules HiringCafe. Review source failures even when the command reports no run was due.

### HiringCafe search handoff

When asked to use ChatGPT's HiringCafe results with DoorKnock, use only the public jobs array returned by the results display. Preserve the original links. Never pass the conversation, account tools, private tracker data, a resume or a profile to the handoff. A search alone does not authorize storage.

1. Pipe the 1–20 public job objects as UTF-8 JSON on standard input into `python backend/scripts/hiringcafe_inbox.py` from the repository root. The default preview validates the batch without opening the database. Include the original title, company, applyUrl and public listing fields. Do not construct links from identifiers.
2. When the user asks to put those results in the Discovery Inbox, use the same input with `--replace-inbox`. The backend must have initialized the local database. This replaces only **HiringCafe via ChatGPT**. Refresh the inbox and verify the source count. Search filters, earlier saves and dismissals can reduce the visible count.
3. Use `--clear` only when asked to remove this snapshot. Neither operation modifies applications, job history, direct HiringCafe results or employer boards. Browser-based **Review & save** and any analysis remain separate decisions.

### Review and import a job

1. Check the employer, title, requisition, and official posting. Reposts, alerts, and AI summaries are leads. State uncertainty if the opening cannot be confirmed as active.
2. The Web UI's **Import Job** dialog accepts a job URL or pasted job description (JD). `POST /api/jobs/fetch-url` tries structured job data and supported ATS page content before falling back to general page text. Access restrictions or JavaScript-only pages may still require pasting the JD. Review and edit extracted text before analysis.
3. `POST /api/jobs/analyze` analyzes the JD against private candidate evidence using the configured AI provider. It returns an analysis but **does not save a job**. Explicitly pasted text takes priority over fetched URL content.
4. Review the employer, title, pay, work arrangement, source, and match explanation. A match score is an analysis result, not a hiring probability. Separate direct evidence, transferable experience, and gaps.
5. Saving defaults to local only. For all sources including HiringCafe, omit `run_recon` or send `false` for import-only or analysis-only requests. No background task suppression or status cleanup is needed. Only after authorization for company research, set `run_recon: true` on import or select the research checkbox. Duplicate URLs reuse the original record without starting another task. Common UTM parameters are ignored, while requisition parameters and fragments are retained.
6. When the user decides to save the job, the Web UI calls `POST /api/jobs/import`, creating a job and an application in the `saved` stage. For an existing job, `POST /api/jobs/{job_id}/rematch` can update its saved analysis and score when requested.

An agent research request may end with a brief. Do not call the import endpoint unless the user asks to add the job to DoorKnock.

## 4. Company research and contacts

For a saved job, read `GET /api/jobs/{job_id}` first to see the JD, existing research, contacts, and application state. The Web UI's `POST /api/jobs/{job_id}/recon` generates and saves company and department research in `jobs.company_recon_json`. Treat it as strategic context; distinguish sourced facts from inferred internal problems.

`doorknock-scout` can use available public or connected sources to find recruiters, managers, and peers. Verify current role, team relationship, and contact details so a namesake is not mistaken for the target. Save contacts through `POST /api/jobs/{job_id}/contacts` or the Web UI only when the user asks to retain them. Company research, contact research, and contacting a person are separate actions.

## 5. Application documents: agent conversation and Web UI

Both paths use the same candidate evidence, Typst layout, and publication checks. Each request generates **one document type only**. They differ in how the text is written:

| Path | Authoring and execution | Best for |
| --- | --- | --- |
| Agent conversation | The agent maps the JD to master evidence and writes the requested document. It saves structured JSON under private `workspace/`, then compiles with `uv run python -m app.tailor.cli --job-id <JOB_ID> --document-type resume --authored-json <WORKSPACE_JSON_PATH>` (or `cover_letter`). | Claim-by-claim review and focused revisions |
| Web UI | The user selects Tailor Resume or Tailor Cover Letter; `POST /api/jobs/{job_id}/tailor/resume` or `/tailor/cover-letter` generates that type with the configured AI provider. | Creating a document directly in the interface |

For a job outside the database, the agent can use `--jd-file <PATH> --company <COMPANY> --title <TITLE> --document-type <TYPE> --authored-json <WORKSPACE_JSON_PATH>`. In an agent-authored task, do not switch to the Web UI generation endpoint: it would bypass the reviewed text.

Both drafting paths map JD keywords to master-evidence IDs before writing. Each term records direct, transferable, or unsupported support, planned document sections and rewrite boundaries. Important unsupported requirements remain gaps. Supported JD terminology can clarify work bullets and summaries without changing the original domain, tools, ownership or results.

New agent-authored packages include `keyword_alignment` and `claim_review` as specified in `doorknock-tailor`. The UI provider builds the mapping and performs a separate claim review (five calls for a resume, three for a cover letter; no automatic revision retries). Findings stop publication and preserve previous versions. Each published version saves `keyword-review.json` with advisory literal coverage, provenance and fingerprints. Coverage is not an ATS score; valid IDs and an agent/provider review do not prove claim fidelity. Legacy packages without these fields remain compilable but are marked `not_reviewed`.

In either path, the JD describes employer needs and the master evidence establishes candidate facts. Select only relevant, supported experience and terms. Mark missing evidence as a gap or use `doorknock-refine` to clarify it. Use standard ATS headings, selectable text, and natural wording in the resume. Write the cover letter separately, without repeating the resume or presenting inferred company issues as facts. A request to “review a resume” is diagnostic; a layout-only request preserves verified experience wording.

Before publication, the requested PDF must compile, contain its required sections and extractable text, and pass a visual readability and content check. Every resume tries 10.5pt, 10.0pt, 9.7pt and 9.3pt in order, stopping at the first valid one-page layout. If none fits and multiple pages are allowed, the compiler restores the 10.5pt layout. Resume v001 always permits multiple pages. Later resume versions may use multiple pages by default; the user can require a single page for those revisions in Settings. Cover letters remain one page. Validate the PDF in private staging first. Publish resumes under immutable `workspace/applications/<...>/resume/v001`, `v002`, and so on; publish cover letters independently under `cover-letter/v001`, `v002`, and so on. The root `workspace-metadata.json` records each type's latest published version. A failed attempt leaves previous versions available. Existing paired files under `versions/vNNN/` remain readable but are not the destination for new versions.

## 6. Outreach drafts and human sending

Use `doorknock-knock` to draft for a verified contact with relevant factual support. A LinkedIn connection note is limited to 300 characters; check other message lengths and style against the skill. Drafts may stay under private `workspace/applications/`. Save to `outreach_messages` with initial status `draft` only when the user asks to retain them. The Web UI's **Generate Outreach Drafts** action also saves drafts; regeneration deletes that contact's existing `draft` messages, while previously sent messages should remain.

The user reviews, copies, and sends messages. `ready_to_send` or copied text does not mean the message was sent. Mark it `sent` or update the application only after the user confirms the real-world action. Agents do not autonomously submit applications, upload documents, send invitations or email, contact recruiters, or change external trackers.

## 7. Pipeline, follow-ups, and interviews

`GET /api/pipeline/kanban` displays applications. The current stages are `saved`, `applied`, `knocked`, `recruiter_screen`, `assessment`, `team_match`, `technical_interview`, `final_round`, `offer`, and `closed`. Rejection is `closed` with `outcome: rejected`, not a separate stage. Import creates a `saved` application; `POST /api/jobs/{job_id}/start-application` can add an application record to an older saved job.

Application stage, next action and evidence review are separate. The UI displays `knocked` as **Contacted**; a draft or connection invitation does not prove role-specific outreach was sent. **Paused** stops active follow-ups without changing stage or outcome. See [Follow-up policy v2](docs/cadence.md) for the shared rules and research basis.

Website applications use a ten-weekday status check; warm contacts use five weekdays and cold outreach seven. Additional unanswered follow-ups are seven weekdays apart, with a maximum of two, then Paused. Employer timelines take priority. Completed interviews get a separate thank-you reminder; scheduled interviews and assessments have preparation/deadline actions. Silence never establishes rejection or ghosting.

Job details show the same **Next action** as Dashboard and Kanban. Use **Update progress** once: choose what happened, provide a confirmed deadline or interview round when required, then **Save progress**. Stage, timeline and next action update together. Assessment assignment/submission sets Assessment; interview scheduling sets the selected round and completion retains it. Submission sets Applied and actual outreach sets Contacted for early stages. Reminder controls and explicit stage corrections sit under **More options**. Pausing changes reminders only. Closing requires a confirmed outcome.

GET `/api/pipeline/applications/{application_id}/cadence` reads the action. POST records a confirmed event and its stage update atomically without retaining email content. Historical entries do not regress current progress; terminal applications require an explicit stage correction to reopen. Unknown dates and legacy unstructured deadlines become **Record review**, not guessed schedules. Existing history remains preserved. The legacy stage PATCH endpoint remains available for compatibility; the app uses the single progress entry. GET `/api/pipeline/followups?days=3` lists derived follow-ups; GET `/api/pipeline/stale?days=30` is a compatibility status-review list based on meaningful event dates. No read sends a message or changes state.

### Gmail application scan

The Settings page can connect one Gmail account using Google's read-only OAuth scope. Set `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET` in the local environment or ignored `.env` file, enable the Gmail API for that Google Cloud project, and register `http://localhost:8000/api/gmail/callback` as an authorized redirect URI for its web OAuth client. If the backend uses another local address, set `GMAIL_REDIRECT_URI` to the matching registered callback. OAuth tokens are stored only in ignored `data/gmail-token.json`; keep that file private.

Click **Check latest emails** in the Dashboard Gmail panel to check recent received mail. The default is 14 days and 150 messages; the UI accepts 1–30 days and 100–200 messages per scan. A scan reads at most one Gmail result page. If more matching messages exist, **Continue older emails** resumes that scan. **Check latest emails** always starts at the newest page and preserves an unfinished older scan. The date window, batch size, next page and cumulative counts survive Dashboard navigation and refresh in the same browser tab for up to 24 hours from the scan's start. **Clear position to change options**, inside the collapsible scan options, clears that position and unlocks the options. Recorded message IDs, including pending reviews, are checked together and skipped before fetching message details. The results separate newly checked messages from previously checked messages skipped; previously ignored unrelated messages without a saved reference may still be read again in a new scan. If Google rejects the saved authorization, DoorKnock reports that reconnection is required; reconnect in Settings before scanning again. Temporary Google service errors leave the connection available for retry.

The scan saves only a Gmail message/thread reference, matched application when known, timestamp, event code, and match reason in the local database. It does not store the message body, subject, sender, or attachments. Company plus role or requisition matches propose an application link. Hiring updates mentioning a saved company's name (including onboarding) can suggest possible applications even without the exact title; replies in a conversation already linked by a confirmed message can also enter review. These weaker matches remain unconfirmed and never infer an offer or completed onboarding. Application acknowledgments, rejections, recruiter/phone screens and uncertain messages appear in **Needs review** without changing any stage. The left queue lists newest emails first; the right panel handles one selected email. Selecting a review fetches its subject and text directly from Gmail for an inline preview. Preview content exists only in the current component memory: it is never written to the database, browser storage, or an application cache, and the response uses no-store headers. Switching emails cancels the previous request and clears its content. HTML becomes plain text; remote images and attachments are not loaded. Previews show up to 20,000 body characters, with a truncation notice. Loading errors offer Retry preview and the original Gmail link. Read the preview or open the original Gmail message, confirm or search for its application, then choose **Save link & next** to keep its stage unchanged, **Update progress** to record supported progress, or **Dismiss email**. Interview and assessment progress requires a confirmed date; closing requires a confirmed outcome. Older messages cannot overwrite later progress. Decisions advance to the next email. Selection, loaded pages and unfinished choices survive refresh in the same browser tab. **Processed** lists saved decisions; new decisions can be undone, including their generated timeline event and application link. Undo refuses to overwrite later progress. Legacy decisions without an undo record remain visible but cannot be undone automatically. Messages without an application or conversation match and without a recognizable application event are ignored. Each stage change records a timeline event with the Gmail message ID so it can be audited. A scan does not authorize stage changes; confirm each proposal after inspecting its source. No message is sent or modified in Gmail.

Job-board alerts are filtered using a combination of platform sender identity and recommendation/digest signals in the subject, body, or bulk-mail headers. LinkedIn, Handshake, and HiringCafe recommendation mail is excluded from matches and the review queue; direct application updates from the same platforms remain eligible. Filtered message IDs and fixed reason codes are retained locally for deduplication without saving sender, subject, or body. Existing pending review items are skipped on later scans along with other recorded messages. Previously recorded stage changes are not silently reversed.

### Interview preparation and feedback

1. **Confirm the invitation.** In **Update progress**, choose **Interview scheduled**, the round and the meeting date. The optional time uses the DoorKnock time zone shown beside the field. Event time is when the invitation was received. A meeting with a confirmed time follows the same instant across time zones. A date-only meeting keeps its calendar day. If a clock change skips or repeats the time, leave it blank until the instant can be confirmed.
2. **Open the brief.** Use **Open interview record** on Dashboard, then **Interview prep**. The same control appears in the task and job details. An interview stage by itself does not establish an appointment. Record a confirmed new date as another scheduled event. Use **Interview cancelled** only for an actual cancellation. It retires the selected meeting and preserves the stage. Elapsed time does not prove completion.
3. **Review examples.** The brief compares up to 12 topics from saved analysis and skill terms in the posting with the local evidence bank. Check analysis-only topics against the posting. Keyword overlap cannot establish proficiency. Keep each example within its stated scope. Confirm any recorded examples before relying on them. Pending evidence is excluded. Missing matches are prompts for review.
4. **Check the submission.** The last visible submission determines the resume version. Only a job-bound PDF with a matching recorded digest is checked for keywords. External, unknown, missing or changed versions stay explicit. The Documents tab can contain newer drafts.
5. **Practice in chat.** Choose a topic for **One question** or select **Five-question mock**. Preview or copy the request into your local DoorKnock chat. It includes record IDs and instructions. The agent can read the same brief through `backend.app.services.interview.prepare(application_id, event_id)`. If the event or selected topic key is no longer available, refresh and choose again. The practice prompt is a suggestion. The employer has not supplied the question.
6. **Review feedback.** The [interview workflow](.agents/skills/doorknock-interview/SKILL.md) coaches after a single answer or at the end of the mock. Keep answers in the conversation. Only the concise practice summary belongs in `workspace/interviews/<YYYY-MM-DD-company-title-shortid>/progress.yaml`. The brief can also read a valid legacy `workspace/interviews/<job_id>/progress.yaml`. Use **Refresh prep** after practice. Unreadable or mismatched summaries remain untouched.

Opening or refreshing a brief never updates the timeline, sends messages or marks the interview complete. The local preview request uses a loopback-only endpoint and is served without caching.

## 8. Running and verifying the system

- `run.ps1` starts the local service, with the Web UI and API at `http://localhost:8000` by default. The Web UI has Dashboard, Saved Jobs, Kanban, and Settings views. Job details provide JD, research, contacts, documents, and timeline tabs. Dashboard shows saved/ready jobs, applications with a recorded applied date, active pipeline records, follow-ups due within three days, a 12-week application chart, current stage counts, and **Next actions** for interviews, assessments, follow-ups, status checks and incomplete records. Current stage counts are a snapshot, not a conversion funnel; elapsed time does not establish an outcome.
- Dashboard opens by default. Desktop shows a compact summary above **Today’s work** and the **Gmail updates** entry. The task card shows the first three due items, with in-card scrolling for the rest. Both entries open centered, wide workspaces on desktop and full-screen queue/detail views on narrow screens. **Analytics** shows conversion metrics above the milestone bars; milestone buttons open a narrower application list. The weekly card shows labeled counts, the 12-week total, the average across completed calendar weeks (excluding the current partial week), and the highest weekly count. The always-visible current-stage snapshot sits below the weekly chart and remains distinct from historical conversions.
- **Application conversions** groups applications by their recorded submission date (last 30 days, last 90 days, or all time). Each role counts once per milestone, using visible timeline evidence on or after its application date. Interview scheduling or an interview-stage transition counts as reaching an interview, not completing one. Each percentage uses the same dated applications as its denominator. Median time to first interview signal uses only applications with recorded interview evidence. Incomplete records and recent applications still awaiting progress can limit these figures; no outcomes are inferred from a current-stage snapshot or from silence.
- Settings selects the AI provider. Confirm that it is configured before AI-based analysis, research, drafting, or Web UI document generation. Agent-authored documents can use the local CLI compilation path.
- Check Git status before changing code or this guide, and preserve existing work. After a repository change, run `uv run pytest tests`. If Windows cache or temporary-directory permissions block the run, use writable private paths inside the repo. Check the actual artifact and `tests/test_pii_leak_guard.py`; do not rely on a fixed test count.

This guide describes current capabilities. If it conflicts with the running code or a newer skill, inspect the difference and correct the documentation or implementation. Do not present planned behavior as shipped behavior.
