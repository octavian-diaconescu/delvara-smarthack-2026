"""Plan 02 §1: template text rules, checked by tests, not by taste."""

from __future__ import annotations

import re

import pytest

from delvara.explain.plain_language import jargon_violations, lix, sentences, words
from delvara.explain.templates import (
    explain_template,
    explanation_text,
    generic,
    load,
)
from delvara.models import DeviceType, FindingCode

LANGS = ["en", "ro"]
CODES = list(FindingCode)

# First word of every step must be one of these imperative verbs (plan 02 §1: "each starts
# with a verb"). Add to the list when a new step needs a new verb.
STEP_VERBS = {
    "en": set(
        "ask block change check choose find give install keep look make move open protect"
        " remove replace set share turn unplug update use".split()
    ),
    "ro": set(
        "activează actualizează alege află deschide folosește instalează înlocuiește oprește"
        " partajează păstrează pornește pune schimbă scoate-l setează uită-te verifică".split()
    ),
}

# Romanian readability, automated part (plan 02 §1 says RO is checked by hand; the pair
# asked for an automated guard too). LIX needs no syllable rules, so it works for Romanian.
# Romanian words are longer than English ones, so the bar sits higher than the EN scores
# (EN templates measure 27-43): 50 is the top of the "average text" band.
RO_MAX_LIX = 50
MAX_SENTENCE_WORDS = 25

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


def test_languages_have_identical_keys():
    """Template drift guard (plan 02 §6): same keys, same number of steps, same references."""
    en, ro = load("en"), load("ro")
    assert set(en) == set(ro)
    assert set(en["generic"]) == set(ro["generic"])
    for code in CODES:
        en_entry, ro_entry = en["findings"][code.value], ro["findings"][code.value]
        assert set(en_entry) == set(ro_entry), code
        assert len(en_entry["steps"]) == len(ro_entry["steps"]), code
        assert [r["id"] for r in en_entry["references"]] == [
            r["id"] for r in ro_entry["references"]
        ], code


@pytest.mark.parametrize("code", CODES)
def test_reading_level_ro(code):
    explanation = explain_template(code, "ro")
    text = " ".join([explanation.summary, *explanation.steps])
    assert lix(text) <= RO_MAX_LIX, f"{code}: LIX {lix(text):.1f}"


@pytest.mark.parametrize(("code", "lang"), _cases())
def test_sentences_are_short(code, lang):
    for sentence in sentences(explain_template(code, lang).summary):
        assert len(words(sentence)) <= MAX_SENTENCE_WORDS, sentence


# ş ţ (cedilla, U+015F/U+0163) look like ș ț (comma, U+0219/U+021B) but are wrong in
# Romanian; "sh"/"tz" are the no-diacritics spellings (e.g. "rețea" written "retzea").
_CEDILLA = re.compile("[\u015e\u015f\u0162\u0163]")
_ASCII_SPELLING = re.compile(r"\b[a-zăâîșț]*(sh|tz)[a-zăâîșț]*\b")


def _ro_strings():
    data = load("ro")
    yield from data["device_types"].values()
    yield from data["generic"].values()
    for entry in data["findings"].values():
        yield entry["title"]
        yield entry["summary"]
        yield from entry["steps"]


def test_romanian_diacritics():
    for text in _ro_strings():
        assert not _CEDILLA.search(text), f"cedilla instead of comma: {text}"
        # lowercase only: acronyms such as SSH or SFTP are fine
        assert not _ASCII_SPELLING.search(text), f"sh/tz spelling: {text}"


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
        ("Actualizează firmware-ul (programul intern).", []),
        ("Actualizează firmware-ul.", ["firmware-ul"]),
        ("The SSL/TLS setting.", ["SSL", "TLS"]),
        ("This is important and it supports reports.", []),
        ("Use port (9100).", ["port"]),  # a gloss needs words, not just a number
    ],
)
def test_jargon_checker(text, bad):
    assert jargon_violations(text) == bad


def test_lix():
    assert lix("") == 0.0
    # 4 words, 1 sentence, 0 long words -> 4.0
    assert lix("The cat sat down.") == 4.0
    # 2 words, 1 sentence, 1 long word (> 6 letters) -> 2 + 50
    assert lix("Update everything.") == 52.0


def test_sentence_splitter():
    assert sentences("One. Two! Three?") == ["One", "Two", "Three"]
    assert sentences("Only one") == ["Only one"]
