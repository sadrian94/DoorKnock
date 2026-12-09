---
name: doorknock-scout
description: Research a requested employer, role or contact. Report sourced findings; save contacts only on request.
version: 1.0.0
author: DoorKnock Team
platforms: [windows, macos, linux]
metadata:
  tags: [doorknock, scout, reconnaissance, gatekeeper, linkedin, target-intelligence]
  related_skills: [doorknock-flow, doorknock-tailor, doorknock-knock]
---

# DoorKnock Scout Skill (辨門)

Use this skill to conduct reconnaissance on target companies, identify key decision-makers (Hiring Managers, Technical Recruiters, and Peers), and extract authentic hooks for high-conversion outreach.

## Core Philosophy

1. **Strategic Power Structure (辨明虛實與權力結構)**:
   - Resumes sent through public ATS portals enter an anonymous queue. Identifying and engaging the real person living with the business problem breaks informational asymmetry.
   - Choose the persona relevant to the request, not a quota:
     - **Hiring Manager / Tech Lead**: Owns the team, budget, and pain points.
     - **In-House Recruiter**: Screens candidates and controls interview scheduling.
     - **Direct Peer / Alumni**: Understands daily team rhythm, tech stack, and culture.
2. **Authentic Friction over Flattery (真痛點重於諂媚)**:
   - Ground outreach in real operational challenges (e.g. data latency, reporting bottlenecks, tech stack migrations, regulatory compliance) rather than generic praise.
3. **Hard Boundaries**:
   - **Zero Autonomous Send**: NEVER send messages, connection requests, or modify external profiles autonomously. DoorKnock scouts and drafts; the user executes.
   - **Zero PII Leaks**: Never hardcode candidate PII into skills or source code.
   - **Research is read-only**: Return findings in chat. Do not import a job, save a contact, write a file, or initiate outreach unless that separate action was requested.

---

## Prerequisites & Tools

- **`linkedin-mcp-server`**:
  - `search_people(keywords, location, current_company)`
  - `get_person_profile(profile_id)`
  - `get_company_profile(company_id)`
  - `get_company_employees(company_id)`
  - `get_company_posts(company_id)`
- **Reference**:
  - Detailed persona criteria in `.agents/skills/doorknock-scout/references/gatekeeper-personas.md`.

---

## Workflow Steps

### Step 1: Target Context & Role Intake
- Start with the supplied company, role or posting, or read the identified existing job. No stored job is required.

### Step 2: Company Reconnaissance
- Query `get_company_profile` to establish official company URN, size, headquarters, and tech leadership structure.
- Check `get_company_posts` to discover recent engineering announcements, product launches, or team expansion posts.

### Step 3: Gatekeeper Discovery
- Search only for the requested persona using `search_people`; possible searches include:
  1. **Hiring Manager**: `keywords="Engineering Manager [Domain]"`, `current_company="[Company]"`
  2. **Technical Recruiter**: `keywords="Technical Recruiter OR Talent Partner"`, `current_company="[Company]"`
  3. **Peer / Alumni**: `keywords="[Role Title]"`, `current_company="[Company]"`
- For top candidate profiles, inspect details with `get_person_profile`:
  - Verify current tenure and team scope.
  - Mention a shared affiliation only when verified and relevant.

### Step 4: Extract Authentic Hooks
- Identify 1-2 concrete, verifiable discussion hooks:
  - A recent post discussing architectural challenges or pipeline bottlenecks.
  - A specific repository, framework, or standard they advocate.
  - Shared professional or community context.

### Report first; retain only on request

Return the relevant name and current role, the source supporting that match, and any uncertainty about hiring responsibility. Distinguish a documented team issue from a possible conversation topic. Stop here for research-only requests.

If the user requests saving, verify the intended job and contact before writing. For a contact record, use `POST /api/jobs/{job_id}/contacts` and read back the saved contact on that job. For a requested file, use the resolved existing application directory. Do not duplicate findings across both destinations by default.
