"""Plan 02 §1: template text rules, checked by tests, not by taste."""

from __future__ import annotations

import pytest

from delvara.explain.plain_language import jargon_violations, sentences, words
from delvara.explain.templates import (
    explain_template,
    explanation_text,
    generic,
    load,
)
from delvara.models import DeviceType, FindingCode

LANGS = ["en"]
CODES = list(FindingCode)

# First word of every step must be one of these imperative verbs (plan 02 §1: "each starts
# with a verb"). Add to the list when a new step needs a new verb.
STEP_VERBS = {
    "en": set(
        "ask block change check choose find give install keep look make move open protect"
        " remove replace set share turn unplug update use".split()
    ),
}

MAX_STEP_WORDS = 25


def _cases():
    return [(code, lang) for lang in LANGS for code in CODES]


def test_every_code_has_a_template_in_every_language():
    for lang in LANGS:
        assert set(load(lang)["findings"]) == {c.value for c in CODES}, lang


def test_every_device_type_has_a_label():
    for lang in LANGS:
        assert set(load(lang)["device_types"]) == {t.value for t in DeviceType}, lang


@pytest.mark.parametrize(("code", "lang"), _cases())
def test_summary_has_at_most_two_sentences(code, lang):
    summary = explain_template(code, lang).summary
    assert 1 <= len(sentences(summary)) <= 2, summary


@pytest.mark.parametrize(("code", "lang"), _cases())
def test_steps_are_one_to_five_short_imperatives(code, lang):
    steps = explain_template(code, lang).steps
    assert 1 <= len(steps) <= 5
    for step in steps:
        step_words = words(step)
        assert len(step_words) <= MAX_STEP_WORDS, step
        assert step_words[0].lower() in STEP_VERBS[lang], f"does not start with a verb: {step}"


@pytest.mark.parametrize(("code", "lang"), _cases())
def test_no_unexplained_jargon(code, lang):
    text = explanation_text(explain_template(code, lang))
    assert jargon_violations(text) == [], text


@pytest.mark.parametrize(("code", "lang"), _cases())
def test_every_code_has_a_reference(code, lang):
    refs = explain_template(code, lang).references
    assert refs, code
    for ref in refs:
        if ref.framework == "OWASP-IoT":
            assert ref.id in {f"I{n}" for n in range(1, 11)}, ref


@pytest.mark.parametrize(("code", "lang"), _cases())
def test_template_source_is_template(code, lang):
    explanation = explain_template(code, lang)
    assert explanation.source == "template"
    assert explanation.code == code and explanation.lang == lang


@pytest.mark.parametrize("lang", LANGS)
def test_generic_strings_are_plain(lang):
    for key, text in load(lang)["generic"].items():
        assert jargon_violations(text) == [], key


def test_generic_fills_placeholders():
    assert generic("no_findings", "en") == "No problems were found."


def test_reading_level_en():
    """EN Flesch-Kincaid grade <= 7 (plan 02 §1). Runs once textstat is a dev dependency."""
    textstat = pytest.importorskip("textstat")
    for code in CODES:
        explanation = explain_template(code, "en")
        text = " ".join([explanation.summary, *explanation.steps])
        assert textstat.flesch_kincaid_grade(text) <= 7, code


# --------------------------------------------------------------------------- the checker


@pytest.mark.parametrize(
    ("text", "bad"),
    [
        ("Update the firmware (built-in software).", []),
        ("Update the firmware.", ["firmware"]),
        ("Close port 23.", ["port"]),
        ("Close the ports.", ["ports"]),
        ("Port (a numbered door) 9100 is open. That port is old.", []),
        ("Închide portul (ușa din rețea) 23.", []),
        ("Închide portul 23.", ["portul"]),
        ("The SSL/TLS setting.", ["SSL", "TLS"]),
        ("This is important and it supports reports.", []),
        ("Use port (9100).", ["port"]),  # a gloss needs words, not just a number
    ],
)
def test_jargon_checker(text, bad):
    assert jargon_violations(text) == bad


def test_sentence_splitter():
    assert sentences("One. Two! Three?") == ["One", "Two", "Three"]
    assert sentences("Only one") == ["Only one"]
