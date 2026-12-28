"""Synthetic, network-isolated application forms. Never use a candidate browser profile."""
import json
from types import SimpleNamespace

import pytest
import yaml

from app import apply
from app.services.answer_memory import memory_report

ORIGIN = "https://demo.invalid"
AUTH = "Are you authorized to work for any employer in the US?"
SPONSOR = "Will you require future employer sponsorship in the US?"


def entry(question, value, scope="global", **overrides):
    return {**dict(question=question, value=value, scope=scope, confirmed_on="2024-01-01",
                   source="user", status="confirmed"), **overrides}


def profile():
    return {"application_answers": {
        "a": entry(AUTH, True, "US"),
        "b": entry(SPONSOR, False, "US"),
        "c": entry("Legal given name", "Example"),
        "d": entry("Mode", "remote"),
    }}


def test_explicit_jurisdiction_preserves_polarity_and_time_window():
    p = profile()
    question = "Are you legally authorized to work for any employer in the United States? *"
    assert apply.direct(p, question, ORIGIN)["basis"] == "scope mismatch"
    assert apply.direct(p, question, ORIGIN, "US")["value"] == "Yes"
    assert apply.direct(p, SPONSOR.replace("US", "U.S."), ORIGIN, "US")["value"] == "No"
    for other in ("Will you now or in the future require employer sponsorship in the US?",
                  AUTH.replace("US", "Canada"), AUTH.replace("you authorized", "you not authorized"),
                  "Are you a US citizen?", "Do you hold clearance?", "Preferred name"):
        assert not apply.direct(p, other, ORIGIN, "US")["value"]
    assert apply.direct(p, "First name", ORIGIN)["value"] == "Example"


def test_memory_health_is_read_only_and_redacted(tmp_path, monkeypatch, capsys):
    p = profile()
    p["application_answers"].update({
        "p": entry("X", None, status="pending"), "expired": entry("Y", 1, valid_until="2020-01-01"),
        "bad": None, "s": entry("Consent", "Yes"), "empty": entry("Z", " "),
        "m": entry("Mode", "Other"), "later": entry("Other", "X", confirmed_on="2999-01-01"),
    })
    assert apply.direct(p, "Mode", ORIGIN)["basis"] == "conflict"
    assert apply.direct(p, "Consent", ORIGIN)["basis"] == "manual"
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(p))
    original = path.read_bytes()
    monkeypatch.setattr(apply, "PROFILE", path)
    monkeypatch.setattr("sys.argv", ["apply", "--memory-report"])
    apply.main()
    report = json.loads(capsys.readouterr().out)
    assert report == memory_report(p) == {
        "entries": {"global": 3, "US": 2, "pending": 1, "invalid": 1, "manual": 1,
                    "expired": 1, "future": 1, "unverified": 1}, "conflicting_groups": 1}
    assert original == path.read_bytes()


def test_update_preserves_scopes_keys_and_original_backup(tmp_path):
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(profile()))
    original = path.read_bytes()
    apply.remember(path, AUTH.replace("US", "United States"), "No", "US")
    updated = yaml.safe_load(path.read_bytes())
    assert len(updated["application_answers"]) == 4
    assert updated["application_answers"]["a"]["value"] == "No"
    assert apply.direct(updated, AUTH, ORIGIN, "US")["value"] == "No"
    assert not apply.direct(updated, AUTH, ORIGIN)["value"]
    assert next(tmp_path.rglob("*.bak")).read_bytes() == original
    with pytest.raises(ValueError):
        apply.remember(path, "I acknowledge the privacy notice", "Yes", "US")


def test_malformed_memory_report_does_not_echo_profile(tmp_path, monkeypatch, capsys):
    path = tmp_path / "profile.yaml"
    path.write_text("application_answers: [synthetic-private-marker")
    monkeypatch.setattr(apply, "PROFILE", path)
    monkeypatch.setattr("sys.argv", ["apply", "--memory-report"])
    with pytest.raises(SystemExit) as exc:
        apply.main()
    assert exc.value.code == 2
    out, err = capsys.readouterr()
    assert not out and "synthetic-private-marker" not in err and "Unable to read" in err


@pytest.fixture(scope="module")
def browser():
    with apply.sync_playwright() as pw:
        try:
            instance = pw.chromium.launch(channel="chrome", headless=True)
        except Exception as exc:
            if "not found" in str(exc).lower():
                pytest.skip("Chrome unavailable")
            raise
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    page = browser.new_page()
    page.set_default_timeout(1800)
    page.route("**/*", lambda route: route.fulfill(content_type="text/html", body="<main></main>"))
    page.goto(ORIGIN + "/start")
    yield page
    page.close()


RADIO = f"""<fieldset><legend>{SPONSOR}</legend>
  <label><input required type="radio" name="s" value="1">YES</label>
  <label><input type="radio" name="s" value="0">NO</label></fieldset>"""

