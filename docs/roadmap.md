# DoorKnock roadmap

Paused 2026-12-28 · [Handoff](../HANDOFF.md) · [Development log](development-log.md) · [Workflow](../workflow.md)

**Round 8.2 connects [employer board discovery](../workflow.md#employer-board-discovery) with the local [daily plan](../workflow.md#daily-plan).** Keep daily checks off until direct board connectivity is verified.

## Restart priorities

These are proposals. This roadmap does not authorize changes to a checkout, schedule, job record or external service.

| Order | Proposed outcome | Acceptance check |
| --- | --- | --- |
| P0 · Reproduce 8.2 | Use a clean checkout. Review the handoff documents separately. Give each chosen editor or model the same read-only task. | Each identifies the same branch, commit and scope. Build and test with a stable frontend. Use synthetic records. |
| P0 · Check integrations | Separate network policy failures from source failures. Recheck Edge startup and interactive interview practice independently. | Record source, time, count or error. Exercise a populated board, an empty result and a failed refresh. Check that skipped questions are absent from practice summaries. |
| P1 · Round 8.3 application preparation | Combine existing readiness, evidence, document verification and answer preview for **one selected role**. Show unresolved decisions and the source of each suggestion. | Stop on a changed PDF, conflicting answer or mismatched role. Preview makes no employer request. Cancelling leaves submission state and timeline unchanged. |
| P2 · Discovery quality | Compare ranked picks and newest-first across several employers with verified location requirements. | Show sample size, duplicate picks, missed restrictions and unknowns separately. Track useful roles reviewed per session. |
| P3 · Follow-up and learning | Review suggested replies and interview practice needs from confirmed records. | Keep messages as drafts. Distinguish missing data from negative outcomes. Compare outcomes only with dated cohorts and adequate coverage. |

**Measure before expanding automation.** Compare the old and proposed preparation paths on the same synthetic jobs. Record repeated questions, manual edits, missing facts, wrong attachments and preparation time. Resolve incorrect documents and unsupported claims before expanding scope. Defer automatic submission, permanent account linking and replication of personal data.

## Current direction

| Area | What works today | Boundary |
| --- | --- | --- |
| HiringCafe | Primary public search through ChatGPT on request. The [handoff](../workflow.md#hiringcafe-search-handoff) previews results and can replace a separate inbox snapshot with explicit authorization. | Account linking is deferred. Public discovery does not require Saved Searches, Saved Jobs or resume access. No automatic HiringCafe polling. |
| Employer boards | Configurable Greenhouse, Lever and Ashby checks run while the local backend is up. | Daily checks are off. Verify live access on the target machine before relying on them. |
| Discovery Inbox | Review new leads, compare similar openings and inspect up to five picks. | Picks are computed from available results when the inbox loads. A pick does not establish state eligibility, current availability or a verified skill match. |
| Saved and Dashboard | Reviewed saves, optional Fit Score, shortlist, application analytics, record review and Weekly review. | An inbox lead becomes a saved job only through a confirmed import. Application history requires confirmed events. |

## Round 6.8 - Discovery reliability

| Area | Result | Remaining work |
| --- | --- | --- |
| State restrictions | [Remote review](../backend/app/services/discovery_review.py) flags residence-only rules, exclusions and contradictory locations. Restricted leads remain accessible without pick badges. | Compare the summary against employer postings for missing restrictions and conflicting work modes. |
| Ranking | The preference breakdown explains net points and missing data at mobile and desktop widths. Newest first preserves picks across pages. | Keep AI Fit Score separate. Review whether better coverage helps users choose jobs. |
| Public handoff | The [preview command](../backend/scripts/hiringcafe_inbox.py) and isolated replay retained 12 original links. Malformed input left the snapshot intact. | Continue with public search on request. Account linking remains deferred. |
| Live connectivity | All four local routes failed DNS resolution in the restricted runner. A synthetic board check ran once across two independent processes. | Verify the local HiringCafe route, Greenhouse, Ashby and a populated Lever board on an authorized network. |
| Recommendation quality | Both orders returned two title and level matches in the first four. Picks first placed them first and second. None had confirmed state eligibility. | Repeat with more sources and employer-verified eligibility. Keep unknowns separate and report the sample size. |

### Release and maintenance

- [x] Reconcile the historical Round 7 baseline at `5100b13`. The backup retained the earlier checkout.
- [x] Reconcile the original Windows checkout to Round 8.2 `2f397cf` with a verified backup; publish the documentation-only handoff. Verify the chosen checkout and remote again before new development. [Recovery notes](../HANDOFF.md)
- [x] Recheck Chrome radio controls individually and in a browser test group. No timeout change required.
- [ ] Align the [local application workflow](../.agents/skills/doorknock-apply/SKILL.md) with the [form guide](apply.md) on SESSION, US scope, native radio groups and linked single-choice listboxes. Retain manual handling for unsupported controls.
- [ ] Recheck Edge startup and a representative Workday form with synthetic data in an authorized environment. Document unsupported widgets.

## Round 7 — Interview preparation and feedback

- [x] Open a read-only brief from the scheduled task or job record. Show the role, round, original record date and local start time when known.
- [x] Handle date-only invitations, time-zone changes, rescheduling, confirmed cancellation, restored events and completion.
- [x] Compare posting and analysis topics with eligible evidence and the verified submission PDF. Identify missing examples and uncertain sources.
- [x] Offer one-question and five-question practice handoffs. Read job-specific feedback without saving answers or changing application history.
- [x] Replay a synthetic chat handoff, skipped question and summary refresh in Chrome. The test substitutes a simulated chat writer.
- [ ] Verify coaching quality and summary authoring with an interactive chat client. Check ambiguous terms against broader job descriptions before expanding topic matching.

## Rounds 7.5 and 8.1

- [x] Add a read-only Git preflight, distinguish cached tracking data from live checks and document agent handoff.
- [x] Show upcoming deadlines within preparation windows, due reminders and ranked saved roles in one local plan. Keep review-only roles separate.
- [x] Open the relevant timeline or job from the plan and support a read-only local chat command.
- [ ] Verify Edge startup and live board access outside the restricted runner before enabling any scheduled discovery.

## Round 8.2 - Discovery and recommendations

- [x] Support a single due check outside the web server using the existing daily claim. Keep HiringCafe manual.
- [x] Count newly observed listings, filter picks across pages and exclude failed snapshots from both views.
- [x] Keep the original first observation and dismissals across recognized board links. Keep different tenants and uncertain identifiers separate.
- [x] Show pending and failed boards. Allow a targeted retry, and provide public connection diagnostics.
- [x] Include cached recommendations in the read-only daily planning command.
- [ ] Confirm direct public connectivity for the selected employers in a network-enabled checkout.

## Later proposals

Later work includes application preparation, communication review, coaching and outcome analysis. Keep decisions reviewable and require separate authorization for external actions. Account-linked HiringCafe automation remains deferred unless requested again.

---

## Earlier rounds and design decisions

The sections below preserve implementation history. Current priorities and outstanding checks are listed above.

## Round 5 · Job Intelligence

Help the applicant decide which saved roles deserve attention and measure whether those choices lead to interviews. Start with the existing [analytics service](../backend/app/services/analytics.py), [submission records](../backend/app/services/submission.py) and [dashboard](../frontend/src/components/DashboardView.tsx).

### Measures

| Measure | Definition | Guardrail |
| --- | --- | --- |
| Interviews per 100 applications | 100 × applications reaching an interview milestone by today / dated submissions in the selected range | Count multiple rounds once. Optionally compare days 0–29 for applications with at least 30 full days of history. |
| Active minutes per interview | Total confirmed preparation and application minutes for the measured cohort / applications reaching interview | No verified effort history yet. Show unavailable until coverage is sufficient. Elapsed days to interview measure waiting time. |
| Reply and rejection rates | Distinct submitted applications with the relevant confirmed event / eligible submissions in the same window | Separate acknowledgements from substantive replies. Silence is not rejection. A reply and a rejection can both occur. |

### P0 · Published

| ID | Deliverable | Acceptance criteria |
| --- | --- | --- |
| JI-01 | Extend application analytics | Reuse existing interview milestones and score bands. Show cohort size, date range, exclusions and outcome counts. Test duplicate events, reversals, missing dates, recent submissions and empty cohorts. |
| JI-02 | Resume performance | Use confirmed submission snapshots. Keep unknown, external and omitted resumes distinct. A version number is local to one job. Compare identical files by digest and strategies only by explicit labels. Show small-sample caveats and avoid causal claims. |
| JI-03 | Daily shortlist | Rank eligible saved roles with a reason, missing inputs and next action. Exclude confirmed submissions and closed roles. Flag possible duplicates. Keep dated follow-ups and interviews visible. Test deterministic ties and missing data. |

The [shortlist](../backend/app/services/shortlist.py) shows the top three saved roles and lets the user expand the rest. Equal scores sort by company, title and job ID. Missing pay or location is shown on the card. Unusable links, duplicate signals, unreliable analysis, potential dealbreakers or missing scores put a role in **Needs review**. A shared link alone never establishes a prior submission.

### Ranking experiment · Opt-in

Fit order remains the default. In **Ranking preferences**, enable personalization to try the weights below. **Compare fit order** temporarily restores the baseline. The priority score measures preference alignment and cannot predict an interview.

| Signal | Points | Evidence required |
| --- | ---: | --- |
| Experience and skill fit | 35 | Saved match score |
| Title and industry | 20 | Keyword matches against title and confirmed industry |
| Required qualifications | Off | Already considered in the fit score |
| Freshness | 10 | Publication age within the selected limit, inclusive |
| Compensation, location and work mode | 10 | Confirmed USD minimum in the same period, location terms and work mode |
| Historical outcomes | Off | Requires evaluation against fit order |

Each group averages only known, selected criteria. Divide the earned points by the total available points and scale to 100. Ties retain fit order. Missing scores and potential disqualifiers remain in **Needs review** regardless of preferences.

### P1 and P2

- [x] **P1 · Freshness** - Distinguish publication, import and last verification dates. An old listing alone cannot establish closure.
- [x] **P1 · Personal matching** - Store opt-in preferences in the current browser. Keep them separate from employer-facing answers.
- [x] **P1 · Skill gaps** - Count distinct target listings and separate missing evidence from confirmed gaps. Suggest a project only for confirmed gaps across at least two listings.
- [x] **P2 · Weekly review** - Open **Weekly review** from Dashboard for one suggested action, weekly activity, interview rates from fully observed weeks, resume results and current skill demand. No schedule or delivery is enabled.

### Open decisions

1. Choose whether to track effort through optional manual entries or a user-controlled timer. Define minimum coverage.
2. Define resume strategy labels and minimum sample sizes before comparing strategies.
3. Validate the shortlist against a simple fit-only baseline before using past outcomes to change rankings.

### Completion checks

- [x] Validate formulas on synthetic cohorts, including a zero denominator and deleted or restored events.
- [x] Verify that opening the dashboard leaves synthetic application state unchanged and makes only local reads.
- [x] Run targeted backend tests, the privacy guard, frontend tests and production build. Check desktop and mobile views.
- [x] Verify all backend test modules including P2 in Round 5.5.
- [x] Record the verified result and remaining limits in the development log.

## Round 5.5 — Stability and reliability

- [x] Keep recognizable third-party sections and ambiguous repeated identity fields manual. Recheck the field context before filling.
- [x] Preserve scheduled interviews and assessments across replies. Respect completion, rescheduling, explicit pauses and stage corrections.
- [x] Count confirmed backfills without regressing stages. Preserve submission snapshots across timezone changes and recognize historical offers.
- [x] Enable first-time analysis from an eligible description or brief. Refresh the shortlist after analysis and disclose the evidence shared with the AI provider.
- [x] Verify all 34 Python test modules in isolated groups, the frontend suite and production build. See the [development log](development-log.md) for limits.

## Round 6 — Local discovery and duplicate review

- [x] Search all job stages, including archived records, with title, employer, location, source and description keywords.
- [x] Compare up to 50 pasted listings against local history and earlier rows. Separate invalid links, repeated URLs, existing listings, potential matches and listings with no match.
- [x] Explain match reasons, show submission history and open the original record. Leave similar roles separate unless the existing URL already identifies a record.
- [x] Check again during direct and analyzed imports. Require fresh review when a matching record's visible details change.
- [x] Evaluate additional discovery sources separately. See Round 6.6 for provider boundaries and validation status.

## Round 6.5 - Record review and skill names

- [x] Separate closed applications with known outcomes from discrepancies that require checking the original timeline. Keep unknown outcomes unresolved.
- [x] Preview selected job status changes, reject stale batches in full and allow undo after reload. Keep application history and conversion counts unchanged.
- [x] Count exact skill aliases once per posting, keep qualifiers distinct and surface conflicting browser notes in Skill gaps. Use the same groups in Weekly review.

## Round 6.6 - Automated job discovery

- [x] Support interactive HiringCafe public job searches and optional daily Greenhouse, Lever and Ashby employer checks.
- [x] Keep local filters, optional employer preference ranking and dismissal history separate from AI Fit Score. Support clearing feedback.
- [x] Reuse the existing duplicate review and explicit import flow. Isolate failed source refreshes and show the last successful check.
- [x] Exercise schedule recovery, concurrency, source fixtures, dismissals and import on synthetic data at two viewport widths.
- [x] Replay public results through the isolated inbox. Round 6.8 adds an initial ranking comparison. Live API verification remains open.

## Round 6.7 - Discovery quality and connectivity

- [x] Distinguish connection, timeout, response size, HTTP and parsing failures. Support a preview-first handoff from the HiringCafe results display.
- [x] Offer local cities or remote work, state checks, same-batch comparisons across pages and stale snapshot warnings.
- [x] Rank with optional local preferences and show up to five distinct picks. Keep the submitted resume, AI Fit Score and application history separate.
- [x] Record the limits of direct connectivity and the new review findings in the [development log](development-log.md#discovery-review-2026-12-27).
