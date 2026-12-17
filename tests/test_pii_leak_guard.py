import re
import subprocess
from pathlib import Path
import yaml
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

EXCLUDE_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "workspace",
    "data",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".pytest-tmp",
}

EXCLUDE_EXTENSIONS = {
    ".pyc",
    ".png",
    ".jpg",
    ".pdf",
    ".ico",
    ".db",
    ".lock",
}

def _private_path(path):
    parts = path.lower().split('/')
    name = parts[-1]
    return (any(part in {'workspace', 'data'} for part in parts)
            or name == '.env' or (name.startswith('.env.') and name != '.env.example')
            or name.endswith(('.db', '.db-shm', '.db-wal')))


def check_git_boundary(root):
    paths = subprocess.check_output(['git', 'ls-files', '--cached', '-z'], cwd=root)
    if any(_private_path(p) for p in paths.decode('utf-8').split('\0')):
        pytest.fail('Private paths are tracked or staged. Inspect the Git index locally.', pytrace=False)


def test_git_boundary():
    check_git_boundary(REPO_ROOT)


def get_candidate_pii_tokens(root) -> list[str]:
    """Read candidate-private tokens only for the source-leakage guard."""
    tokens = []

    def add_token(value, minimum_length=4):
        if isinstance(value, str) and len(value.strip()) >= minimum_length:
            tokens.append(value.strip())

    profile_path = root / "workspace" / "profile.yaml"
    if profile_path.exists():
        try:
            data = yaml.safe_load(profile_path.read_text(encoding="utf-8")) or {}
            for key in ["full_name", "preferred_name", "email", "phone", "linkedin_url", "github_url"]:
                val = data.get(key)
                add_token(val)
                if isinstance(val, str) and "@" in val:
                    add_token(val.split("@")[0])
                if isinstance(val, str):
                    digits_only = re.sub(r"\D", "", val)
                    if len(digits_only) >= 7:
                        add_token(digits_only, minimum_length=7)
        except (OSError, ValueError, yaml.YAMLError, AttributeError, TypeError):
            # Fail outside the handler to avoid echoing parser context.
            tokens.clear()
        if not tokens:
            pytest.fail('Cannot extract comparison values from private profile.', pytrace=False)

    evidence_path = root / "workspace" / "master_evidence" / "master_evidence.yaml"
    if not evidence_path.exists():
        evidence_path = root / "workspace" / "master_resume" / "master_evidence.yaml"
    if evidence_path.exists():
        before = len(tokens)
        try:
            evidence = yaml.safe_load(evidence_path.read_text(encoding="utf-8")) or {}
            for experience in evidence.get("experiences", []):
                for key in ("company", "role", "dates", "location"):
                    add_token(experience.get(key), minimum_length=8)
                for bullet in experience.get("bullets", []):
                    add_token(bullet.get("text"), minimum_length=32)
                    for metric in bullet.get("metrics", []):
                        add_token(metric.get("text") if isinstance(metric, dict) else metric, minimum_length=8)
            for project in evidence.get("projects", []):
                for key in ("name", "github_url"):
                    add_token(project.get(key), minimum_length=8)
                for bullet in project.get("bullets", []):
                    add_token(bullet.get("text"), minimum_length=32)
                    for metric in bullet.get("metrics", []):
                        add_token(metric.get("text") if isinstance(metric, dict) else metric, minimum_length=8)
            for education in evidence.get("education", []):
                for key in ("institution", "degree", "year", "location"):
                    add_token(education.get(key), minimum_length=8)
            for cert_type in ("primary", "secondary"):
                for certification in evidence.get("certifications", {}).get(cert_type, []):
                    add_token(certification.get("name") if isinstance(certification, dict) else certification, minimum_length=8)
        except (OSError, ValueError, yaml.YAMLError, AttributeError, TypeError):
            del tokens[before:]
        if len(tokens) == before:
            pytest.fail('Cannot extract comparison values from private evidence.', pytrace=False)
    return list(set(tokens))

def check_source_content(root):
    """Ensure no personal PII from workspace is hardcoded in frontend, backend, docs, or tests."""
    pii_tokens = [token.lower() for token in get_candidate_pii_tokens(root)]
    if not pii_tokens:
        pytest.skip('No private comparison inputs; Git boundary checked separately.')


    def check_text(text):
        lowered = text.lower()
        if any(token in lowered for token in pii_tokens):
            pytest.fail('Private comparison value matched repository source.', pytrace=False)

    # A working-tree edit or deletion can hide bytes still staged for commit.
    differs_from_index = set(subprocess.check_output(
        ['git', 'diff', '--name-only', '--no-renames', '-z'], cwd=root,
    ).decode('utf-8').split('\0'))
    paths = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
    ).decode("utf-8").split("\0")
    for relative_path in paths:
        if not relative_path or _private_path(relative_path):
            continue
        p = root / relative_path
        if p.is_dir():
            continue
        # Check exclusion directories
        parts = p.relative_to(root).parts
        if any(part in EXCLUDE_DIRS or part.startswith(".uv-cache") for part in parts):
            continue
        if p.suffix.lower() in EXCLUDE_EXTENSIONS:
            continue
        if relative_path in differs_from_index:
            result = subprocess.run(['git', 'show', ':' + relative_path], cwd=root, capture_output=True, check=True)
            check_text(result.stdout.decode('utf-8', errors='ignore'))
        if p.is_symlink():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except FileNotFoundError:
            continue
        except OSError:
            pytest.fail('Cannot read a source file for privacy review.', pytrace=False)
        check_text(text)


def test_zero_candidate_pii_leak_in_tracked_code():
    check_source_content(REPO_ROOT)


def test_synthetic_privacy_boundaries(tmp_path):
    def git(*args):
        subprocess.run(['git', *args], cwd=tmp_path, check=True, capture_output=True)

    git('init', '-q')
    check_git_boundary(tmp_path)
    with pytest.raises(pytest.skip.Exception):
        check_source_content(tmp_path)
    profile = tmp_path / 'workspace' / 'profile.yaml'
    profile.parent.mkdir()
    marker = 'Synthetic-Privacy-Canary'
    profile.write_text('full_name: [' + marker, encoding='utf-8')
    with pytest.raises(pytest.fail.Exception, match='private profile') as invalid:
        check_source_content(tmp_path)
    assert marker not in str(invalid.value)
    profile.write_text('full_name: ' + marker, encoding='utf-8')
    git('add', '-f', 'workspace/profile.yaml')
    with pytest.raises(pytest.fail.Exception, match='Private paths'):
        check_git_boundary(tmp_path)
    check_source_content(tmp_path)
    (tmp_path / 'note.txt').write_text(marker, encoding='utf-8')
    with pytest.raises(pytest.fail.Exception, match='matched repository source') as leak:
        check_source_content(tmp_path)
    assert marker not in str(leak.value)
    git('add', 'note.txt')
    (tmp_path / 'note.txt').unlink()
    with pytest.raises(pytest.fail.Exception, match='matched repository source'):
        check_source_content(tmp_path)
