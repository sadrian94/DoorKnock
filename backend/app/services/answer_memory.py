"""Local, confirmation-based answers for application form previews."""
from collections import Counter
from datetime import date, datetime
import hashlib
import json
import re
import uuid

import yaml

DIRECT = {
    "full name": "full_name", "email": "email", "email address": "email",
    "phone": "phone", "phone number": "phone", "linkedin url": "linkedin_url",
    "linkedin profile": "linkedin_url", "github url": "github_url",
    "portfolio": "portfolio_url", "city": "address.city", "zip code": "address.postal_code",
    "first name": "legal_first_name", "last name": "legal_last_name",
    "legal first name": "legal_first_name", "legal given name": "legal_first_name",
    "given name": "legal_first_name", "legal family name": "legal_last_name",
    "legal last name": "legal_last_name", "family name": "legal_last_name",
    "legal middle name": "legal_middle_name", "middle name": "legal_middle_name",
    "postal code": "address.postal_code", "e-mail address": "email",
}
BLOCK = re.compile(
    r"password|signature|consent|certify|agree|attest|captcha|verification code|"
    r"social security|ssn|passport|birth|gender|disability|veteran|ethnic|race\b|"
    r"sexual orientation|religion|government id|background check|acknowledg|"
    r"self.identif|terms (of|and)|privacy (policy|notice)|demographic|pronouns|"
    r"national (id|insurance)|one.time (code|pass)|\botp\b|voluntary disclosure|"
    r"\bsex\b|driver(?:['’]?s)? licen[sc]e (number|no\.?|#)|taxpayer identifi|"
    r"\b(?:itin|tin|ein)\b|tax id\b|permanent resident card|alien registration", re.I)
DECISION = re.compile(
    r"sponsor|visa|authoriz|citizen|salary|compensation|relocat|travel|available|"
    r"start date|notice period|criminal|convict|willing|clearance|eligible|legally|"
    r"country|when can you start|employment types|work arrangements|contract.to.hire", re.I)


def normalize(s):
    return " ".join(s.strip(" *:?\n").casefold().split())


# Only equivalent whole questions belong together. Never infer polarity, jurisdiction
# or a combined present/future decision from a keyword match.
ALIASES = {
    "country of residence": ("current country of residence", "what is your country of residence"),
    "when can you start": ("when are you available to start", "earliest start date"),
    "what is your notice period": ("notice period",),
    "are you available to work weekends": ("can you work weekends",),
    "are you willing to work overtime": ("would you be willing to work overtime",),
    "are you open to contract-to-hire": ("are you open to contract to hire",),
    "are you authorized to work for any employer in the us": (
        "are you legally authorized to work for any employer in the us",
        "are you authorized to work in the us for any employer",
    ),
    "will you require future employer sponsorship in the us": (
        "will you require employer sponsorship in the future in the us",
        "will you require employer sponsorship in the us in the future",
    ),
}
CANONICAL = {alias: key for key, variants in ALIASES.items() for alias in variants}


def concept(question):
    text = normalize(question)
    text = re.sub(r"\b(?:united states(?: of america)?|u\.s\.a|u\.s|usa)\b\.?", "us", text)
    return DIRECT.get(text, CANONICAL.get(text, text))


def _state(entry):
    if not isinstance(entry, dict) or not isinstance(entry.get("question"), str) or not normalize(entry["question"]):
        return "invalid"
    if BLOCK.search(entry["question"]):
        return "manual"
    if entry.get("status") != "confirmed":
        return "pending"
    value = entry.get("value")
    if (entry.get("type", "confirmed") not in ("confirmed", "preference", "contextual")
            or not isinstance(value, (str, bool, int, float)) or not str(value).strip()
            or not entry.get("source") or not str(entry["source"]).strip()):
        return "unverified"
    try:
        if date.fromisoformat(str(entry["confirmed_on"])) > date.today():
            return "future"
        if entry.get("valid_until") is not None and date.fromisoformat(str(entry["valid_until"])) < date.today():
            return "expired"
    except (KeyError, ValueError):
        return "invalid"
    scope = entry.get("scope")
    if not isinstance(scope, str) or not scope:
        return "invalid"
    if scope in ("US", "global") and entry.get("type") == "contextual":
        return "manual"
    return "confirmed"


def current(entry, url, country=None):
    if _state(entry) != "confirmed":
        return False
    scope = entry["scope"]
    return scope == "global" or (scope == "US" and country == "US") or (scope == url and scope != "US")


