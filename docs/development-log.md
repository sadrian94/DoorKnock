# DoorKnock development log

Updated 2026-12-28 · [Handoff](../HANDOFF.md) · [Roadmap](roadmap.md) · [Project guide](../README.md)

## Release state

**Development paused on 2026-12-28 at Round 8.2.** The original Windows HEAD and cached origin/main had remained at `5100b13` despite Round 8.2 publication. With user authorization, a backup of 53,668 files was copied and verified; 7,590 working, private and handoff-archive file hashes matched. A temporary index based on fetched `2f397cf` confirmed that only eight modified Markdown files and one new HANDOFF.md differed. A backup branch preserved the old HEAD, and a mixed reset aligned only Git metadata and index. This documentation-only handoff commit collects those nine files, with no feature, application data or credential changes. The pre-handoff archive remains historical, not a patch to reapply to the new checkout.

The original checkout was reconciled with GitHub at **5100b13**. Rounds 6.5-6.8 shipped together at **b3ef483**, equivalent to local **03d9c17**. Rounds 7.5 and 8.1 shipped together at **a66abb6**.

| Work | Commit | Delivery | Backend / frontend tests at that milestone |
| --- | --- | --- | --- |
| Round 1 | 7dc16b4 | Pushed 2026-12-25 | 350 / 39 |
| Round 2 | Included in f012e03 | Published | 360 / 42 |
| Round 3 | f012e03 | Published, local cc6d6ba | 380 / 43 |
| Round 4 | 7f8c84b | Published, local 35bd14f | 385 / 45 |
| Round 5 P0 | Included in e565399 | Published | 105 targeted / 47 |
| Round 5 P1 | Included in e565399 | Published | 393 / 52 |
| Round 5 P2 | Included in e565399 | Published | 36 form tests / 57 frontend, full backend result unavailable |
| Round 5.5 | e565399 | Published, local 77ab126 | 408 in six groups / 57 |
| Round 6 | ce6c4b7 | Published, local a304675 | 422 in seven groups / 59 before dashboard follow-up |
| Round 6.5 | Included in 6.8 | Record review and skill names | 441 in eight groups / 61 |
| Round 6.6 | Included in 6.8 | Automated job discovery | 461 in nine groups / 61 |
| Round 6.7 | Included in 6.8 | Source handoff and recommendations | 483 in nine groups / 61 |
| Round 6.8 | b3ef483 | Published 2026-12-27 | 508 / 61 |
| Round 7 | 5100b13 | Published 2026-12-27 | 524 / 62 |
| Rounds 7.5 and 8.1 | a66abb6 | Published 2026-12-27 | 539 / 62 |
| Round 8.2 | 2f397cf | Published 2026-12-27 | 545 / 62 |

Counts describe separate runs and must not be added across rounds. Round 2 and Round 3 share one commit. The Typst literal tilde fix c9c6a8f preceded Round 1.

## Round 8.2 - Discovery and recommendations, 2026-12-27

The inbox now separates first observations from posting dates and computes picks across the complete filtered feed. Recognized board aliases share an observation date and dismissal. Filtering or opening a plan does not run a new search. Failed boards can be checked separately. The headless command shares the server's existing once-per-day claim.

Synthetic checks cover process restarts, duplicate aliases, state restrictions, two screen sizes, source recovery and read-only recommendations. The four public probes failed to resolve hosts in the network-restricted runner. No live schedule was enabled.

Two isolated replays of five public results from the ChatGPT handoff retained five original links, two picks and zero saved jobs or applications. The final suite passed 545 backend and 62 frontend tests. A separate browser check timed out during a concurrent rebuild, then passed at both widths against a stable production build. Two dependency deprecation warnings and a 510.93 kB bundle advisory remain.

## Round 8.1 - Daily plan, 2026-12-27

**Verification.** All 539 backend tests and 62 frontend tests passed. The production build succeeded. Two dependency deprecation warnings and a 509.46 kB main bundle advisory remain. The Windows run used a checkout-local cache and a fresh temporary directory.

