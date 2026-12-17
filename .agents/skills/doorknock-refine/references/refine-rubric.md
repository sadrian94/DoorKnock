# DoorKnock Master Evidence Refinement Rubric (淬金準則)

Use this rubric to find meaningful evidence gaps in `workspace/master_evidence/master_evidence.yaml`. For a target role, prioritize relevant dimensions; for a comprehensive pass, apply the dimensions across the full evidence bank.

---

## 1. Common evidence gaps

| Flaw | Definition | Bad Example | Refinement Remedy |
|---|---|---|---|
| **Unclear contribution** | A duty is listed without the candidate's own action. | *"Responsible for cleaning customer billing records in Excel."* | Reconstruct actions, checks and outputs from existing sources and propose complete wording first; isolate any remaining assumption for correction. |
| **Unclear result** | Claiming improvement without a basis or observable change. | *"Optimized the process."* | Propose a concrete supported change or useful output; qualitative results count. Do not invent an outcome or require a metric before writing. |
| **Unclear evidence class** | Blurring project, personal, and paid work. | *"Deployed a production model"* for a classroom exercise. | Name the setting and preserve its actual scope. |

---

## 2. Evidence dimensions

Look for context, personal contribution, method, validation, result, and limitations. These are prompts for gathering facts, not a sentence template. A project may need more than one line to show both method and result.

Do not convert modeled impact into deployed business impact. Preserve estimates and uncertainty explicitly.

---

## 3. Categories

Existing category tags can help locate evidence. They are not an exhaustive taxonomy. Preserve a relevant fact even if it does not fit one of these labels:

1. **`data_bi`**: SQL pipelines, ETL, Power BI/Tableau, data validation, variance reporting, financial reconciliations.
2. **`systems_brd`**: Business Requirements Documents, functional specifications, As-Is/To-Be process mapping, stakeholder alignment.
3. **`contract_governance`**: Vendor SLAs, tender evaluations, quotation audits, budget compliance, capital project variance.
4. **`systems_automation`**: Python scripting, REST API integrations, database schema design, workflow automation.
5. **`operations_automation`**: Preventive maintenance schedules, asset lifecycle workflows, dispatch/logistics reprioritization.

---

## 4. Proposal-first correction, not a questionnaire

1. Identify what the current entry hides: analytical choice, problem, output, audience/use, validation or result. Search already-authorized material before requesting more history.
2. Deliver an original-to-proposed reconstruction, with source basis and a concise explanation of its value. Make the proposal usable without asking the candidate to compose the answer.
3. If helpful, provide a separately labelled complete enhancement option with its assumptions. The candidate may reject or correct it; it is not evidence until specifically confirmed. Do not add arbitrary numbers, tools or business outcomes.
4. Ask at most one consequential clarification after the proposal by default. Prefer, for example, "The proposed version describes this as a management comparison report; is that output description accurate?" to asking the candidate to narrate their role, data, tools, checks and results in sequence. Never serialise a questionnaire across many turns.
5. Continue supported improvements without blocking on optional unknowns. Record only established facts or specific user confirmations after authorized backup/write; keep reviewer suggestions and unresolved assumptions out of verified accomplishments.

## 5. Contribution quality test

- Treat absent bank detail as unrecorded, not a negative finding about the candidate. Do not use a source's weak vocabulary as a writing ceiling.
- Decompose each rewrite into clauses: retain useful professional framing; identify only the exact unrecorded method/scope or new factual claim for a precise correction. Do not reject a whole recommendation because one clause is unestablished.
- Test whether actions already support terms such as trade-off analysis, quality assurance or process improvement; do not demand that source notes use the same terms. Keep purpose distinct from achieved outcome and individual scope distinct from organizational adoption.
- Provide a strong full proposal before a focused interpretation check. A specific candidate confirmation resolves that item for the authorized document; do not ask again or silently write the bank.

- Does the proposed record explain useful work after removing tool names?
- Are the problem, personal judgment and deliverable visible where supported?
- Does it enable more than one relevant role-specific expression without changing history?
- Is the improvement substantive, not just a stronger verb or a shorter sentence?
- Can the candidate correct the concrete draft rather than build a story from scratch?