def _display(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(value).strip()


def _entries(profile):
    entries = profile.get("application_answers", {})
    if not isinstance(entries, dict):
        raise ValueError("Expected application_answers to be a mapping")
    return entries


def parse_profile(raw):
    """Avoid leaking YAML source lines in errors or local diagnostics."""
    try:
        profile = yaml.safe_load(raw)
    except (yaml.YAMLError, ValueError, OverflowError, RecursionError):
        raise ValueError("Invalid profile YAML. Check the local profile file.") from None
    if not isinstance(profile, dict):
        raise ValueError("Expected a profile mapping.")
    _entries(profile)
    return profile


def memory_report(profile):
    """Report counts only. No questions, answers, identifiers or URLs."""
    counts = Counter()
    groups = {}
    for entry in _entries(profile).values():
        state = _state(entry)
        if state == "confirmed":
            scope = entry["scope"]
            state = scope if scope in ("global", "US") else "site" if scope.startswith("https://") else "review scope"
            group = (scope, concept(entry["question"]))
            groups.setdefault(group, set()).add(_display(entry["value"]).casefold())
        counts[state] += 1
    return {"entries": dict(counts), "conflicting_groups": sum(len(values) > 1 for values in groups.values())}


def remember(path, question, value, scope, expires=None):
    if BLOCK.search(question) or not value.strip() or not normalize(question):
        raise ValueError("Cannot retain this answer")
    if expires and date.fromisoformat(expires) < date.today():
        raise ValueError("Expired answer")
    raw = path.read_bytes()
    profile = parse_profile(raw)
    answers = profile.setdefault("application_answers", {})
    matches = [key for key, entry in _entries(profile).items() if isinstance(entry, dict)
               and entry.get("scope") == scope and isinstance(entry.get("question"), str)
               and concept(entry["question"]) == concept(question)]
    if len(matches) > 1:
        raise ValueError("Conflicting saved entries. Resolve them before updating.")
    key = matches[0] if matches else hashlib.sha256(json.dumps([scope, normalize(question)]).encode()).hexdigest()[:20]
    prior = answers.get(key, {})
    answer_type = "contextual" if scope not in ("global", "US") else (
        "preference" if prior.get("type") == "preference" else "confirmed")
    answers[key] = dict(prior, question=question, value=value, scope=scope, source="user",
                        status="confirmed", confirmed_on=date.today().isoformat(),
                        valid_until=expires or None, type=answer_type)
    backup = path.parent / "_archive" / "backups"
    backup.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    (backup / f"profile-{datetime.now():%Y%m%d}-{token}.bak").write_bytes(raw)
    temp = path.with_suffix(f".{token}.tmp")
    try:
        temp.write_text(yaml.safe_dump(profile, sort_keys=False, allow_unicode=True), encoding="utf8")
        if parse_profile(temp.read_bytes()) != profile or path.read_bytes() != raw:
            raise ValueError("Profile changed, reload before saving")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def direct(profile, label, url, country=None):
    if BLOCK.search(label):
        return {"level": "L4", "value": "", "basis": "manual"}
    q = normalize(label)
    key = DIRECT.get(q, "")
    value = profile
    for part in key.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    candidates = [(k, a) for k, a in _entries(profile).items()
                  if isinstance(a, dict) and isinstance(a.get("question"), str)
                  and concept(a["question"]) == concept(label)]
    matches = [(k, a) for k, a in candidates if current(a, url, country)]
    scoped = [(k, a) for k, a in matches if a["scope"] == url]
    choices = {_display(a["value"]): f'{k} ({a["scope"] if a["scope"] in ("US", "global") else "site"})'
               for k, a in scoped or matches}
    if key and isinstance(value, str) and value.strip():
        choices[value.strip()] = key
    if len(choices) == 1:
        v, source = next(iter(choices.items()))
        return {"level": "L1", "value": v, "basis": source}
    reasons = {_state(a) for _, a in candidates}
    if "confirmed" in reasons:
        reasons.remove("confirmed")
        reasons.add("scope mismatch")
    return {"level": "L4", "value": "", "basis": "conflict" if choices else ", ".join(sorted(reasons)) or "unknown"}


def resolve_option(answer, options):
    if not answer["value"]:
        return answer
    target = answer["value"].strip().casefold()
    matches = [v for v in options if v.strip().casefold() == target]
    if len(matches) == 1:
        return {**answer, "value": matches[0]}
    return {"level": "L4", "value": "", "basis": "no unique matching option"}
