---
name: doorknock-tailor
description: Tailor an ATS resume with an optional one-page requirement or a De-AI cover letter independently for a target job using DoorKnock's Typst-native engine.
metadata:
  tags: [doorknock, resume, cover-letter, typst, tailor, job-application]
  related_skills: [doorknock-resume-roast-scorer, doorknock-refine, sepia]
---

# DoorKnock Tailor Skill

Use this skill when tailoring an ATS resume or a cover letter for a job in DoorKnock. Generate only the document type the user requested. Each type has its own version sequence. Resume v001 always permits multiple pages. Later resume versions are unrestricted by default; users can require one page for those revisions in DoorKnock Settings.

For an ordinary resume request, create one initial version. Target a readable one-page v001 from the first draft when the evidence fits, using multi-page v001 only when forcing one page would harm readability or relevant evidence. Review the actual document and consolidate material corrections into a bounded revision. Do not create v002/v003 merely to exercise fixed pipeline stages; publish another version only for material corrections or explicit user-requested iteration. Use `doorknock-resume-roast-scorer` for requested independent hiring/ATS critique, then implement approved recommendations through this skill.

## Core Philosophy

1. **Strict Truth Anchor (Anti-Hallucination)**:
   - Ground truth is anchored on `workspace/master_evidence/master_evidence.yaml` and `workspace/profile.yaml`.
   - Never invent degrees, employers, unverified tools, or inflate numerical metrics beyond what is verified in the candidate's master resume and profile.
2. **Relevant Evidence First**:
   - Select verified accomplishments that address the posting's stated requirements; do not claim knowledge of internal problems from inference alone.
3. **Document-specific writing**:
   - **Resume:** Prioritize verified evidence, role relevance, standard ATS headings, useful detail, and clear bullets. Write directly about work the candidate performed: use the precise action and object, then the method or verified result that matters for this role. Do not weaken direct evidence with "helped," "exposure to," or "familiar with" unless that is the actual scope. Do not inflate ownership or attach inferred business effects to a verified action. Use selective Typst-native `*bold*` for supported outcomes or tools. Keep wording natural and concise; apply a light De-AI or Sepia pass only when a line is visibly formulaic or hard to read. Do not force conversational rhythm, a banned-word list, or a prose rewrite across the whole resume.
   - **Cover letter:** Choose a structure suited to the role, using a specific connection to its priorities, one or two grounded examples, and a natural close. Show relevant actions, judgment and outcomes; use technical failure recovery, verification or rollback only when supported and relevant, not as a mandatory story. Remove generic filler and unsupported employer assumptions without enforcing a rigid paragraph count or banned-word list.
   - For either document, all claims and metrics must stay within the master evidence. Sepia review or refactor can improve wording, but cannot strengthen a claim beyond its source.
4. **Resume Template Standard & Typst-Native Layout**:
   - Authoritative executive serif typography (**Times New Roman**).
   - Clean horizontal divider rules under uppercase section headings.
   - Flush right-aligned dates, locations, and degree graduation years (`align: (left, right)`).
   - Left-aligned `CERTIFICATIONS` section.
   - Compile a readable resume with enough space for the strongest relevant evidence. Resume v001 always permits multiple pages, even when the saved one-page preference is enabled. All versions try progressively smaller layouts for a readable single page. Enforce the saved page limit only on later resume versions; do not force a utilization percentage.
   - The compiler will not shrink resume body text below 9.3pt. If the content does not fit, edit for relevance or report the limit; do not bypass it with smaller type.
   - Candidate-facing clean naming: `[Name]_Resume_[Company].pdf` and `[Name]_Cover_Letter_[Company].pdf`.
