from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from .clock import utc_now
from .config import (
    DOORKNOCK_MASTER_EVIDENCE_YAML_PATH,
    LEGACY_MASTER_EVIDENCE_YAML_PATH,
    WORKSPACE_DIR,
)
from .evidence_schema import validate_evidence_bank


def _resolve_master_evidence_path() -> Path:
    if DOORKNOCK_MASTER_EVIDENCE_YAML_PATH.exists():
        return DOORKNOCK_MASTER_EVIDENCE_YAML_PATH
    default_path = WORKSPACE_DIR / "master_evidence" / "master_evidence.yaml"
    if DOORKNOCK_MASTER_EVIDENCE_YAML_PATH == default_path and LEGACY_MASTER_EVIDENCE_YAML_PATH.exists():
        return LEGACY_MASTER_EVIDENCE_YAML_PATH
    return DOORKNOCK_MASTER_EVIDENCE_YAML_PATH


def load_master_evidence() -> Optional[Dict[str, Any]]:
    """Load structured candidate evidence bank from YAML."""
    evidence_path = _resolve_master_evidence_path()
    if evidence_path.exists():
        try:
            data = yaml.safe_load(evidence_path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise ValueError("Cannot read master_evidence.yaml as valid YAML") from exc
        return validate_evidence_bank(data)
    return None


def format_evidence_for_prompt(evidence: Dict[str, Any]) -> str:
    """Serialize the full structured evidence record without dropping YAML fields."""
    return yaml.safe_dump(evidence, allow_unicode=True, sort_keys=False).strip()


def get_candidate_master_context() -> str:
    """
    Retrieve candidate master context from the YAML evidence bank only.
    """
    evidence = load_master_evidence()
    if evidence:
        return format_evidence_for_prompt(evidence)
    return ""


def backup_master_evidence() -> Optional[Path]:
    """Create a timestamped backup of master_evidence.yaml before editing."""
    evidence_path = _resolve_master_evidence_path()
    if not evidence_path.exists():
        return None
    timestamp = utc_now().strftime("%Y%m%d_%H%M%S_%fZ")
    backup_path = evidence_path.parent / f"master_evidence.{timestamp}.yaml.bak"
    backup_path.write_text(evidence_path.read_text(encoding="utf-8"), encoding="utf-8")
    return backup_path
