# Application forms

**Current CLI controls.** Follow [answer memory and multi-page forms](#answer-memory-and-multi-page-forms) if an older agent prompt omits SESSION or US, or labels every radio group as manual. Preview supported labelled controls and leave navigation, consent and unsupported widgets to the applicant. A synthetic form check does not establish compatibility with a particular employer.

Identify employer, requisition, country and requested step. Inspect public forms read-only, including secondary requirements. Use synthetic data only on demo forms.

Read workspace/profile.yaml directly for identity, contact and links. Never use renderer defaults or split a display name into legal names. Use workspace/master_evidence/master_evidence.yaml for education, employment and skills. Follow doorknock-refine for evidence changes.

## Candidate profile interview

Start or resume from the current private profile and evidence bank. Audit missing, expired, contradictory and duplicate answers by meaning, date, scope and polarity. Avoid printing personal details. Skip reliable answers. Treat a skipped question as unresolved and defer it until needed. Ask one short group at a time in the user's preferred language.

1. Confirm legal name components, residence and any gaps in current or future work authorization for the target country. Never infer legal names from spacing or nationality from residence.
2. Collect start availability, contract types, work modes, commute limits, relocation and travel conditions.
3. Distinguish private compensation limits from approved outward ranges. Record currency, period, location and role. Keep private limits outside autofill answers and provider prompts.
4. Capture target roles, levels, locations, exclusions and priorities. Keep search preferences separate from commitments to employers.
5. Review overlapping employment periods, work arrangements and missing education dates. Route evidence changes through doorknock-refine. Derive supported skill durations independently.
6. Summarize confirmed changes, unresolved items and any limits on automatic reuse. No employer contact or application state changes.

For authorized saves follow Reuse and provenance below. Update existing stable keys in place. Keep jurisdiction-specific answers scoped even when the CLI cannot match them automatically. Verify parsed values, dates, unrelated fields and backup integrity. Resume at the next unresolved topic without restarting the interview.

## Decide independently for each field

Resolve public employer questions from current official sources. Check the exact wording, options, units, time window, jurisdiction and polarity. Split compound questions. A missing saved answer alone is never a reason to interrupt the applicant. Apply L4 safeguards first, then complete L1–L3 locally without waiting for approval.

| Level | Decision | Example |
| --- | --- | --- |
| L1 Direct | Use an explicit fact or applicable confirmed preference. Match application_answers by meaning and scope. Require confirmed status, source, confirmation date and unexpired validity for direct reuse. Null is unknown. False is meaningful. | A confirmed preference for remote work answers a preference question but does not establish willingness to relocate. |
| L2 Inferred | Derive a defensible answer from verified facts. Record the evidence and short calculation. Count only documented periods of relevant use, merge overlaps and never round up. Distinguish coursework, projects and professional work. | Two documented 12-month periods of professional SQL use overlapping by six months support 18 months, or one completed year. |
| L3 Generated | Draft a role-specific response from verified experience and employer information. Choose the strongest supported example. Follow the field length and format. Avoid invented motivations, outcomes or promises. | For “Why this role?” connect a stated responsibility to a documented project and explain the contribution the applicant could make. |
| L4 Confirmation | Reserve decisions for missing or conflicting required facts, unsupported qualifications, sensitive disclosures and commitments outside existing authorization. Keep consent and signatures with the applicant. | Current work eligibility alone cannot answer future sponsorship. A salary preference cannot authorize acceptance of an offer. |

Check each factual clause independently, including those inside free text. Rewrite around unsupported details where possible. Never treat missing evidence as a negative answer. If an option cannot represent the supported answer, flag it. Finish other fields, leave unresolved optional fields blank and ask once for remaining required decisions. Show the level, answer, brief basis and blockers in the local preview only.

## Reuse and provenance

Keep answer type separate from confirmation status. Use `confirmed` for verified facts, `preference` for scoped choices, `inferred` for derivations, `generated` for draft wording and `contextual` for employer-specific responses. For authorized private retention, record type, scope and source references. Keep inferred and generated material pending, recompute derivations from original evidence and adapt drafts to the current role. Restrict contextual answers to the matching employer and requisition. Prior use or submission never confirms a fact or updates master evidence. Treat legacy entries without a type as direct only when they meet L1 requirements.

When the user confirms a reusable answer for storage, back up the private profile under workspace/_archive/backups, update only the matching entry, verify YAML and preserve unrelated fields. Use a stable key with question, value, scope, source, confirmed_on, valid_until and status (pending or confirmed). Scope employer-specific responses accordingly. Never store credentials, government IDs, demographic disclosures or signatures. Leave attestations and consent to the applicant.

## Prepare application from the job details

Choose **Prepare application** in the job header. Local checks use the saved destination, available answers, published resumes and recorded submissions. No employer site is contacted. Verify the actual role and requirements yourself. The checks cannot establish that the vacancy is still open or that all required questions have been answered.

The profile check looks for the legal first and last names, email and phone. Confirming a US role adds checks for authorization to work for any employer and future sponsorship. Exact-site answers are excluded until the form URL is known. Missing items are reminders for manual review. **Reset & recheck** clears the current choices and reloads the checks.

Review recorded submissions in Timeline. **Review match** expands a related submission in place and preserves your choices. Matching compares saved HTTPS posting and application links, ignoring common UTM parameters while preserving requisition parameters and fragments. A common link can point to several roles. Check the requisition before deciding to proceed.

Pick Chrome or Edge and optionally select specific verified versions. Both attachments start empty. The selections are temporary and independent of the documents recorded in Update progress.

On the local Windows dashboard, **Start assistant** requests an interactive terminal on the server's desktop. Check that window before retrying. The assistant checks the selected versions again. Each backend process tracks the assistant it launched. Exit that assistant before starting another one. If the button is unavailable or the terminal does not appear, use the command below.

Use **Copy command** and run it in an interactive terminal from the DoorKnock project root. The command contains the local job ID and, for each selected PDF, a version and SHA-256 digest in `--resume-ref` or `--cover-letter-ref`. Keep these identifiers local. The command does not contain the URL or a file path. The assistant checks the index and file content before opening the browser. Reopen Prepare application if a version has changed.

Check the employer, role and saved destination before typing OPEN. You can paste a verified HTTPS link at the prompt instead, or press Enter to cancel. On the correct page, press Enter to scan. Check required fields without proposals and any manual fields. If the upload field is missing or ambiguous, check the form manually or scan again on the next page. Only FILL enters reviewed values and selected files. Check the site's upload status separately. No submission or timeline event follows automatically.

## Answer memory and multi-page forms

Run `uv run python -m backend.app.apply --memory-report` from the project root for counts by scope, review status and conflicts. It reads the local profile without showing questions, values or URLs. Counts describe stored records, not eligibility for a particular form.

For a verified US job, check **This job is in the United States** in Prepare application or pass `--country US`. The default leaves US-scoped answers out. Never choose a jurisdiction from the applicant's residence or a site's language. A future sponsorship answer does not resolve a question about now **or** the future.

The assistant matches normalized whole questions and a short list of equivalent wordings. It checks confirmation, source, scope and dates before reuse. Conflicts, expired answers, blank values and unavailable choices stay unresolved. Boolean values map to Yes and No. Verify the local preview, including the basis of every answer, before entering FILL.

When entering a confirmed answer by field number, choose the narrowest applicable scope.

| Choice | Reuse |
| --- | --- |
| Enter | This field only |
| SESSION | In memory on this HTTPS host and port during this run. Use one application per run and exit before changing employer or requisition. |
| SITE | Saved locally for the exact form URL. Avoid URLs with session tokens. |
| US | Saved locally for confirmed US job sessions only. Available with the US setting enabled. |
| GLOBAL | Saved locally for equivalent questions across employers. Avoid for role-specific commitments. |

Check every page manually before proceeding. Named native radio groups need a legend or a labelled radio group, distinct visible options and no previous selection. Single-choice ARIA menus require a labelled non-submit trigger, a linked listbox and unambiguous option text. For menus mounted on demand, open the menu yourself and rescan with the options visible. Unsupported or ambiguous controls, consent, identity verification and signatures remain manual. Do not assume the required-field summary covers skipped controls.

Review who each field belongs to. The scanner skips recognized reference and emergency contact sections and ambiguous repeated identity fields. Labels and markup can be incomplete. Check ownership even on a page with just one email or phone field.

Each scan is read-only on the site. FILL verifies the selected fields and their section context before entering values and reads back the results. If the form changes, check for partial changes and rescan. A successfully filled PDF is removed from later proposals for this run. Verify server acceptance separately. Navigate to the next step yourself and press Enter in the terminal for a fresh preview. The assistant never clicks Next or Submit.

## Attachment preflight

When either PDF flag is present, add `--job-id <job-id>` to the application assistant command. Use the DoorKnock job ID with the exact selected PDF path or verified version reference. Both the job index and version manifest must identify the job, document type and published version. Legacy or external documents require manual verification. The assistant rechecks the PDF before filling and sends only the verified bytes to the file field. If the form URL differs from the stored destination, independently confirm the employer and requisition before entering the job ID. A mismatch or a changed document requires a new review.

The browser assistant never records a submission. After confirmation of a real submission, use Update progress to choose the submitted versions. Unknown, external or unlisted, and not submitted are distinct choices. Never default to the latest version.

## External actions

Require explicit authorization for sharing data with TinyFish and the target site, including possible autosaves. Send only approved values, never the whole profile or evidence bank. Stop for verification challenges. For uploads require explicit permission, exact published version and supported transfer. Verify selected filename and rendered values.

Stop before submission unless explicitly authorized for this application. Verify receipt and secondary forms. On ambiguous results do not retry. Report outstanding steps. Use doorknock-cadence only for separately requested, user-confirmed timeline changes.