```powershell
$env:UV_CACHE_DIR="$PWD\.uv-cache"
uv run pytest tests --basetemp=.pytest-tmp/round81-final-01 --durations=10 --tb=short
```

The dashboard and local chat command share a plan built from scheduled actions and eligible saved roles. The plan preserves all deadlines in their preparation window, includes follow-ups and fills available slots using saved fit. The optional browser comparison remains in the shortlist. Loading a plan never applies for a role or marks an interview complete.

## Round 7.5 - Reliability, 2026-12-27

**Handoff.** The Git preflight reports checkout signals, HEAD, working tree, privacy boundary and cached divergence. Live checks are optional. DNS was unavailable in this runner. GitHub comparison confirmed the baseline independently.

**Discovery.** Public search through ChatGPT returned three listings. Two isolated Inbox replays retained all three links with zero saved jobs or applications. Local HiringCafe, Greenhouse, Lever and Ashby calls failed at DNS. A synthetic daily check survived process restart without a second request. No production schedule was enabled.

**Forms.** Chrome radio and listbox checks took 0.25 s in isolation and 0.26 s in the mixed test group. A two-step synthetic Workday-style form left navigation, consent and submission untouched. Edge closed at startup and a separate temporary profile timed out. Live Workday remains unverified. The apply skill directory was read-only, so the repository contract points to the current controls in the form guide.

**Interview.** Chrome at 375 and 1280 pixels opened the timeline from the plan, copied practice instructions, refreshed a simulated summary with a skipped question and rejected a stale invitation. Synthetic descriptions covered aliases and substring collisions. Conversational coaching quality remains unverified.

## Round 7 - Interview preparation and feedback

**Entry and schedule.** [Interview prep](../frontend/src/components/InterviewPrep.tsx) opens from an active invitation. The original event ID ties the brief to a meeting. The separate progress form accepts an optional local start time and a confirmed cancellation. The dashboard sorts same-day interviews by known start times. Elapsed starts leave the upcoming slot without implying completion.

**Preparation.** The [local reader](../backend/app/services/interview.py) checks the selected application and active event, matches skill terms to eligible examples and verifies the recorded resume version and digest. An analysis-only topic, a missing example and an unavailable resume are distinct states. Keyword matches still require judgment.