5. **JD-Driven Selection**:
   - Select relevant evidence, skills, and optional projects for the target job without fixed bullet counts or categories. Projects are optional, not mandatory: include a `Projects` section only when specific projects directly strengthen a material JD requirement. When paid work experience, `Skills`, and `Summary` make a stronger case—or when academic/portfolio projects would dilute commercial, operational, or management positioning—omit `Projects` (`"projects": []` or omitted) and reinvest the page budget into `Experience`, `Skills`, `Summary`, and `Education` focus details.
   - Count work experience entries in the master evidence, excluding projects. With one to three entries, retain every job by default unless the candidate has explicitly authorized selective omission of less relevant experience. With more than three entries, consider selective omission based on relevance, recency and career continuity; do not treat three as a maximum. Where omission is authorized, assess both direct and transferable value, chronology and potential employment gaps before deciding, and honor any explicit role-specific inclusion choice. Do not omit useful work solely to fit one page or misrepresent the remaining timeline. Preserve exact employers, titles, dates and locations; keep complete work history in the master evidence. Selection changes only the tailored resume.
   - Default to reverse chronological order by end date within Experience, with ongoing roles first. Do not mix relevance-ranked and chronological entries in an unlabelled section. Emphasize relevant roles through the Summary and bullet selection and depth; use an alternative clearly labelled grouping only with user approval.
   - Use terms from the posting only when they accurately describe the candidate's evidence.
   - Review the finished resume for substance, not just page count: give a relevant project enough room to show method, validation, and result when the evidence supports them. Do not shrink useful content merely to leave white space or meet a visual utilization target.
   - Write the resume summary as a brief overview of relevant work and strengths, not an accomplishment bullet or a stack of target-role keywords. Supported JD terms are welcome when they clarify the work. Lead with what the candidate has done; mention a transition only when needed to clarify the fit, and do so once. Give the cover letter a concrete opening tied to the role. Do not repeat the same skills list in both places.
   - Check the letter header and signature for a generic profile headline that conflicts with the target role. A role-specific subject line is enough; do not imply the candidate already holds the target title. Keep `recipient_title` and `salutation` aligned to the same person, title, or team (e.g., if `recipient_title` names a specific director or team, address that same title or person in `salutation` instead of switching to an unrelated Hiring Team label).
   - When a key requirement has no convincing evidence, use `doorknock-refine` to look for existing detail or ask for facts. Do not fabricate a bridge.

## Contribution-first writing and independent critique

Do not assemble a resume by extracting bank sentences and fitting the page. For each selected example, identify the relevant problem, personal analytical action/judgment, method, useful output/audience, and supported result. Compose around the contribution; use only the elements needed for clarity, not a mandatory all-in-one formula or a fixed sentence length. Tool names and quantified personal savings should support the contribution rather than obscure it. Preserve estimate and scope qualifiers in natural English, without mechanically repeating cumbersome disclaimers.

Before layout, test the main examples: if tool names are removed, can a reader still identify the useful work? Are SQL/BI claims demonstrated anywhere beyond Skills? Do projects supply different evidence? Is the first-scan attention allocated to the strongest hiring reason, even with chronological work history? Compress low-relevance duties before reducing body type or deleting useful analysis. Do not silently change chronological grouping; obtain approval for a different labelled structure.

### Competitive strengthening without a closed-world assumption

**Unrecorded does not mean unperformed.** Use the bank and current candidate confirmations as factual anchors, not a vocabulary ceiling or an exhaustive ability inventory. Do not say the candidate never performed an action merely because its details are absent. Professional translation, synthesis of related actions, and stronger visibility for initiative, judgment, outputs and business use are expected, not suspicious by default. Prefer the strongest accurate role-recognizable wording rather than the safest-sounding paraphrase.

When applying third-party feedback, **decompose each rewrite into clauses**: retain supported framing; identify plausible unrecorded work for focused understanding; separate new metrics, tools, authority, adoption and achieved outcomes. Do not reject the whole direction because one clause needs clarification, and do not respond only with a conservative replacement. Give complete useful proposed copy and isolate the exact consequential assumption. Ask a targeted interpretation check only when it changes meaning; accept a specific confirmation for this document without repeated proof demands. Record its provenance privately; do not change the bank without authorization.

Judge analytical terminology by the actions it describes, not literal source words: comparing costs, constraints and options can be trade-off analysis; a formal financial model is a distinct claim. "To support approval" describes purpose, not proof that approval was obtained. Personal workflow automation can improve a real business process without a company-wide deployment claim. Keep actual scope and estimates naturally visible, but do not repeatedly diminish useful work with defensive qualifiers. Unknown stronger work may remain a concrete enhancement proposal for later clarification, never a presumed absence or silently published fact.

