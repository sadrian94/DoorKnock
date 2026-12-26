---
name: doorknock-import
description: Import jobs from the HiringCafe Tracker Saved stage into DoorKnock, avoid duplicates, and run DoorKnock Analyze and Company Recon when requested. Use for a batch import or for finishing analysis and recon on a previously imported batch.
---

# Import HiringCafe Saved jobs into DoorKnock

Read `AGENTS.md` and the job intake section of `workflow.md`. Checking access is read-only. An import request authorizes saving selected jobs locally, not Analyze or Company Recon. Include only explicitly requested enrichment; do not apply, draft outreach or research individual contacts.

## Collect the listings

1. Use the HiringCafe plugin's saved-jobs tool when it returns the connected account's Saved stage. If it cannot retrieve the list, use the signed-in Chrome session and open HiringCafe Tracker → **Saved**. A website login and plugin account authorization are separate. If the tool asks you to retry after authorization, retry once and use the tracker if it still returns no data. If the tracker also requires sign-in, ask the user to sign in or supply the selected listings. Reconcile the Saved count or the requested subset, including any pagination or connector truncation.
2. For each job, capture its public HiringCafe job link, title, company, location, workplace type, and any published pay and pay interval. In the browser, the job details' **Share this role** control exposes the public listing URL.
3. Retrieve the **full job description** for the matching requisition from the employer or its ATS, or from the full HiringCafe listing. Use DoorKnock's `POST /api/jobs/fetch-url` or open the hiring page or HiringCafe's expanded **Job Description** panel. Check that the extract includes each section the source actually publishes, including responsibilities, qualifications, and application instructions where present. Preserve the source wording and section order. Remove page navigation, forms, and referral tracking parameters, and exclude private tracker notes and account identifiers. If neither source provides the full description, skip that job and report what is missing. Continue with the jobs that have complete descriptions.
4. Preserve the HiringCafe URL as the source. Record an employer application URL separately only when it identifies the same opening. Label unverified availability or closure as appropriate. A Saved card establishes what the user saved and can persist after a posting expires.

## Import and enrich
Before any import or enrichment call, identify which operations were requested. For enrichment, check the configured provider and payload: Analyze sends candidate evidence context and the JD; Recon sends employer, role, public URL and posting description. Obtain any required transmission approval first. Do not send private tracker notes or work around a denial. Import-only requires neither provider call.


1. Inspect existing DoorKnock records across stages before writing. Compare canonical listing URLs or requisition IDs first, then use normalized company and title with location or requisition details to resolve differences in wording. Keep existing job IDs, application stages, and timelines. Report ambiguous matches instead of merging them. Resume work on the same job IDs after a partial failure. When a matching record contains only a summary or excerpt, fill in `job_description` on that record before running any requested enrichment.
2. Use the import UI or `POST /api/jobs/import` with `source: hiringcafe`. For import-only or Analyze-only, omit `run_recon` or set it to `false`. Only enable the research checkbox or set `run_recon: true` when Company Recon is authorized for the provider and payload. New jobs create Saved applications. Duplicate URLs reuse the record without queuing Recon. Never clear pending status manually. Preserve the distinct verified employer URL in posting notes when it cannot be set separately.
3. Include the full text in `job_description` in the import request itself, so the queued recon and the frontend's **Full Job Description** both read it from the saved record. Put any short summary in `job_brief`. Use the full stored description as the source for Analyze and Company Recon. DoorKnock applies its own prompt limits after retrieval.

4. For fit analysis on a saved job, call `POST /api/jobs/{job_id}/rematch`. For Company Recon on a saved job, first check whether recon completed or is already queued or running. Use `POST /api/jobs/{job_id}/recon` when a run is needed and no live task owns it. These handlers are in `backend/app/api/jobs.py` and can also be called via the local Python environment. Retry only failed or missing operations after addressing the failure. Do not rerun completed work unless asked to refresh it.

## Verify and report

Read the affected records back through DoorKnock's job detail and recon handlers or the equivalent UI. Compare each stored `job_description` against the cleaned source text, including the final section. Check source links, one record per listing, and the expected application stage for each record. For completed analysis, confirm stored `analysis_json` and `suitability_score`. For completed Company Recon, confirm both persisted research and `company_recon_status = completed`. Report created and reused counts, skipped jobs, any failed or pending operations, and fit scores if generated. If a description was filled in after analysis or recon, report that the existing results are based on the previous text. Describe the provider's team and manager assessments as inference where unverified.
