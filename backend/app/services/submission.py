"""Job-bound publication checks shared by browser previews and submission records."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from ..config import APPLICATIONS_DIR


def _manifest(folder: Path) -> dict:
    path = folder / "workspace-metadata.json"
    if path.is_symlink():
        raise ValueError("Linked publication metadata")
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError("Invalid publication metadata")
    return value


@dataclass(frozen=True)
class Publication:
    path: Path
    job_id: str
    kind: str
    digest: str

    @property
    def version(self):
        return self.path.parent.name

    def read_verified(self, root: Path) -> bytes:
        current, content = publication(self.path, root, self.kind, self.job_id)
        if current != self:
            raise ValueError("Document changed after preview. Review it again.")
        return content


def publication(path: Path, root: Path, kind: str, job_id: str) -> tuple[Publication, bytes]:
    """Never infer ownership from names, folder slugs or the most recent version."""
    try:
        path = path.absolute()
        parts = path.relative_to(root.absolute()).parts
        if (not job_id or kind not in ("resume", "cover_letter") or len(parts) != 4
                or parts[1] != kind.replace("_", "-") or not re.fullmatch(r"v\d{3,}", parts[2])
                or path.suffix.lower() != ".pdf" or ".." in parts
                or path.resolve(strict=True) != root.resolve().joinpath(*parts)):
            raise ValueError
        index = _manifest(path.parents[2])
        manifest = _manifest(path.parent)
        filename = index["documents"][kind]["committed_versions"][parts[2]]
        if (filename != path.name or index["job_id"] != job_id or manifest["job_id"] != job_id
                or manifest["document_type"] != kind or manifest["version"] != parts[2]
                or manifest["publication_protocol"] != "indexed-v1" or manifest["success"] is not True):
            raise ValueError
        content = path.read_bytes()
        digest = sha256(content).hexdigest()
        if manifest.get("reviewed_pdf_sha256", digest) != digest or manifest.get("pdf_sha256", digest) != digest:
            raise ValueError
        reader = PdfReader(BytesIO(content))
        if not reader.pages or not any((page.extract_text() or "").strip() for page in reader.pages):
            raise ValueError
        return Publication(path, job_id, kind, digest), content
    except (OSError, KeyError, TypeError, ValueError, PyPdfError) as exc:
        raise ValueError("Choose an indexed, readable PDF published for this job and document type.") from exc


def _job_index(job_id: str):
    """Legacy folders remain readable in Documents, but are not auto-selected."""
    match = None
    for folder in APPLICATIONS_DIR.iterdir() if APPLICATIONS_DIR.is_dir() else ():
        if not folder.is_dir() or folder.resolve().parent != APPLICATIONS_DIR.resolve():
            continue
        try:
            index = _manifest(folder)
        except (OSError, ValueError):
            continue
        if index.get("job_id") == job_id:
            if match:
                raise ValueError("Multiple document folders match this job. Verify the publication index.")
            match = folder, index
    return match


def _versions(index, kind):
    try:
        versions = index["documents"][kind]["committed_versions"]
        if isinstance(versions, dict):
            return {v: name for v, name in versions.items() if re.fullmatch(r"v\d{3,}", v)
                    and isinstance(name, str) and name and Path(name).name == name}
    except (KeyError, TypeError):
        pass
    return {}


def options(job_id: str) -> dict:
    choices = {"resume": [], "cover_letter": []}
    match = _job_index(job_id)
    if not match:
        return choices
    folder, index = match
    for kind, entries in choices.items():
        versions = _versions(index, kind)
        for version in sorted(versions, key=lambda v: int(v[1:]), reverse=True):
            path = folder / kind.replace("_", "-") / version / versions[version]
            try:
                doc, _ = publication(path, APPLICATIONS_DIR, kind, job_id)
            except ValueError:
                continue
            entries.append({"version": version, "filename": doc.path.name, "sha256": doc.digest})
    return choices


def selected_publication(job_id: str, kind: str, choice: str) -> Publication:
    """Resolve the exact version and content selected in the local UI."""
    version, _, expected = choice.partition(":")
    match = _job_index(job_id)
    if (kind not in ("resume", "cover_letter") or not match
            or version not in (versions := _versions(match[1], kind))):
        raise ValueError("Unrecognized published version for this job.")
    path = match[0] / kind.replace("_", "-") / version / versions[version]
    doc, _ = publication(path, APPLICATIONS_DIR, kind, job_id)
    if doc.digest != expected:
        raise ValueError("Document changed. Reopen the form to confirm the version.")
    return doc


def snapshot(conn, application_id: str, selections: dict) -> dict:
    """Capture current posting context separately from user-confirmed submitted versions."""
    job = conn.execute("""
        SELECT j.id, j.source, j.source_job_id, j.company, j.title,
               j.job_description, j.suitability_score
        FROM applications a JOIN jobs j ON j.id=a.job_id WHERE a.id=?
    """, (application_id,)).fetchone()
    docs = {}
    for kind, choice in selections.items():
        if choice in ("external", "none"):
            docs[kind] = {"version": choice}
            continue
        doc = selected_publication(job["id"], kind, choice)
        docs[kind] = {"version": doc.version, "filename": doc.path.name, "sha256": doc.digest}
    return {"documents": docs, "posting_at_recording": dict(job)}
