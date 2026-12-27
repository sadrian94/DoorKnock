"""Read-only, job-bound interview preparation. Never call a provider or create files."""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import re

from pypdf import PdfReader
from pypdf.errors import PyPdfError
import yaml

from .. import clock, evidence
from ..config import INTERVIEWS_DIR
from ..database import get_db
from ..evidence_schema import eligible_evidence, is_eligible
from . import cadence, shortlist, submission


def _resume(job_id, events):
    # Missing details on a later submission must never select an earlier PDF.
    for event in reversed(events):
        if event['event_type'] == 'application_submitted' or event.get('to_stage') == 'applied':
            snapshot = cadence._metadata(event).get('_submission')
            break
    else:
        snapshot = None
    docs = snapshot.get('documents') if isinstance(snapshot, dict) else None
    resume = docs.get('resume') if isinstance(docs, dict) else None
    version = resume.get('version') if isinstance(resume, dict) else None
    if version in ('external', 'none'):
        return {'status': version}, ''
    if not isinstance(version, str) or not re.fullmatch(r'v\d{3,}', version):
        return {'status': 'unknown'}, ''
    try:
        doc = submission.selected_publication(job_id, 'resume', f"{version}:{resume.get('sha256')}")
        pdf = PdfReader(BytesIO(doc.read_verified(submission.APPLICATIONS_DIR)))
        text = ' '.join((page.extract_text() or '') for page in pdf.pages)
        return {'status': 'verified', 'version': version}, ' '.join(text.split())
    except (ValueError, TypeError, OSError, PyPdfError, KeyError):
        return {'status': 'unavailable', 'version': version}, ''


def _progress(job_id):
    """Only accept the six-field practice summary for this job, never transcripts."""
    keys = ('practiced_topics', 'strengths', 'practice_needs', 'next_topics')
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', job_id):
        return {'status': 'unavailable'}
    try:
        root = INTERVIEWS_DIR.resolve()
        suffix = sha256(job_id.encode()).hexdigest()[:6]
        folders = [p for p in root.glob(f'????-??-??-*-{suffix}') if p.is_dir()]
        if len(folders) > 1:
            return {'status': 'unavailable'}
        directory = folders[0] if folders else root / job_id
        path = directory / 'progress.yaml'
        if directory.resolve() != directory or path.resolve() != path:
            return {'status': 'unavailable'}
        if not path.is_file():
            return {'status': 'empty'}
        if path.stat().st_size > 32768:
            return {'status': 'unavailable'}
        data = yaml.safe_load(path.read_bytes())
        if (not isinstance(data, dict) or set(data) != {'job_id', 'updated_at', *keys}
                or data['job_id'] != job_id or not isinstance(data['updated_at'], str)
                or not datetime.fromisoformat(data['updated_at']).tzinfo
                or any(not isinstance(data[k], list) or
                       any(not isinstance(v, str) or len(v) > 500 for v in data[k]) for k in keys)):
            return {'status': 'unavailable'}
        return dict(status='ready', updated_at=data['updated_at'],
                    **{key: data[key][:3] for key in keys})
    except (OSError, RuntimeError, ValueError, yaml.YAMLError):
        return {'status': 'unavailable'}


def _examples():
    try:
        raw = evidence.load_master_evidence()
        if not raw:
            return 'missing', [], []
        bank = eligible_evidence(raw)
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError):
        return 'unavailable', [], []
    examples, terms = [], []
    for section in ('experiences', 'projects'):
        for entry in bank.get(section, []):
            bullets = entry.get('bullets')
            if not isinstance(bullets, list) or not is_eligible(entry):
                continue
            for bullet in bullets:
                if not isinstance(bullet, dict) or not is_eligible(bullet):
                    continue
                text = bullet.get('text')
                if not isinstance(text, str) or not text.strip():
                    continue
                # A pending metric can also appear in the sentence itself.
                metrics = bullet.get('metrics', [])
                if not isinstance(metrics, list) or any(not isinstance(m, dict) or not is_eligible(m) for m in metrics):
                    continue
                confirmed = (entry['status'] == bullet['status'] == 'confirmed'
                             and all(m['status'] == 'confirmed' for m in metrics))
                examples.append(dict(text=text, scope=entry.get('evidence_class') or section,
                                     confirmed=confirmed))
    skills = bank.get('technical_skills')
    if isinstance(skills, dict):
        for values in skills.values():
            if isinstance(values, list):
                terms.extend(s.get('text') for s in values if isinstance(s, dict) and is_eligible(s))
    status = 'ready' if bank.get('schema_version') == 2 else 'legacy'
    return status, sorted(examples, key=lambda x: not x['confirmed']), terms


def _matches(job, pdf_text):
    status, examples, skills = _examples()
    analysis = shortlist._analysis(job['analysis_json']) or {}
    required = analysis.get('technical_skills_required')
    required = required if isinstance(required, list) else []
    posting = ' '.join((job['job_description'] or '').split())
    rows, seen = [], set()
    for index, term in enumerate([*required, *skills, *shortlist.SKILL_NAMES]):
        if not isinstance(term, str):
            continue
        label = ' '.join(term.split())
        if not 1 <= len(label) <= 80 or label.casefold() in {'none', 'unknown', 'not specified', 'n/a'}:
            continue
        label = shortlist.SKILL_LOOKUP.get(label.casefold(), label)
        if label.casefold() in seen:
            continue
        names = (label, *shortlist.SKILL_NAMES.get(label, ()))
        match = re.compile(r'(?<![\w+#])(?:' + '|'.join(map(re.escape, names)) + r')(?![\w+#])', re.I).search
        mentioned = bool(match(posting))
        if not mentioned and index >= len(required):
            continue
        example = next((item for item in examples if match(item['text'])), None)
        key = sha256(label.casefold().encode()).hexdigest()[:16]
        rows.append(dict(key=key, label=label, mentioned=mentioned, example=example,
                         on_resume=bool(match(pdf_text)) if pdf_text else None))
        seen.add(label.casefold())
        if len(rows) >= 12:
            break
    return status, rows


def prepare(application_id, event_id):
    with get_db() as db:
        db.execute('BEGIN')
        app = db.execute('SELECT * FROM applications WHERE id=?', (application_id,)).fetchone()
        if not app:
            return None
        events = [dict(e) for e in db.execute(
            'SELECT * FROM timeline_events WHERE application_id=? ORDER BY julianday(occurred_at),rowid',
            (application_id,)) if cadence.visible_event(e)]
        action = cadence.next_action(dict(app), events, [], False, include_preview=False)
        if action.get('interview', {}).get('event_id') != event_id:
            return None
        job = db.execute('SELECT id, title, company, job_description, analysis_json FROM jobs WHERE id=?',
                         (action['job_id'],)).fetchone()
    resume, text = _resume(job['id'], events)
    status, rows = _matches(job, text)
    return dict(application_id=application_id, job_id=job['id'], company=job['company'], title=job['title'],
                stage=action['current_stage'], interview=action['interview'],
                timezone=clock.get_time_settings()['timezone'], resume=resume,
                evidence=status, topics=rows, progress=_progress(job['id']))
