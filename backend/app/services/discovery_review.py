"""Local-only discovery signals. A listing is a lead, never proof of eligibility."""
from collections import defaultdict
from datetime import date, datetime
import re

import yaml

from ..config import WORKSPACE_DIR
from .discovery import normalized

PROFILE = WORKSPACE_DIR / "profile.yaml"
_STATE_NAMES = """AL Alabama|AK Alaska|AZ Arizona|AR Arkansas|CA California|CO Colorado|CT Connecticut|DE Delaware|
DC District of Columbia|FL Florida|GA Georgia|HI Hawaii|ID Idaho|IL Illinois|IN Indiana|IA Iowa|KS Kansas|
KY Kentucky|LA Louisiana|ME Maine|MD Maryland|MA Massachusetts|MI Michigan|MN Minnesota|MS Mississippi|
MO Missouri|MT Montana|NE Nebraska|NV Nevada|NH New Hampshire|NJ New Jersey|NM New Mexico|NY New York|
NC North Carolina|ND North Dakota|OH Ohio|OK Oklahoma|OR Oregon|PA Pennsylvania|RI Rhode Island|
SC South Carolina|SD South Dakota|TN Tennessee|TX Texas|UT Utah|VT Vermont|VA Virginia|WA Washington|
WV West Virginia|WI Wisconsin|WY Wyoming"""
STATES = dict(entry.split(" ", 1) for entry in _STATE_NAMES.replace("\n", "").split("|"))
_STATE_PATTERN = re.compile(r"\b(?:" + "|".join(sorted(STATES.values(), key=len, reverse=True)) + r")\b", re.I)
_BY_NAME = {name.lower(): code for code, name in STATES.items()}
_LIMIT = re.compile(
    r"\b(?:remote (?:role |position )?(?:only )?(?:within|in|from)|"
    r"(?:must|need to|required to) (?:currently )?(?:live|reside|be (?:based|located|living|residing)) (?:in|within)|"
    r"(?:must be (?:a )?|only (?:open|available) to |only )residents? of|"
    r"you live in one of these states|eligible states|residency required in)"
    r"\b\s*:?\s*(?:(?:one of )?the (?:following )?states?\b(?: of)?\s*:?\s*)?", re.I)
_EXCLUDE = re.compile(
    r"\b(?:excluding|except(?: for)?|not (?:available|open) (?:in|to(?: residents of)?)|"
    r"(?:cannot|must not|may not|can not) (?:live|reside|be (?:based|located)) (?:in|within)|"
    r"ineligible states)\b\s*:?\s*", re.I)
_STATE_TOKEN = rf"(?:{_STATE_PATTERN.pattern}|(?-i:\b(?:{'|'.join(STATES)})\b))"
_OR_SEPARATOR = re.compile(rf"({_STATE_TOKEN}),?\s+OR\s+(?={_STATE_TOKEN})", re.I)
_RESIDENTS = re.compile(
    rf"(?P<places>{_STATE_TOKEN}(?:(?:\s*[,/&]\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+){_STATE_TOKEN}){{0,50}})"
    r"\s+(?:(?:residents?\s+)?only|residency (?:is )?required|"
    r"residents?\s+(?P<excluded>(?:are )?(?:excluded|ineligible|not eligible)))\b", re.I)


def _states(text):
    # Two-letter codes must be capitalized. Avoid reading "in" or "or" as states.
    text = _OR_SEPARATOR.sub(r"\1 ", text)
    found = {_BY_NAME[m.group().lower()] for m in _STATE_PATTERN.finditer(text)}
    remainder = _STATE_PATTERN.sub(" ", text)
    found.update(set(re.findall(r"\b[A-Z]{2}\b", remainder)) & STATES.keys())
    return found


def _list_states(value):
    # Only act on an unambiguous state list, not an office address or a sentence.
    part = re.split(r"[.;!?\n)]| (?:This (?:position|role)|Key Skills)\b", value, maxsplit=1)[0].strip(" :")
    part = re.sub(r"\s+residents?(?: only)?$", "", part, flags=re.I)
    states = _states(part)
    part = re.sub(r"\b(?:[Oo]nly|ONLY|[Aa]nd|AND|[Oo]r)\b", " ", part)
    part = re.sub(r"[,/&\s]+", " ", part).strip()
    leftovers = _STATE_PATTERN.sub(" ", part)
    leftovers = re.sub(r"\b[A-Z]{2}\b", lambda m: " " if m.group() in STATES else m.group(), leftovers)
    return set() if leftovers.strip() else states