MENU = """<span id="question">Mode</span>
  <button type="button" aria-haspopup="listbox" aria-labelledby="question" aria-controls="opts"
    aria-expanded="false" id="menu" onclick="opts.hidden=false;this.setAttribute('aria-expanded','true')">Select One</button>
  <ul id="opts" hidden role="listbox" onclick="menu.textContent=event.target.textContent;this.hidden=true;
    menu.setAttribute('aria-expanded','false');event.target.setAttribute('aria-selected','true')">
    <li role="option">On site</li><li role="option">Remote</li></ul>"""


def test_choices_require_review_and_read_back(page):
    page.set_content('<form onsubmit="window.sent=true;return false">' + RADIO + MENU +
                     '<select aria-label="Mode"><option value="">Pick</option><option>REMOTE</option></select>'
                     '<button type="submit">Submit</button></form>')
    rows, controls = apply.scan(page, profile(), country="US")
    assert [(r["kind"], r["value"]) for r in rows] == [
        ("radio", "NO"), ("listbox", "Remote"), ("select-one", "REMOTE")]
    assert rows[0]["required"]
    assert not page.locator(":checked").filter(visible=True).count()
    assert page.locator("#opts").is_hidden()
    assert apply.fill(page, page.url, rows, controls, {}) == 3
    assert page.locator('[value="0"]').is_checked()
    assert page.locator("#menu").inner_text() == "Remote"
    assert not apply.scan(page, profile(), country="US")[0]
    assert not page.evaluate("window.sent")


@pytest.mark.parametrize("change", [
    "document.querySelector('legend').textContent='Other question'",
    "document.querySelector('[value=\"0\"]').disabled=true",
    "document.querySelector('[value=\"1\"]').checked=true",
    "document.querySelector('[value=\"1\"]').value='different'",
    "document.querySelector('#opts li').textContent='Other'",
    "document.querySelector('#menu').type='submit'",
])
def test_changed_widgets_stop_before_first_write(page, change):
    page.set_content('<input aria-label="First name">' + RADIO + MENU)
    rows, controls = apply.scan(page, profile(), country="US")
    page.evaluate(change)
    with pytest.raises(ValueError):
        apply.fill(page, page.url, rows, controls, {})
    assert not page.locator('input[aria-label]').input_value()


def test_no_guessing_for_ambiguous_sensitive_or_unsupported_controls(page):
    page.set_content(RADIO.replace(SPONSOR, "Consent") + MENU.replace("On site", "Remote") +
                     '<input type="radio" aria-label="Mode"><input role="combobox" aria-label="Mode">')
    assert not apply.scan(page, profile(), country="US")[0]
    page.set_content(RADIO.replace("NO", "Not sure"))
    rows, _ = apply.scan(page, profile(), country="US")
    assert rows[0]["basis"] == "no unique matching option"
    assert not rows[0]["value"]


def test_workday_style_two_steps_preserve_manual_controls(page):
    # Representative markup only. All requests are intercepted by the page fixture.
    page.set_content('<form data-automation-id="applicationForm"><div data-automation-id="formField-country">'
                     + MENU + '</div><button data-automation-id="bottom-navigation-next-button" '
                     'type="button" onclick="window.advanced=true">Next</button></form>')
    rows, controls = apply.scan(page, profile())
    assert [row["kind"] for row in rows] == ["listbox"]
    assert apply.fill(page, page.url, rows, controls, {}) == 1
    assert not page.evaluate("window.advanced")
    page.goto(ORIGIN + "/questions")
    page.set_content('<form onsubmit="window.sent=true;return false">' + RADIO +
                     '<div role="checkbox" aria-checked="false">I agree</div>'
                     '<button type="submit">Submit</button></form>')
    assert not any(r["value"] for r in apply.scan(page, profile())[0])
    rows, controls = apply.scan(page, profile(), country="US")
    assert apply.fill(page, page.url, rows, controls, {}) == 1
    assert page.locator('[value="0"]').is_checked()
    assert page.get_by_role("checkbox").get_attribute("aria-checked") == "false"
    assert not page.evaluate("window.sent")


def test_manually_opened_listbox_can_unmount_after_selection(page):
    page.set_content(MENU.replace("this.hidden=true", "this.remove()"))
    page.locator("#menu").click()
    rows, controls = apply.scan(page, profile())
    assert apply.fill(page, page.url, rows, controls, {}) == 1
    assert page.locator("#menu").inner_text() == "Remote"
    assert not page.locator("#opts").count()


def test_native_select_checks_disabled_options_before_writing(page):
    page.set_content('<input aria-label="First name"><select aria-label="Mode">'
                     '<option value="">Select</option><option disabled>Remote</option></select>')
    rows, controls = apply.scan(page, profile())
    with pytest.raises(ValueError, match="unavailable"):
        apply.fill(page, page.url, rows, controls, {})
    assert not page.locator("input").input_value()