**Feedback.** The [guide](../workflow.md#interview-preparation-and-feedback) describes one-question practice and a five-question mock. The copy action includes local identifiers and instructions. The brief reads only validated practice summaries. Practice stays separate from employer events.

**Verification.** [Synthetic tests](../tests/test_interview_prep.py) cover time changes, replacement and cancellation, stale links, evidence filtering, a changed PDF and malformed summaries. Chrome at 375 and 1280 pixels exercised both modes, a simulated clipboard and refresh after rescheduling. The tests compare application, timeline and outreach records before and after preparation. A live chat coaching session remains unverified.

## Round 6.8 - Discovery reliability

**State checks.** [Remote review](../backend/app/services/discovery_review.py) recognizes residence-only wording, required locations, lists and exclusions. Conflicting evidence, or an unknown work mode with a selected state, prevents a pick. The listing and its original link remain available. Generic US remote listings can still appear with eligibility unconfirmed.

**Ranking.** [Discovery Inbox](../frontend/src/components/DiscoveryInbox.tsx) shows earned, missed and unknown criteria. With earlier signals equal, 7/9 earns +5 net and ranks above 4/4 at +4. The percentage covers known preferences only. AI Fit Score stays separate. Newest first sorts by local posting day before pagination and keeps the same pick badges. Future and unknown dates go last.

**Public handoff.** The [preview command](../backend/scripts/hiringcafe_inbox.py) accepted 12 public HiringCafe listings without creating a database. An isolated import retained all 12 original links. Replaying created no jobs or applications. An invalid count left the snapshot intact. With synthetic controls in place the same batch produced 7 active, 1 tracked, 3 filtered and 1 dismissed.

**Quality check.** Four listings received picks. The comparison uses four per view, one source and synthetic entry or mid-level Data Analyst preferences. A title and level match is only a proxy for relevance.

| Measure | Picks first | Newest first |
| --- | --- | --- |
| Matching title and level | 2/4 at positions 1 and 2 | 2/4 at positions 2 and 4 |
| State eligibility confirmed | 0/4 | 0/4 |
| State eligibility unresolved | 4/4 | 4/4, including one flagged location |
| Repeated employer and title groups | 0 | 0 |

The five distinct public descriptions across both views revealed no missed explicit state exclusion. One had both hybrid and remote tags. This sample cannot establish higher accuracy or interview conversion.

**Connectivity.** ChatGPT public search worked. Direct local requests to HiringCafe, Greenhouse, Lever and Ashby each failed to connect. Offline tests covered a populated Lever fixture, empty results, HTTP 429, the 2 MiB limit, recovery after a failed refresh and one daily attempt across database reinitialization. No account connection, production import or daily schedule was enabled.

**Verification.** [Inbox tests](../tests/test_discovery_inbox.py) covered state restrictions, score explanations, unknown criteria, local posting dates and sorting across pages. Chrome checked both 375 and 1280 pixel widths. The release checks include the Python suite, privacy guard, frontend tests and production build.

## Discovery review 2026-12-27

**Decision.** Use HiringCafe public search through ChatGPT as the primary on-demand source. Account access required OAuth and was not verified. The user deferred connection attempts. Private Saved Jobs, Saved Searches and resume data are outside the current workflow. Daily checks apply only to configured employer boards and were disabled at review time.

### What was verified

| Path | Evidence | Remaining limit |
| --- | --- | --- |
| Public search | The earlier ChatGPT search returned 20 HiringCafe results for review. | Direct access from the local Python service failed in the managed environment. |
| Real listings in isolation | The Round 6.6 replay processed 392 listings through the inbox. HiringCafe supplied 20, Greenhouse 366 and Ashby 6. The Lever response was empty. | Responses were obtained separately. The replay did not verify a live backend connection or a populated Lever feed. |
| Local review | URL deduplication, dismissal and restoration, two-page navigation at 375 and 1280 pixels, and one scheduled attempt per day worked in isolation. | The replay preceded the Round 6.7 ranking changes. The new state checks and handoff were exercised with synthetic data. |
| Handoff | The [preview and replacement workflow](../workflow.md#hiringcafe-search-handoff) validates public job links. Replacement affects a separate ChatGPT source. | A search does not synchronize results automatically. The [Round 6.8 replay](#round-68---discovery-reliability) subsequently verified the handoff in isolation. |

### Findings reproduced in Round 6.7

1. **Remote restrictions can be missed.** With a synthetic Colorado search and a US remote location, “Ohio residents only” and “Candidates must be located in Ohio” both received a pick. “Remote in Ohio only” was flagged and skipped. A generic US label can still receive a pick while eligibility is unconfirmed. See [state checks](../backend/app/services/discovery_review.py).
2. **The percentage alone cannot explain the order.** In the same test, 7/9 (78%) ranked ahead of 4/4 (100%). The [inbox](../backend/app/services/discovery_inbox.py) compares earned points minus missed points, giving 5 and 4 respectively. Source freshness, location flags and missing filter data also affect order. This is independent of AI Fit Score.
3. **Application guidance differs across documents.** The [local application workflow](../.agents/skills/doorknock-apply/SKILL.md) still treats radio groups as manual. The [repository contract](../AGENTS.md) and [form guide](apply.md) describe limited support for labelled native groups and linked single-choice menus. Unsupported controls still need manual review.

**Regression check.** All 483 Python tests across 37 modules passed after reruns in nine offline groups. The first concurrent run hit a 1.8-second Playwright radio-control timeout in `test_choices_require_review_and_read_back`. All 42 tests in that group passed when rerun alone without code or timeout changes. The cause remains unresolved. The privacy guard flagged an account-specific link in the draft log. Replacing it with the commit ID resolved the finding. The production build and all 61 frontend tests passed.

This documentation review led to the [Round 6.8 changes](#round-68---discovery-reliability). No account reconnection, application changes, scheduler activation or publication occurred during the review.

## Round 6.7 - Discovery quality and connectivity

**Source checks.** The initial integration test replayed 392 real public listings through an isolated inbox. Lever supplied only an empty list. The managed environment could not directly connect to any of the four services on retest. The new [HiringCafe handoff](../workflow.md#hiringcafe-search-handoff) validates original display links and separates user-requested ChatGPT snapshots from the direct feed. Failures keep the last good response.

**Recommendations.** The optional local profile score awards four points for a matching role, two for level, one for industry and up to two for a specified annual USD minimum. Missing signals are omitted. Ordering also considers source age, location restrictions, missing information, feedback and posting age. A US remote label cannot confirm state eligibility. Picks skip flagged state restrictions, stale results and known older posts. Equivalent company and title groups get a single pick with links to compare related openings.

**Verification.** Synthetic cases include cross-page duplicates, new versus old snapshots, eligibility rules, salary ranges, malformed handoffs and concurrent dismissal changes. The 37 Python modules ran in isolated offline groups, with Chrome at 375 and 1280 pixels. The frontend build and suite passed. No live profile changes, imports or schedule activation.

## Round 6.6 - Automated job discovery

**Sources.** [HiringCafe](https://hiringcafe.com/documentation/hiringcafe-chatgpt-app) runs on explicit request. Only the search criteria and matching response context go to the public MCP tools. The scheduler checks configured [Greenhouse](https://developers.greenhouse.io/job-board.html), [Lever](https://github.com/lever/postings-api) and [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) employer boards. It uses fixed API hosts, public address checks, no redirects, the existing 2 MiB response limit and at most three parallel requests. A failed check retains the last good snapshot and marks it stale.

**Persistence.** Startup adds four discovery tables. No schedule is active until configured. The server checks the local hour once per minute, claims a daily attempt in SQLite and releases the write lock before network access. A temporary lease prevents overlapping runs. Interrupted or failed attempts can be retried manually. The next scheduled attempt is the next local day.

**Ranking and review.** Exact tracked listing URLs are hidden. Shared application links, requisitions and similar roles remain reviewable. Fresh results precede stale ones. Fewer unknown filter values rank higher, followed by optional employer history and local first-seen time. Feedback is bounded to two points in either direction, with no effect on Fit Score. The user can restore a current dismissal or clear all dismissal history. Drafts reuse the existing guarded import. No automatic analysis, recon, application or external account changes.

**Verification.** The new module covers source parsing, transport limits, scheduling, concurrency, local filters, feedback, duplicates and browser flows at 375 and 1280 pixels. The production build and frontend suite passed. All 37 Python modules ran in nine disjoint offline groups using the repository virtual environment. Public source responses were simulated. No live queries, settings changes or imports were made against the user's installation.

## Round 6.5 - Record review and skill names

**Review records** opens from Dashboard analytics. Check history links to the original timeline for unresolved outcomes and archive discrepancies. Ready to archive accepts up to 100 selected, closed applications with a recorded outcome and an active job listing. The preview shows the previous job status and the last verified closure date when available. Unknown dates stay unknown.

**Confirm archive** rechecks each selection in one transaction. A changed status, record version, outcome or displayed closure date invalidates the batch. Only the job listing status and update time change. A separate local table tracks repairs for undo after reload. Undo requires the latest outstanding batch to be intact and the job and application versions to match. Startup creates the table without backfilling any history.

**Skill gaps and Weekly review** combine exact aliases such as Excel and Microsoft Excel once per posting. Advanced Excel remains separate. Search accepts aliases. Browser notes that disagree are flagged for manual review. No skill is added to the candidate profile.

**Verification** used synthetic records and local Chrome at 375 and 1280 pixels. Both widths covered archive preview, undo after reload and explicit resolution of conflicting skill notes. All 36 Python modules ran in eight disjoint offline groups, including the privacy guard. The frontend tests and production build passed. The live database was inspected read-only. No real archive or undo was performed.

## Dashboard follow-up - 2026-12-26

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
