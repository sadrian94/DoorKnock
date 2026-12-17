"""Organize DoorKnock private workspace directories safely (dry-run by default)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
from typing import Any, Optional

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import WORKSPACE_DIR, get_db_path
from app.tailor.naming import generate_application_workspace_dirname

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INTERVIEW_STAGES = {
    "recruiter_screen",
    "assessment",
    "team_match",
    "technical_interview",
    "final_round",
    "offer",
}
INTERVIEW_EVENT_TYPES = {
    "interview_scheduled",
    "interview_completed",
    "assessment_assigned",
    "assessment_submitted",
}
TEST_CACHE_ROOT_DIRS = {
    ".test-stage",
    ".test_compile",
    ".test_letter",
    ".uv-cache",
    ".uv-cache-readme",
    "uv-cache",
    "test-temp",
    "test_v002",
    "tmp",
    "__pycache__",
}
CORE_ROOT_ITEMS = {
    "profile.yaml",
    "time-settings.json",
    "master_evidence",
    "master_resume",
    "applications",
    "general_resumes",
    "interviews",
    "_archive",
}
IGNORED_APP_SYSTEM_NAMES = {
    "workspace-metadata.json",
    "job-snapshot.json",
    "keyword-review.json",
    "resume",
    "cover-letter",
    "versions",
}


@dataclass
class WorkspacePlan:
    rename_master_dir: Optional[tuple[Path, Path]] = None
    app_renames: list[tuple[Path, Path]] = field(default_factory=list)
    app_agent_work_archives: list[tuple[Path, Path]] = field(default_factory=list)
    app_deletes: list[Path] = field(default_factory=list)
    unmapped_app_dirs: list[Path] = field(default_factory=list)
    app_collisions: list[tuple[Path, Path, str]] = field(default_factory=list)
    root_deletes: list[Path] = field(default_factory=list)
    root_draft_archives: list[tuple[Path, Path]] = field(default_factory=list)
    root_legacy_archives: list[tuple[Path, Path]] = field(default_factory=list)
    interview_dirs: list[Path] = field(default_factory=list)
    interview_notes: list[tuple[Path, str]] = field(default_factory=list)
    interview_copies: list[tuple[Path, Path]] = field(default_factory=list)
    interview_legacy_moves: list[tuple[Path, Path]] = field(default_factory=list)
    interview_summaries: list[dict[str, str]] = field(default_factory=list)
    archive_conflicts: list[tuple[Path, Path]] = field(default_factory=list)
    locked_renames: list[tuple[Path, Path, str]] = field(default_factory=list)


def _valid_date(raw: Any) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    candidate = raw.strip()[:10]
    return candidate if DATE_RE.fullmatch(candidate) else None


def _short_id_for_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:6]


def _read_json_dict(path: Path) -> Optional[dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _load_db_records(db_path: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    if not db_path.is_file():
        return {}, []
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "jobs" not in tables:
            return {}, []

        has_apps = "applications" in tables
        has_events = "timeline_events" in tables

        if has_apps:
            rows = conn.execute(
                """
                SELECT j.id, j.source_job_id, j.company, j.title, j.created_at AS job_created_at,
                       a.id AS application_id, a.current_stage, a.outcome, a.applied_date,
                       a.created_at AS app_created_at
                FROM jobs j
                LEFT JOIN applications a ON a.job_id = j.id
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, source_job_id, company, title, created_at AS job_created_at,
                       NULL AS application_id, NULL AS current_stage, NULL AS outcome,
                       NULL AS applied_date, NULL AS app_created_at
                FROM jobs
                """
            ).fetchall()

        events_by_app: dict[str, list[dict[str, Any]]] = {}
        if has_events:
            for ev in conn.execute(
                "SELECT application_id, event_type, to_stage, title, occurred_at FROM timeline_events ORDER BY occurred_at"
            ).fetchall():
                events_by_app.setdefault(str(ev["application_id"]), []).append(dict(ev))

        jobs_by_id: dict[str, dict[str, Any]] = {}
        interviewed_jobs: list[dict[str, Any]] = []
        for row in rows:
            record = dict(row)
            app_id = record.get("application_id")
            events = events_by_app.get(str(app_id), []) if app_id else []
            record["events"] = events
            jobs_by_id[str(record["id"])] = record

            stage = (record.get("current_stage") or "").strip()
            had_interview_event = any(
                (ev.get("event_type") in INTERVIEW_EVENT_TYPES or ev.get("to_stage") in INTERVIEW_STAGES)
                for ev in events
            )
            if stage in INTERVIEW_STAGES or had_interview_event:
                interviewed_jobs.append(record)

        return jobs_by_id, interviewed_jobs
    finally:
        conn.close()


def _extract_dir_metadata(app_dir: Path) -> dict[str, Any]:
    meta = _read_json_dict(app_dir / "workspace-metadata.json")
    if meta:
        return meta
    snap = _read_json_dict(app_dir / "job-snapshot.json")
    if snap:
        return snap
    for preview_json in sorted(app_dir.glob(".tailor-preview-*/preview.json")):
        preview = _read_json_dict(preview_json)
        if preview:
            return preview
    return {}


def _match_job_for_dir(
    app_dir: Path,
    meta: dict[str, Any],
    jobs_by_id: dict[str, dict[str, Any]],
    by_source_id: dict[str, dict[str, Any]],
    by_hash: dict[str, dict[str, Any]],
) -> Optional[dict[str, Any]]:
    candidates = [
        meta.get("job_id"),
        meta.get("application_key"),
        meta.get("job", {}).get("id") if isinstance(meta.get("job"), dict) else None,
        app_dir.name,
    ]
    for cand in candidates:
        if not cand:
            continue
        key = str(cand)
        if key in jobs_by_id:
            return jobs_by_id[key]
        if key in by_source_id:
            return by_source_id[key]
        if key in by_hash:
            return by_hash[key]
    return None


def _choose_date(app_dir: Optional[Path], job: Optional[dict[str, Any]], meta: dict[str, Any]) -> str:
    if job:
        applied = _valid_date(job.get("applied_date"))
        if applied:
            return applied
    meta_date = _valid_date(meta.get("created_at"))
    if meta_date:
        return meta_date
    if job:
        for key in ("app_created_at", "job_created_at"):
            d = _valid_date(job.get(key))
            if d:
                return d
    if app_dir is not None:
        prefix = _valid_date(app_dir.name[:10])
        if prefix:
            return prefix
        try:
            return datetime.fromtimestamp(app_dir.stat().st_mtime).date().isoformat()
        except OSError:
            pass
    return datetime.now().date().isoformat()


def _canonical_dirname_for_job(job: dict[str, Any], app_dir: Optional[Path] = None, meta: Optional[dict[str, Any]] = None) -> str:
    date_str = _choose_date(app_dir, job, meta or {})
    short_id = _short_id_for_key(str(job["id"]))
    return generate_application_workspace_dirname(
        str(job.get("company") or "Company"),
        str(job.get("title") or "Role"),
        date_str=date_str,
        short_id=short_id,
    )


def _render_interview_notes(job: dict[str, Any]) -> str:
    events = [
        ev for ev in job.get("events", [])
        if ev.get("event_type") in INTERVIEW_EVENT_TYPES or ev.get("to_stage") in INTERVIEW_STAGES
    ]
    lines = [
        f"# {job.get('company') or 'Unknown Company'} — {job.get('title') or 'Unknown Role'}",
        "",
        f"- **Job ID**: `{job['id']}`",
        f"- **Application ID**: `{job.get('application_id') or 'N/A'}`",
        f"- **Current Stage**: `{job.get('current_stage') or 'unknown'}`",
        f"- **Outcome**: `{job.get('outcome') or 'active'}`",
        f"- **Applied Date**: `{job.get('applied_date') or 'N/A'}`",
        "",
        "## Recorded Interview / Assessment Milestones",
    ]
    if events:
        for ev in events:
            occurred = _valid_date(ev.get("occurred_at")) or str(ev.get("occurred_at") or "")
            label = ev.get("title") or ev.get("event_type") or "event"
            lines.append(f"- {occurred}: {label}")
    else:
        lines.append("- (Stage reflects interview/assessment without separate milestone event)")
    lines.extend(["", "## Interview Materials & Prep Notes", "", "- Add debriefs, panel questions, or prep links here.", ""])
    return "\n".join(lines)


def _find_interview_prep_files(app_dir: Path) -> list[Path]:
    prep_files: list[Path] = []
    if not app_dir.is_dir():
        return prep_files
    prep_tokens = ("interview", "prep", "story", "stories", "qa", "brief", "quick_reference", "debrief")
    for item in sorted(app_dir.iterdir()):
        if item.name in IGNORED_APP_SYSTEM_NAMES or item.name.startswith(".tailor-preview-"):
            continue
        if item.name.endswith((".sha256", ".lock")):
            continue
        if item.is_dir() and any(tok in item.name.lower() for tok in ("interview", "prep")):
            for sub_file in sorted(item.rglob("*")):
                if sub_file.is_file() and sub_file.suffix.lower() in {".md", ".txt", ".pdf", ".typ", ".yaml", ".yml", ".docx"}:
                    prep_files.append(sub_file)
        elif item.is_file() and item.suffix.lower() in {".md", ".txt", ".pdf", ".typ", ".yaml", ".yml", ".docx"}:
            if any(token in item.name.lower() for token in prep_tokens):
                prep_files.append(item)
    return prep_files


def build_workspace_plan(workspace_dir: Path, db_path: Path) -> WorkspacePlan:
    plan = WorkspacePlan()
    jobs_by_id, interviewed_jobs = _load_db_records(db_path)
    by_source_id = {
        str(job["source_job_id"]): job
        for job in jobs_by_id.values()
        if job.get("source_job_id")
    }
    by_hash = {
        f"application-{hashlib.sha256(jid.encode('utf-8')).hexdigest()}": job
        for jid, job in jobs_by_id.items()
    }

    legacy_master = workspace_dir / "master_resume"
    target_master = workspace_dir / "master_evidence"
    if legacy_master.is_dir() and not target_master.exists():
        plan.rename_master_dir = (legacy_master, target_master)

    # 1. Inspect workspace/ root
    archive_drafts_dir = workspace_dir / "_archive" / "authored-drafts"
    archive_legacy_dir = workspace_dir / "_archive" / "legacy-root"
    if workspace_dir.is_dir():
        for entry in sorted(workspace_dir.iterdir()):
            name = entry.name
            if name in CORE_ROOT_ITEMS:
                continue
            if entry.is_dir() and name in TEST_CACHE_ROOT_DIRS:
                plan.root_deletes.append(entry)
            elif entry.is_file() and re.fullmatch(r"authored_(resume|cover_letter)_.*\.json", name):
                dest = archive_drafts_dir / name
                if dest.exists():
                    plan.archive_conflicts.append((entry, dest))
                else:
                    plan.root_draft_archives.append((entry, dest))
            else:
                dest = archive_legacy_dir / name
                if dest.exists():
                    plan.archive_conflicts.append((entry, dest))
                else:
                    plan.root_legacy_archives.append((entry, dest))

    # 2. Inspect workspace/applications/
    apps_dir = workspace_dir / "applications"
    job_to_final_app_dir: dict[str, Path] = {}
    job_to_source_app_dir: dict[str, Path] = {}
    planned_app_targets: set[Path] = set()
    archive_agent_dir = workspace_dir / "_archive" / "agent-work"

    if apps_dir.is_dir():
        existing_names = {p.name for p in apps_dir.iterdir() if p.is_dir()}
        for entry in sorted(apps_dir.iterdir()):
            if not entry.is_dir():
                continue
            if entry.name == ".test-stage":
                plan.app_deletes.append(entry)
                continue
            if entry.name.endswith("-agent-work"):
                dest = archive_agent_dir / entry.name
                if dest.exists():
                    plan.archive_conflicts.append((entry, dest))
                else:
                    plan.app_agent_work_archives.append((entry, dest))
                continue

            meta = _extract_dir_metadata(entry)
            job = _match_job_for_dir(entry, meta, jobs_by_id, by_source_id, by_hash)
            if job:
                jid = str(job["id"])
                job_to_source_app_dir[jid] = entry
                target_name = _canonical_dirname_for_job(job, entry, meta)
                target_path = apps_dir / target_name
                if entry.name == target_name:
                    job_to_final_app_dir[jid] = entry
                    planned_app_targets.add(target_path)
                elif target_name in existing_names or target_path in planned_app_targets:
                    plan.app_collisions.append((entry, target_path, jid))
                    job_to_final_app_dir[jid] = entry
                else:
                    plan.app_renames.append((entry, target_path))
                    planned_app_targets.add(target_path)
                    job_to_final_app_dir[jid] = target_path
            else:
                # Standalone metadata fallback (only when company + title + key exist)
                company = meta.get("company")
                title = meta.get("title")
                key = meta.get("application_key") or meta.get("job_id")
                if isinstance(company, str) and company.strip() and isinstance(title, str) and title.strip() and key:
                    target_name = generate_application_workspace_dirname(
                        company,
                        title,
                        date_str=_choose_date(entry, None, meta),
                        short_id=_short_id_for_key(str(key)),
                    )
                    target_path = apps_dir / target_name
                    if entry.name != target_name and target_name not in existing_names and target_path not in planned_app_targets:
                        plan.app_renames.append((entry, target_path))
                        planned_app_targets.add(target_path)
                else:
                    plan.unmapped_app_dirs.append(entry)

    # 3. Organize workspace/interviews/ for all interviewed positions
    interviews_dir = workspace_dir / "interviews"
    seen_interview_targets: set[Path] = set()
    for job in sorted(interviewed_jobs, key=lambda j: (_choose_date(None, j, {}), str(j.get("company") or ""))):
        jid = str(job["id"])
        app_dir = job_to_final_app_dir.get(jid)
        source_app_dir = job_to_source_app_dir.get(jid)
        canonical_name = app_dir.name if app_dir is not None else _canonical_dirname_for_job(job)
        target_dir = interviews_dir / canonical_name
        if target_dir in seen_interview_targets:
            continue
        seen_interview_targets.add(target_dir)

        if not target_dir.exists():
            plan.interview_dirs.append(target_dir)
        notes_path = target_dir / "notes.md"
        if not notes_path.exists():
            plan.interview_notes.append((notes_path, _render_interview_notes(job)))

        legacy_interview_dir = interviews_dir / jid
        if legacy_interview_dir.is_dir() and legacy_interview_dir != target_dir:
            for item in sorted(legacy_interview_dir.iterdir()):
                dest = target_dir / item.name
                if not dest.exists():
                    plan.interview_legacy_moves.append((item, dest))

        if source_app_dir is not None and app_dir is not None:
            for prep in _find_interview_prep_files(source_app_dir):
                rel = prep.relative_to(source_app_dir)
                post_rename_src = app_dir / rel
                dest = target_dir / prep.name
                if not dest.exists():
                    plan.interview_copies.append((post_rename_src, dest))

        plan.interview_summaries.append({
            "dirname": canonical_name,
            "company": str(job.get("company") or ""),
            "title": str(job.get("title") or ""),
            "stage": str(job.get("current_stage") or ""),
        })

    return plan


def apply_workspace_plan(plan: WorkspacePlan) -> None:
    if plan.rename_master_dir:
        src, dst = plan.rename_master_dir
        src.rename(dst)

    for path in plan.root_deletes:
        shutil.rmtree(path)

    for src, dst in plan.root_draft_archives + plan.root_legacy_archives:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))

    for path in plan.app_deletes:
        shutil.rmtree(path)

    for src, dst in plan.app_agent_work_archives:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))

    failed_renames: dict[Path, Path] = {}
    for src, dst in plan.app_renames:
        try:
            src.rename(dst)
        except OSError as exc:
            failed_renames[dst] = src
            plan.locked_renames.append((src, dst, str(exc)))

    for directory in plan.interview_dirs:
        directory.mkdir(parents=True, exist_ok=True)

    for notes_path, content in plan.interview_notes:
        notes_path.parent.mkdir(parents=True, exist_ok=True)
        notes_path.write_text(content, encoding="utf-8")

    for src, dst in plan.interview_legacy_moves:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))

    for src, dst in plan.interview_copies:
        actual_src = src
        if not actual_src.exists():
            for failed_dst, original_src in failed_renames.items():
                try:
                    rel = src.relative_to(failed_dst)
                    actual_src = original_src / rel
                    break
                except ValueError:
                    continue
        if actual_src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(actual_src, dst)


def print_plan_summary(plan: WorkspacePlan, workspace_dir: Path, applied: bool) -> None:
    mode = "APPLIED" if applied else "DRY-RUN (no files modified)"
    print(f"=== DoorKnock Workspace Organizer [{mode}] ===")
    print(f"Workspace: {workspace_dir}")
    print(f"- Rename master_resume -> master_evidence: {'YES' if plan.rename_master_dir else 'no (already migrated or absent)'}")
    print(f"- Root test/cache dirs to delete: {len(plan.root_deletes)}")
    print(f"- Root authored_* drafts to archive: {len(plan.root_draft_archives)}")
    print(f"- Root legacy files/dirs to archive: {len(plan.root_legacy_archives)}")
    print(f"- Applications to rename to YYYY-MM-DD-company-title-shortid: {len(plan.app_renames)}")
    print(f"- Applications *-agent-work dirs to archive: {len(plan.app_agent_work_archives)}")
    print(f"- Applications test dirs (.test-stage) to delete: {len(plan.app_deletes)}")
    print(f"- Unmapped application dirs (left untouched): {len(plan.unmapped_app_dirs)}")
    print(f"- Application rename collisions (skipped): {len(plan.app_collisions)}")
    print(f"- Archive destination conflicts (skipped): {len(plan.archive_conflicts)}")
    print(f"- Interviewed positions organized into interviews/: {len(plan.interview_summaries)}")
    print(f"  - New interview dirs: {len(plan.interview_dirs)}, notes.md files: {len(plan.interview_notes)}, prep copies: {len(plan.interview_copies)}, legacy moves: {len(plan.interview_legacy_moves)}")

    if plan.app_renames:
        print("\nSample application renames (up to 15):")
        for src, dst in plan.app_renames[:15]:
            print(f"  {src.name}  ->  {dst.name}")

    if plan.unmapped_app_dirs:
        print("\nUnmapped application dirs (kept in place, up to 15):")
        for path in plan.unmapped_app_dirs[:15]:
            print(f"  {path.name}")

    if plan.app_collisions:
        print("\nApplication rename collisions (skipped):")
        for src, dst, jid in plan.app_collisions:
            print(f"  {src.name}  !->  {dst.name} (job_id={jid})")

    if plan.locked_renames:
        print(f"\nLocked/skipped renames ({len(plan.locked_renames)}):")
        for src, dst, reason in plan.locked_renames:
            print(f"  {src.name}  !->  {dst.name} ({reason})")

    if plan.interview_summaries:
        print("\nInterviewed positions for workspace/interviews/:")
        for item in plan.interview_summaries:
            print(f"  [{item['stage']}] {item['dirname']}  ({item['company']} - {item['title']})")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Organize DoorKnock workspace directories.")
    parser.add_argument("--workspace", type=Path, default=WORKSPACE_DIR, help="Path to workspace directory")
    parser.add_argument("--db", type=Path, default=None, help="Path to jobs.db")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files (default)")
    group.add_argument("--apply", action="store_true", help="Execute planned workspace changes")
    args = parser.parse_args(argv)

    db_path = args.db or get_db_path()
    plan = build_workspace_plan(args.workspace, db_path)
    if args.apply:
        apply_workspace_plan(plan)
    print_plan_summary(plan, args.workspace, applied=bool(args.apply))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