def test_group_label_via_aria_and_existing_answer_is_preserved(page):
    page.set_content('<div role="radiogroup" aria-labelledby="question" aria-required="true">'
                     '<span id="question">Mode</span><input type="radio" name="choice" aria-label="Office">'
                     '<input type="radio" name="choice" aria-label="Remote"></div>')
    rows, controls = apply.scan(page, profile())
    assert rows[0]["value"] == "Remote" and rows[0]["required"]
    page.locator('[aria-label="Office"]').check()
    with pytest.raises(ValueError):
        apply.fill(page, page.url, rows, controls, {})
    assert page.locator('[aria-label="Office"]').is_checked()
    assert not apply.scan(page, profile())[0]


@pytest.mark.parametrize("kind", ["submit", "image", "reset"])
def test_form_actions_never_treated_as_choice_triggers(page, kind):
    page.set_content(f"""<form onsubmit="window.sent=true;return false">
        <input type="{kind}" role="combobox" aria-label="Mode" readonly aria-expanded="false"
               aria-controls="items" value="Select" onclick="window.clicked=true">
        <ul role="listbox" id="items"><li role="option">Remote</li></ul></form>""")
    rows, controls = apply.scan(page, profile())
    assert not rows and not controls
    assert apply.fill(page, page.url, rows, controls, {}) == 0
    assert not page.evaluate("window.sent || window.clicked")


def test_private_fields_are_neither_proposed_nor_retained(page, tmp_path):
    labels = ["Sex", "Driver license number", "Driver’s license number", "Taxpayer Identification Number"]
    page.set_content("".join(f'<input aria-label="{label}">' for label in labels))
    assert not apply.scan(page, profile())[0]
    for label in labels:
        with pytest.raises(ValueError, match="Cannot retain"):
            apply.remember(tmp_path / "unused.yaml", label, "sample", "global")


def test_contact_fields_are_bound_to_the_applicant_section(page):
    page.set_content("""<fieldset><legend>Applicant</legend><label>Email<input name="me"></label></fieldset>
        <fieldset><legend>Professional reference</legend><label>Email<input name="other"></label>
        <label>First name<input></label></fieldset>
        <section aria-label="Emergency contact"><input aria-label="Phone"></section>
        <input aria-label="Phone" name="reference2Phone">
        <h2>References</h2><input aria-label="First name">""")
    rows, controls = apply.scan(page, {'email': 'sample@example.invalid', 'legal_first_name': 'Test', 'phone': 'demo'})
    assert [row['name'] for row in rows] == ['me']
    assert apply.fill(page, page.url, rows, controls, {}) == 1
    assert page.locator('input').evaluate_all('inputs => inputs.slice(1).every(e => !e.value)')


@pytest.mark.parametrize("html", [
    '<section><header><h2>References</h2></header><label>Email<input></label></section>',
    '<p id="help">Emergency contact</p><label>Email<input aria-describedby="help"></label>',
])
def test_single_field_on_a_separate_reference_page_stays_manual(page, html):
    page.set_content(html)
    assert not apply.scan(page, {'email': 'sample@example.invalid'})[0]


def test_ambiguous_or_reassigned_identity_stays_manual(page):
    page.set_content('<input aria-label="Email"><input aria-label="Email address">')
    assert not apply.scan(page, {'email': 'sample@example.invalid'})[0]
    page.set_content('<fieldset><legend>Applicant</legend><label>Email<input></label></fieldset>')
    rows, controls = apply.scan(page, {'email': 'sample@example.invalid'})
    page.locator('legend').evaluate("el => el.textContent='Professional Reference'")
    with pytest.raises(ValueError, match='section changed'):
        apply.fill(page, page.url, rows, controls, {})
    assert not page.locator('input').input_value()


def test_session_memory_across_steps_never_writes_profile_or_advances(page, tmp_path, monkeypatch):
    path = tmp_path / "profile.yaml"
    path.write_text("application_answers: {}")
    monkeypatch.setattr(apply, "PROFILE", path)
    args = SimpleNamespace(country=None, documents={}, context=None, session_answers={})
    responses = iter(["0", "Evenings", "SESSION", "FILL", "FILL", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(responses))
    for url in [ORIGIN + "/one", ORIGIN + "/two", "https://other.invalid/three"]:
        page.goto(url)
        page.set_content('<input aria-label="Preferred shift"><button onclick="window.next=true">Next</button>')
        apply.session(page, args)
        assert page.locator("input").input_value() == ("Evenings" if url.startswith(ORIGIN) else "")
        assert not page.evaluate("window.next")
    assert path.read_text() == "application_answers: {}"
    assert not list(tmp_path.rglob("*.bak"))