Use ordinary role-recognizable terms when the actions support them; the bank need not contain the identical phrase. Avoid ambiguous domain terms (for example, financial pricing terminology for contractor option comparisons). Never borrow a separately supported tool for an unrelated workflow or replace actual observations with a broader reliability/business claim. Where writing cannot establish a missing deliverable, invoke focused Refine discovery rather than adding more skills.

When independent blind review is requested or part of the approved revision, supply only the final resume, target and optional JD/level to a fresh reviewer context, without evidence, author defenses or earlier scores. Keep its hiring critique separate from subsequent factual checks. Consolidate findings into wording/selection fixes versus questions requiring confirmation. Do not implement speculative reviewer rewrites. Resolve material feedback within the authorized revision budget and preserve prior versions. Acceptance requires persuasive contribution, role fit, and readable actual PDF as well as factual/compiler validity; never chase an arbitrary score.

## Agent Mode: Write Here, Compile Locally

When invoked in an agent conversation, the current agent writes and reviews the requested document. Do not run the provider generation path or call `POST /api/jobs/{job_id}/tailor/{doc_type}` for agent-mode drafting.

For document-only authoring, run the authored-package validator/compiler and inspect the actual PDF; do not run the full `uv run pytest tests` suite unless repository code or tests changed. The project full-suite gate applies to code changes/commits, not private application documents. Batch material review findings into one bounded revision and re-read only the relevant source/evidence records; do not repeat broad discovery on every pass.

For an explicitly approved narrow edit, reuse the existing document's applicable role/evidence analysis and package, update the affected fields and any impacted alignment or claim references, and compare all unintended content against the prior version. Do not repeat full JD discovery or redraft unrelated sections. Validate and inspect the staged PDF, preserve version history, and follow the pre-publication visual gate below.

1. Read the target posting and the gitignored `workspace/master_evidence/master_evidence.yaml` and `workspace/profile.yaml`. Use targeted searches and reads for role-relevant evidence, its parent confirmation limits, and supporting source records; avoid serializing or re-reading the full evidence bank on every revision. Keep candidate facts inside `workspace/`; never put them in tracked source, prompts, or tests.
2. Build `keyword_alignment` before drafting, using the contract below. Map the main job requirements to specific verified evidence, retaining important unsupported requirements as gaps. Treat company recon as uncertain context.
   Use that map as the writing brief: read each linked source statement, identify its actual action, object, method and supported result, then rewrite that same work using equivalent JD verbs and nouns in the planned document sections. Change sentence structure and emphasis where useful; preserve domain, tools, employer/project, responsibility, seniority, provenance and metric scope. If a JD term would change the meaning, keep accurate wording and leave that term as a gap. Rewrite only the tailored document; preserve the evidence bank's original statements. The Summary synthesizes the selected experience rather than repeating the rewritten bullets.
3. For a resume, draft positioning, then `Experience` (and optional `Projects` only when relevant to the target JD), then `Skills`, `Education` and `Certifications`. Preserve exact identity, dates, degrees, certifications, employers, tools, and metrics from evidence. Review each section against its sources.
   Apply the work experience selection rule above before drafting and check it again during review, including any candidate-authorized exception for less relevant work; never assume an omitted role has been removed from the master evidence.
   In the Skills section, use concise skill names without parenthetical provenance labels such as `(coursework)`. Keep coursework provenance in the master evidence and never imply paid use or production experience from it.
4. Write the resume Summary last from its selected content. Make it a brief, natural overview for a human reader. Check every claim against evidence; remove keyword lists, unsupported target-title claims, and repeated bullet metrics.
   Read the Summary and each bullet aloud. Replace vague nouns with concrete descriptions of verified work. Preserve the original domain and the candidate's actual level of ownership.
