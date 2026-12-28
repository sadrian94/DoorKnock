# System and candidate data

[Handoff](../HANDOFF.md) · [Agent rules](../AGENTS.md) · [Evidence schema](evidence-schema.md)

## 1. What belongs in a development checkout

| Location | Purpose | Transfer rule |
| --- | --- | --- |
| `backend/`, `frontend/`, `tests/`, `docs/`, DoorKnock workflows | Reusable code, templates, synthetic tests and instructions | Transfer through Git. Review editor integrations before enabling them. |
| `workspace/profile.yaml` | Identity, links, preferences and confirmed reusable answers | Private. Resolve at runtime. |
| `workspace/master_evidence/master_evidence.yaml` | Verified experience, skills and sources | Private. Preserve independently of the jobs database. |
| `workspace/applications/`, `workspace/interviews/` | Versioned documents, interview materials and practice summaries | Private. Preserve versions, manifests and links to job IDs. |
| `workspace/time-settings.json`, other workspace directories | Timezone, general resumes and historical backups | Private. Preserve together with the workspace. |
| `data/` | SQLite records, contacts, drafts and local integration state | Private. Use a consistent database backup with writers stopped. Check for pending WAL data. |
| `.env`, credentials and browser sessions | Provider and account access | Keep local. Reconfigure only on a trusted machine. |
| `scratch/`, caches, build outputs and dependencies | Temporary material that may include private previews | Exclude from source handoffs. Rebuild dependencies from lockfiles. |

## 2. Before opening a different editor

1. Open a clean checkout first. Git ignore rules do not control indexing, model context or cloud sync. Verify those settings before opening a personal workspace. Browser-local appearance and ranking choices may need to be set again.
2. Confirm the project path and database selection. A fresh app can initialize a new database. Keep the existing installation intact and avoid editing the same SQLite file from multiple checkouts.
3. Use synthetic fixtures for development. For an explicitly authorized private migration, back up the workspace and a consistent copy of the database separately. Verify the destination offline. Compare record counts, a known document version, its checksum and the selected timezone. Preserve the original until the checks pass.
4. Review `git status --short`, staged changes and the file list. Run `uv run pytest tests`. The [privacy guard](../tests/test_pii_leak_guard.py) checks tracked paths and compares source files with selected private values when available. It suppresses those values in failure output and may skip content comparison without private inputs. A passing guard cannot guarantee that an archive or third-party indexing service excludes personal information.

## 3. How to Set Up a New Candidate Workspace

To use DoorKnock for a different candidate:

1. Clone or copy DoorKnock repository.
2. Initialize `workspace/profile.yaml`:
   ```yaml
   full_name: "Your Full Name"
   preferred_name: "Your Preferred Name"
   email: "your.email@example.com"
   phone: "(555) 123-4567"
   location: "City, State"
   work_authorization: "<candidate-confirmed work authorization details, if applicable>"
   linkedin_url: "https://linkedin.com/in/yourprofile"
   github_url: "https://github.com/yourprofile"
   projects:
     - name: "Your Primary Project"
       keywords: ["keyword1", "keyword2"]
       url: "https://github.com/yourprofile/project-repo"
   ```
3. Place structured, evidence-backed candidate history at `workspace/master_evidence/master_evidence.yaml`.
4. Run the automated check:
   ```powershell
   uv run pytest tests
   ```
5. For tailored documents, follow the [document workflow](../workflow.md#5-application-documents-agent-conversation-and-web-ui). Keep drafts in the permitted private staging locations and preserve published versions.