def remote_status(lead, state):
    if not state or lead["workplace"] in ("hybrid", "onsite"):
        return ""
    rules = []
    uncertain = False
    for field in ("title", "location", "requirements", "description"):
        text = re.sub(r"[ \t]+", " ", lead.get(field) or "")
        for match in _RESIDENTS.finditer(text):
            states = _states(match["places"])
            # A negated rule or an incomplete list should never authorize a pick.
            prefix = text[max(0, match.start()-42):match.start()]
            if re.search(r"\b(?:not|except|excluding|outside|no)\b[^.!?]*$|[/&]\s*$", prefix, re.I):
                uncertain = True
            elif not match["excluded"] or state in states:
                rules.append(state in states and match["excluded"] is None)
        if field == "title":
            match = re.search(r"\b[Rr]emote\s+([A-Z]{2}(?:,\s*[A-Z]{2})+)\)?$", text)
            if match and (codes := _list_states(match[1])):
                rules.append(state in codes)
        for pattern, exclude in ((_EXCLUDE, True), (_LIMIT, False)):
            for match in pattern.finditer(text):
                segment = text[match.end():match.end()+320]
                clause = re.split(r"[.;!?\n)]", segment, maxsplit=1)[0]
                if re.match(r"(?:the )?(?:US|USA|United States)\b", clause, re.I) and not _states(clause):
                    uncertain |= exclude
                    continue
                states = _list_states(segment)
                if not states and (not exclude or _states(clause)):
                    uncertain = True
                if re.search(r"\bnot\s+$", text[max(0, match.start()-6):match.start()], re.I):
                    uncertain = True
                if states and (not exclude or state in states):
                    rules.append(state in states and not exclude)
    location = lead["location"]
    if uncertain or re.search(r"\b(?:UK|United Kingdom|Ireland|Canada|Australia|Germany|India)\b", location, re.I):
        return "review"
    if not lead["workplace"] and not rules:
        return ""
    places = _states(location)
    if rules:
        if places and state not in places and any(rules):
            return "review"
        if state in places and not all(rules) and not _EXCLUDE.search(location):
            return "review"
        if all(rules):
            return "listed"
        return "review" if any(rules) else "restricted"
    if re.search(r"\b(?:except|excluding)\b", location, re.I):
        return "review"
    if places:
        return "listed" if state in places else "review"
    if re.search(r"\b(?:USA?|United States)\b", location, re.I):
        return "us"
    return "review"


def profile_terms(enabled):
    if not enabled:
        return {}
    try:
        raw = yaml.safe_load(PROFILE.read_bytes())
    except (OSError, yaml.YAMLError, ValueError):
        return {}
    prefs = raw.get("career_preferences") if isinstance(raw, dict) else None
    if not isinstance(prefs, dict):
        return {}
    out = {}
    for key in ("target_roles", "preferred_industries", "levels"):
        values = prefs.get(key)
        if isinstance(values, list):
            names = {normalized(v) for v in values if isinstance(v, str) and normalized(v)}
            if names:
                out[key] = names
    return out


def local_day(stamp, tz):
    try:
        if len(stamp) == 10:
            day = date.fromisoformat(stamp)
        else:
            point = datetime.fromisoformat(stamp)
            if not point.tzinfo:
                return None
            day = point.astimezone(tz).date()
        return day
    except (TypeError, ValueError, OverflowError):
        return None


def posting_order(age):
    return -age if age is not None and age >= 0 else float("-inf")


def score(lead, search, prefs, now):
    """Count only assessable preferences. Never use the candidate's private evidence."""
    reasons = lead["reasons"]
    earned = possible = 0
    evidence = []
    for key, value, weight, label in (
        ("target_roles", lead["title"], 4, "Target role"),
        ("levels", lead.get("level"), 2, "Preferred level"),
        ("preferred_industries", lead["industry"], 1, "Preferred industry"),
    ):
        if key not in prefs:
            continue
        if not value:
            evidence.append((label, None, weight))
            continue
        possible += weight
        matched = any(" " + term + " " in " " + normalized(value) + " " for term in prefs[key])
        evidence.append((label, weight if matched else 0, weight))
        if matched:
            earned += weight
            reasons.append(label)
    if prefs and search.minimum:
        pay = None
        if (lead["minimum"] or 0) >= search.minimum:
            pay = 2
        elif lead["maximum"]:
            pay = int(lead["maximum"] >= search.minimum)
        evidence.append(("Annual pay", pay, 2))
        if pay is not None:
            possible += 2
            earned += pay
    lead["preference_detail"] = dict(earned=earned, missed=possible-earned, net=2*earned-possible,
                                     criteria=evidence)
    lead["preference_score"] = round(100 * earned / possible) if possible else None
    lead["points"] = f"{earned}/{possible}" if possible else ""
    posted = local_day(lead["published"], now.tzinfo)
    lead["posted_day"] = posted.isoformat() if posted else None
    age = (now.date() - posted).days if posted else None
    lead["age_days"] = age
    checked = local_day(lead["success_at"], now.tzinfo)
    last_check = (now.date() - checked).days if checked else None
    if age is not None and age < 0:
        reasons.append("Future posting date · verify")
    if age is not None and age >= 30:
        reasons.append("Posted 30+ days ago · verify availability")
    lead["old_snapshot"] = last_check is None or last_check < 0 or last_check >= 7
    if lead["old_snapshot"]:
        reasons.append("Refresh source before relying on this listing")
    return lead["preference_detail"]["net"], posting_order(age)


def highlights(ranked, catalog, dismissed):
    """Group across every page without merging roles or discarding alternate links."""
    groups = defaultdict(list)
    for _, lead in ranked:
        group = (normalized(lead["company"]), normalized(lead["title"]))
        if not all(group):
            group = (lead["key"],)
        lead["group"] = group
        groups[group].append(lead)

    chosen = set()
    for _, lead in ranked:
        lead["pick"] = False
        if (dismissed or len(chosen) >= 5 or lead["group"] in chosen or lead["stale"]
                or lead["old_snapshot"] or lead["remote_status"] in ("restricted", "review")
                or lead["check_mode"] or (lead["age_days"] is not None and not 0 <= lead["age_days"] < 30)
                or lead.get("preference_score") == 0 or catalog.matches(lead)):
            continue
        chosen.add(lead["group"])
        lead["pick"] = True
    ranked.sort(key=lambda pair: not pair[1]["pick"])
    return groups