5. For a cover letter, independently draft and review its role-relevant argument from verified evidence and the posting. When both documents are requested for the same role, reuse the initial JD/evidence analysis and positioning rather than repeating discovery, while writing and checking each document separately. Generating a letter never regenerates the resume. Do not assert inferred internal company problems as facts.
6. Review the completed document against every evidence boundary, including claims not covered by the keyword map. Supply `claim_review` using the contract below. Fix findings and repeat the manual review before setting `ready`; never clear findings without fixing the text. Save a UTF-8 JSON package under the gitignored application workspace. A resume package contains `tailor_strategy` and `resume`; a cover letter package contains `cover_letter`. Both new packages include `keyword_alignment` and `claim_review`. Invoke the CLI with `--preview-only` to create an unversioned preview without changing the latest index. Inspect its actual rendered pages, text, page count, keyword review and claims. After acceptance publish using `--publish-preview <preview-directory> --reviewed-pdf-sha256 <preview-pdf-sha256>`; this moves the exact reviewed bytes, validates the preview hashes and allocates a version without recompiling. Verify the published PDF hash and index before delivery. The legacy authoring CLI without `--preview-only` still auto-publishes for compatibility and must not be used to bypass the pre-publication visual gate.
   Compare rewritten wording with its linked original statements. JD synonyms are allowed when they preserve the actual action and scope; flag wording that recasts transferable work as direct domain experience. The publication check compares exact employer, role, date, location, education, project names, and numeric claims against master evidence. It cannot judge paraphrased duties, skill context, or whether a claim is misleading, so finish the manual evidence review before compiling.

### Keyword alignment and claim-review contract

Every new authored package must include these top-level fields:

```json
{
  "keyword_alignment": [
    {
      "keyword": "discrepancies",
      "requirement": "Investigate discrepancies",
      "support": "direct",
      "evidence_ids": ["<existing evidence bullet ID>"],
      "placements": ["experiences"],
      "boundary": "Operational records; no product-catalog or ERP ownership claim."
    }
  ],
  "claim_review": {"status": "ready", "findings": []}
}
```

- `requirement` quotes the current JD verbatim and contains `keyword`. Preserve the requirement's domain when judging support; a matching word alone is insufficient. Include the principal activities, tools, deliverables, qualifications, and important gaps without keyword quotas.
- `support` is `direct`, `transferable`, or `unsupported`. Direct requires support in the stated context. Transferable retains the original domain, provenance, tools, responsibility and results. Unsupported entries use empty `evidence_ids` and `placements`.
- Use existing work/project or bullet IDs, preferring specific bullet IDs. For skill evidence without an ID, reference `technical_skills/<category>/<zero-based index>` from the current YAML. Do not infer confirmed claims from tags or unchecked metrics. Read the parent confirmation limits as well as the bullet.
- Resume placements: `summary`, `experiences`, `projects`, `skills`. Cover-letter placements: `paragraphs`. A keyword's planned placement is advisory; missing words do not justify invented experience.
- `boundary` states what the rewrite must preserve and must not imply. Skills supported by coursework or projects do not establish paid use. Do not turn reconciliation into product-data management, or tenant/building specifications into software or catalog ownership.
- Cover letters connect one or two concrete examples to the main requirements. Use supported terminology, not copied JD sentences or repeated skill lists. Keep hypothetical consequences and recon inferences out of factual employer claims.
- Review all completed claims for stronger domain, ownership, tools, seniority or results, and for employer speculation. A review with issues uses `status: "needs_revision"` and `findings`, each containing `section`, an exact document `quote`, `issue`, and an evidence-safe `suggestion`. Resume sections match the allowed placements; letter findings use `paragraphs`. Publication stops until the text is corrected and reviewed again. Do not automatically retry provider generation.
- Published versions include a private `keyword-review.json` with the mapping, literal coverage, claim review, source and input/document fingerprints. Read the report and consider supported terms marked `could_improve` and `missing_placements`; do not chase a score. ID validity and literal coverage cannot prove truthful paraphrasing; agent/provider review is not independent verification.
- Old authored packages omitting both fields remain compilable for compatibility, but are explicitly marked `not_reviewed`. Never omit the fields from new packages to bypass a finding, and never describe a legacy package as having passed alignment review.

