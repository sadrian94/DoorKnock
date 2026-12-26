# DoorKnock development log

Updated 2026-12-26 · [Roadmap](roadmap.md) · [Project guide](../README.md)

## Release state

The latest verified local snapshot is **77ab126**. The last confirmed GitHub main revision at the previous push attempt was **7dc16b4**. The later commits were made in separate local checkouts because the original Git metadata was read-only. The working files in the original checkout include changes beyond its HEAD. Do not use its branch indicator alone to determine release status.

| Work | Commit | Delivery | Backend / frontend tests at that milestone |
| --- | --- | --- | --- |
| Round 1 | 7dc16b4 | Pushed 2026-12-25 | 350 / 39 |
| Round 2 | Included in cc6d6ba | Local | 360 / 42 |
| Round 3 | cc6d6ba | Local 2026-12-26 | 380 / 43 |
| Round 4 | 35bd14f | Local 2026-12-26 | 385 / 45 |
| Round 5 P0 | Included in 77ab126 | Local | 105 targeted / 47 |
| Round 5 P1 | Included in 77ab126 | Local | 393 / 52 |
| Round 5 P2 | Included in 77ab126 | Local | 36 form tests / 57 frontend, full backend result unavailable |
| Round 5.5 | 77ab126 | Local 2026-12-26 | 408 in six groups / 57 |
| Round 6 | Uncommitted | Working tree 2026-12-26 | 422 in seven groups / 59 |

Counts describe separate runs and must not be added across rounds. Round 2 and Round 3 share one commit. The Typst literal tilde fix c9c6a8f preceded Round 1.

## Dashboard follow-up — 2026-12-26

- Job cards, import previews and job details show numeric fit scores. The same colors identify ranges in Analytics. Missing scores remain unscored. Explicit dealbreakers and shortlist review checks remain in place.
- Skill gaps combines eligible saved jobs and dated applications across all stages. It uses structured requirements, groups repeated listing links and links each skill back to its source jobs. No personal skill is inferred from frequency.
- Application conversions includes confirmed rejection with a drill-down to the underlying records. The main dashboard drops the separate first-month panel. Weekly review retains an expandable file comparison based on confirmed submissions.
- Interview rate by fit score uses the selected submission range and outcomes recorded through today. For longer ranges, an optional comparison limits outcomes to the first 30 days and excludes newer applications. The original score snapshot takes precedence over a later rematch.

## Round 6 — Local discovery and duplicate review

**Saved → Job discovery** searches stored descriptions and job metadata across stages in pages of 20. Possible duplicates show up to five related records per search result. A separate comparison accepts up to 50 public HTTPS links, optionally with tab-separated title, company and location. It checks stored jobs and preceding rows without fetching or importing them.

**Matching** uses the existing listing URL rules, shared application links, selected requisition identifiers and normalized employer plus title. Different locations remain visible. These signals cannot confirm availability, submission or two roles being identical. No records are merged or deleted.

**Import** reuses an exact listing URL. Both UI save paths send an empty `reviewed_matches` list initially. A 409 returns the current matches. After explicit confirmation, the UI sends those summaries back under the same field. The transaction checks stage, submission date, reasons and displayed details again. Legacy callers omitting the field keep their existing URL-only behavior. No schema change or new provider is required.

**Verification** used synthetic data and Chrome at 375 and 1280 pixels. The production build and 59 frontend tests passed. Automatic review stopped a combined `uv run pytest tests` run after detecting an attempted Visual Studio telemetry connection. A retry was stopped. All 35 Python test modules were then run in seven disjoint groups with outbound connections restricted, including the privacy guard. Existing import retry tests caught an extra response field, now limited to callers requesting duplicate review.

## Round 5.5 — Stability and reliability

- **Forms** inspect section headings, legends, linked descriptions and control names. Detected third-party fields and repeated identity fields stay manual. A changed field context requires a fresh scan. These checks depend on markup.
- **Reminders** retain a scheduled task through a reply or a submission that leaves the stage unchanged. Rescheduling, completion and explicit stage corrections supersede the old task.
- **History** derives a missing application date from the earliest visible confirmed submission. Job details, Kanban and Dashboard follow deletion and restoration without a database rewrite. Analytics keeps the local day recorded at confirmation and uses the original applied date for older transitions when available. A historical offer can count without reopening a closed job.
- **Match analysis** accepts the first usable description or brief, shows the scope of evidence shared and refreshes the shortlist after the response. Synthetic Chrome tests use the built app, a temporary database and a mock AI provider.

All 34 Python test modules passed in six disjoint offline groups. Forms and browser UI accounted for 42 tests, cadence and dashboard analytics 80, API and core services 75, Gmail 64, privacy and contracts 26, and document, time and fetch tests 121. The production build and 57 frontend tests passed. This covers P2 in the current working tree. Live ATS forms, Edge and a real provider were outside this verification.

Git inspection confirmed that the original HEAD 0cf8fbe and c9c6a8f have identical file trees. The separate local history runs from c9c6a8f through 7dc16b4 and cc6d6ba to 35bd14f. The original checkout still carries later changes. No branch, index or remote was updated.

## Round 5 P2 · Weekly review

The production build and all 57 frontend tests passed. Synthetic Chrome checks at 1280 and 375 pixels verified the report, job navigation, skill assessment changes and Sunday-to-Monday refresh. The database remained unchanged. All 36 backend form tests passed. The remaining backend run lost its session and automatic review blocked a rerun due to an outbound Visual Studio telemetry attempt. Round 5.5 subsequently covered all modules in isolated groups.

