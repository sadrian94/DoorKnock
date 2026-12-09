---
name: doorknock-flow
description: Master orchestrator for the DoorKnock job application and outreach lifecycle. Coordinates gatekeeper reconnaissance (辨門), Typst document tailoring (鑄磚), multi-touch cold outreach drafting (叩門), and follow-up cadence tracking (候應).
version: 1.0.0
author: DoorKnock Team
platforms: [windows, macos, linux]
metadata:
  tags: [doorknock, workflow, orchestrator, job-application, outreach, pipeline]
  related_skills: [doorknock-scout, doorknock-tailor, doorknock-knock, doorknock-cadence, doorknock-interview]
---

# DoorKnock Flow Skill (總生命週期調度)

Use Flow only for a requested end-to-end journey. For a focused request use the matching skill in `AGENTS.md` directly. The steps below are options, not a checklist. A URL, completed step, or missing artifact does not authorize the next step.

| Request | Action and stopping point |
| --- | --- |
| Assess a posting | Use the supplied URL or text, or read the identified existing job. Return the assessment in chat; do not import it. |
| Save a posting | Use the scope and provider checks in `doorknock-import` before choosing an import path. Do not add analysis or Company Recon to a save-only request. |
| Find a contact | Use `doorknock-scout` for the requested target. Report verified identity, source and uncertainty; save only when requested. |
| Review or prepare documents | Use `doorknock-tailor` for the requested type. Review returns findings, not a new version. For production, follow Tailor’s version, page and actual-PDF checks. |
| Draft outreach | Use `doorknock-knock` for the requested recipient and channel. Deliver a copyable draft in chat; persist only if requested. Never send as part of drafting. |
| Practice an interview | Use `doorknock-interview` in the current conversation. Practice does not schedule an interview or change the application stage. |
| Record progress | Use `doorknock-cadence` for the specific event the user confirmed and asked to record. Submission and outreach are separate events; neither proves the other. Follow Cadence for timing. |

For a multi-step request, carry the authorized scope into each skill and verify each requested output. Reuse the existing job ID and assets where relevant. Do not read unrelated private data, write candidate details into tracked files, submit an application, upload a document or contact anyone as a side effect.