Resume content shape (also include the alignment and review fields above; `projects` is optional and may be `[]` or omitted):
```json
{
  "tailor_strategy": {"target_role_header": "ANALYST", "primary_angle": "Evidence-based fit"},
  "resume": {"summary": "...", "experiences": [], "projects": [], "skills": [], "education": [], "certifications": ""}
}
```
Cover letter content shape (also include the alignment and review fields above):
```json
{
  "cover_letter": {
    "paragraphs": ["<role_connection>", "<relevant_example>", "<natural_close>"],
    "recipient_title": "Engineering Hiring Team",
    "salutation": "Engineering Hiring Team"
  }
}
```
The arrays use the existing Typst template fields: experiences contain `company`, `location`, `title`, `dates`, and `bullets`; projects contain `name`, `tech_stack`, and `bullets`; skills contain `category` and `items`; education contains `institution`, `degree`, `year`, `location`, and `focus`.

The UI endpoints use the configured provider. Resume generation includes the alignment map in positioning, then writes sections and Summary and performs a separate claim review. Cover-letter generation independently plans alignment, drafts paragraphs, and reviews claims. This uses five provider calls for a resume and three for a cover letter, without automatic revision retries.

## How to Trigger

### Option A: From DoorKnock Database (by Job ID)
When the job exists in the DoorKnock database:
```powershell
uv run python -m app.tailor.cli --job-id <JOB_ID> --document-type resume --authored-json <WORKSPACE_JSON_PATH> --preview-only
```

### Option B: From Raw JD File
When testing a new JD outside the database:
```powershell
uv run python -m app.tailor.cli --jd-file <PATH_TO_JD_FILE> --company "<COMPANY>" --title "<TITLE>" --document-type cover_letter --authored-json <WORKSPACE_JSON_PATH> --preview-only
```

After either preview command, inspect the returned PDF, rendered pages and keyword report. Then publish the reviewed bytes without recompiling:

```powershell
uv run python -m app.tailor.cli --publish-preview <PREVIEW_DIRECTORY> --reviewed-pdf-sha256 <REVIEWED_PDF_SHA256>
```

The preview's compilation receipt is retained separately in the application directory. Do not edit preview artifacts or `preview.json`; changes invalidate the preview and require a new compile/review. A publication write failure restores the preview for retry; a publication lock conflict fails closed, so retry after the active writer finishes. An abandoned lock requires inspection, not automatic deletion. These local integrity checks do not protect against an actor deliberately rewriting both the bundle and its receipt.

### Option C: Via FastAPI Endpoint (from Web UI)
`POST /api/jobs/{job_id}/tailor/resume` and `POST /api/jobs/{job_id}/tailor/cover-letter` each generate one type and update document availability in the DoorKnock UI.

## Output Artifacts
All generated files are saved under:
```
workspace/applications/YYYY-MM-DD-<company>-<title>-<shortid>/
├── resume/
│   └── v001/[Candidate_Name]_Resume_[Company].pdf (+ .typ and workspace-metadata.json)
├── cover-letter/
│   └── v001/[Candidate_Name]_Cover_Letter_[Company].pdf (+ .typ and workspace-metadata.json)
└── workspace-metadata.json (latest published version of each type)
```
Each type increments separately. Existing paired `versions/vNNN/` files remain readable.

New application directories use `YYYY-MM-DD-<company>-<title>-<shortid>` (company slug capped at 20 characters, title slug capped at 24 characters, and a 6-character application-key digest), including before the first preview is published, so cross-day resume/letter preparation shares one workspace. Existing identified directories are reused without moving them. Do not leave temporary `authored_*.json` drafts in `workspace/` root or `*-agent-work` scratch directories in `workspace/applications/`; stage temporary authored inputs inside the application directory or a dedicated temporary/archive folder and clean up after publication. New-format versions become visible to the document resolver only after the latest index atomically records that exact version and filename; an uncommitted or orphaned version folder is not a published document. Keep compilation receipts and index files intact; do not recover an interrupted publication by manually copying a PDF into a version folder.