- **Dashboard → Weekly review** loads a local report on demand. It compares the last complete Monday–Sunday week with the preceding week. First recorded milestones use their own dates, so a reply can belong to an older application. After a calendar rollover, refresh the dashboard before opening a new report.
- Interview rates use the two most recent submission weeks whose Sundays were at least 30 days ago. Each application has the same observation window from day 0 through day 29. Resume counts use only the more recent of those two weeks. Current recurring skills reflect saved listings and browser-local assessments, without assuming a historical trend.
- The report gives one suggestion. It prioritizes recurring skills marked as needing evidence or practice, then incomplete resume tracking and observed interview outcomes. Sparse data leads to a review of unassessed requirements, recent records or saved openings. Job links open the relevant local detail. No application changes, new provider calls, scheduling or sending are part of the report.

## Round 5 P1 · Shortlist preferences and skill review

All 393 backend tests passed in two isolated groups using the local virtual environment. The 357 tests outside the two application form modules included the privacy guard. The other 36 ran separately with external browser connections restricted. Two dependency deprecation warnings remain. All 52 frontend tests and the production build passed. Synthetic Chrome checks at 1280 and 375 pixels verified ranking changes, comparison, preference reset, skill status persistence and posting edits without changing application history.

- **Edit posting details** records confirmed publication and open-check dates, industry and listed USD minimum with a pay period. The local database adds a nullable field at startup. Existing jobs start with unknown details. Saving checks the previous values and preserves the original salary, stages and timeline.
- **Ranking preferences** enables a local comparison with fit order. Preferences and skill assessments stay in browser storage for this origin. Clearing site data removes them. The dashboard does not infer them from applicant answers or transmit them to employers.
- **Skill gaps** groups structured requirements from saved analyses by distinct listing URL, ignoring common tracking parameters. Coverage excludes listings without usable links, previous applications and high-risk matches. Similar skill names and different URLs for the same requisition can still count separately. A user marks whether evidence exists, is needed or a gap is confirmed.
- The import API accepts optional `posting_facts` with `published_on`, `verified_open_on`, `industry`, `minimum_usd` and `period` (hour or year). Use confirmed dates in YYYY-MM-DD format. Omit unknown values. A duplicate import leaves the existing listing untouched.

## Round 5 P0 · Job Intelligence

- Dashboard now compares all dated applications with 30 full days of observation. It counts each recorded outcome once per application during days 0 through 29. Acknowledgements, silence and undated closing outcomes do not count as confirmed replies or rejections. Reviewed Gmail closures use the recorded outcome. New manual closures retain their explicit outcome in the timeline.
- Resume results group identical published files by full digest, with links back to jobs and their local versions. External, omitted and unconfirmed selections stay separate. Conflicting snapshots remain unconfirmed. Small samples cannot establish which resume caused a result.
- Today's shortlist sits below dated actions. It ranks saved roles by existing fit, flags missing details and separates questionable records for review. No automatic research, preference changes, effort tracking or historical weighting was added.
- Verified 102 backend tests covering the dashboard, job intelligence, readiness, cadence and Gmail sync, plus all 3 privacy checks. All 47 frontend tests and the production build passed. In Chrome at 1280 and 375 pixels, synthetic records opened from shortlist and resume details, only local GET requests were observed and the database dump stayed identical.
- Automatic review blocked an outbound Application Insights telemetry request during the P0 suite. The targeted checks used the local virtual environment with AnyIO enabled, outbound Python connections blocked and subprocesses limited to local Git for the privacy checks. P1 completed the full regression suite in isolated groups.

## Round 4 · Application readiness and Windows launch

- Prepare application checks the saved destination, contact coverage, optional US answer coverage, verified resumes and recorded submissions. A shared posting or application URL prompts an inline comparison. It does not establish a duplicate by itself.
- Start assistant opens a local Windows terminal. The process checks selected versions again. The user reviews the target before OPEN and the proposed values before FILL. The launch guard covers one backend process.
- Verified the production interface against synthetic records, the Windows launch and cancellation path, and the frontend build. A complete backend run passed with two dependency warnings. A subsequent rerun was interrupted by an external telemetry restriction. No real application was sent.

## Round 3 · Answer memory and multi-page forms

- Added scoped answer reuse, a redacted memory report, equivalent question matching, and explicit US job selection. Unresolved, expired and conflicting answers require review.
- Added labelled radio groups and supported single-select listboxes. Each new page requires a fresh scan. Navigation, consent and submission remain manual.
- Tested synthetic forms in Chrome. Edge startup failed in the test environment. Live Workday compatibility remains unverified.

## Round 2 · Application preparation

- Added job-specific PDF selection and a copyable browser command. The job ID, version and content digest bind each selection to the reviewed file. Neither attachment defaults to the newest version.
- Tested stale documents, cancellation, ambiguous upload fields, job switching and mobile layout. Chrome filled synthetic attachments without submitting.

## Round 1 · Local controls and outcome records

- Made company research opt-in, added verified job-bound attachments, and recorded confirmed submission snapshots with posting context and selected documents.
- Expanded daily actions and application analytics. A prepared file does not establish that it was submitted.

## Maintaining this log

For each completed round, record the date, user-visible change, commit and delivery status, tests actually run, and outstanding limitations. Keep planned work in the roadmap. Use synthetic examples and keep candidate details, answer values, application records and personal metrics out of both documents.
