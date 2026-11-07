"""Explanation for one finding: the template, or an LLM rewrite of it when enabled.

Plan 02 X5:

1. Start from the template (always correct, always available).
2. If an LLM is configured, ask it to *personalise* the template for this device, giving
   it only: device type, vendor, port, protocol, service, product, version.
   Never the hostname, never the MAC, never the IP, never raw banner/script text
   (NFR-02 and the pair's privacy decision).
3. The reply must pass every check: valid shape, grounding (no fact outside the scan or
   the template, no IP/MAC), <= 2 summary sentences, 1-5 short steps, no unexplained
   jargon. Any failure or timeout returns the template with ``source="template"``.
4. Results are cached in-process, keyed by (code, ip, port, lang, product, version).
"""

from __future__ import annotations

import json
import logging
import re
import threading
from collections import OrderedDict

from delvara.ai.grounding import Evidence, check
from delvara.ai.provider import LLMError, LLMProvider, get_provider
from delvara.catalog import CATALOG
from delvara.explain.labels import device_type_of
from delvara.explain.plain_language import jargon_violations, words
from delvara.explain.templates import device_type_label, explain_template, explanation_text
from delvara.models import Device, Explanation, Finding, Lang, Port

log = logging.getLogger(__name__)

CACHE_SIZE = 512
MAX_STEP_WORDS = 25
MAX_SUMMARY_SENTENCES = 2
LANGUAGE_NAMES = {"en": "English", "ro": "Romanian (with ș and ț, comma below)"}

SYSTEM_PROMPT = """\
You rewrite one home-network security explanation for a non-technical reader, so it fits \
the device described in the input. Rules:
- Use only the facts in the input. Do not add any number, version, name, link, CVE id, \
phone number or product that is not in the input.
- Keep the meaning of the template. Keep the steps in the same order, easiest first.
- "summary": at most 2 short sentences.
- "steps": 1 to 5 items, each starts with a verb, each at most 25 words.
- Use plain words. If you must use a technical word (for example port, firmware, \
protocol), put a plain explanation in parentheses right after it.
- Never mention an IP address, a MAC address or a hostname.
- Write in {language}.
- Reply with JSON only, no other text: {{"title": "...", "summary": "...", "steps": ["..."]}}"""

_cache: OrderedDict[tuple, Explanation] = OrderedDict()
_cache_lock = threading.Lock()
_CEDILLA = str.maketrans({"ş": "ș", "Ş": "Ș", "ţ": "ț", "Ţ": "Ț"})
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _port_of(finding: Finding, device: Device | None) -> Port | None:
    if device is None or finding.port is None:
        return None
    return next(
        (
            p
            for p in device.ports
            if p.number == finding.port and (finding.protocol in (None, p.protocol))
        ),
        None,
    )


def device_facts(finding: Finding, device: Device | None, lang: Lang) -> dict[str, object]:
    """The only device data the LLM may see (no ip, hostname, MAC, banners or scripts)."""
    port = _port_of(finding, device)
    facts: dict[str, object] = {
        "finding": finding.code.value,
        "risk_points": CATALOG[finding.code].points,
        "port": finding.port,
        "protocol": finding.protocol or (port.protocol if port else None),
    }
    if device is not None:
        facts["device_type"] = device_type_label(device_type_of(device), lang)
        facts["vendor"] = device.vendor
    if port is not None:
        facts["service"] = port.service
        facts["product"] = port.product
        facts["version"] = port.version
    return {k: v for k, v in facts.items() if v is not None}


def _evidence(facts: dict[str, object], template: Explanation) -> Evidence:
    integers = [v for k, v in facts.items() if isinstance(v, int) and k != "version"]
    texts = [str(v) for k, v in facts.items() if isinstance(v, str) and k != "version"]
    version = facts.get("version")
    return Evidence.from_values(
        integers=integers,
        versions=[str(version)] if version else [],
        codes=[str(facts["finding"])],
        texts=[*texts, explanation_text(template)],
    )


def _parse(reply: str) -> dict[str, object]:
    data = json.loads(_FENCE.sub("", reply.strip()))
    if not isinstance(data, dict):
        raise ValueError("reply is not a JSON object")
    return data


def _validated(data: dict[str, object], template: Explanation, allowed: Evidence) -> Explanation:
    title, summary, steps = data.get("title"), data.get("summary"), data.get("steps")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("missing title")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("missing summary")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 5:
        raise ValueError("steps must be a list of 1-5 items")
    if not all(isinstance(s, str) and s.strip() for s in steps):
        raise ValueError("empty step")

    title = title.strip().translate(_CEDILLA)
    summary = summary.strip().translate(_CEDILLA)
    steps = [s.strip().translate(_CEDILLA) for s in steps]

    problems = list(check(title, allowed, max_sentences=1).problems)
    problems += check(summary, allowed, max_sentences=MAX_SUMMARY_SENTENCES).problems
    for step in steps:
        problems += check(step, allowed, max_sentences=2).problems
        if len(words(step)) > MAX_STEP_WORDS:
            problems.append(f"step too long: {step!r}")
    problems += [f"jargon: {w}" for w in jargon_violations(" ".join([title, summary, *steps]))]
    if problems:
        raise ValueError("; ".join(problems))

    return template.model_copy(
        update={"title": title, "summary": summary, "steps": steps, "source": "llm"}
    )


def _personalise(
    provider: LLMProvider, finding: Finding, device: Device | None, lang: Lang
) -> Explanation:
    template = explain_template(finding.code, lang)
    facts = device_facts(finding, device, lang)
    user = json.dumps(
        {
            "template": {
                "title": template.title,
                "summary": template.summary,
                "steps": template.steps,
            },
            "device": facts,
        },
        ensure_ascii=False,
    )
    reply = provider.complete(SYSTEM_PROMPT.format(language=LANGUAGE_NAMES[lang]), user)
    return _validated(_parse(reply), template, _evidence(facts, template))


def explain(finding: Finding, device: Device | None, lang: Lang) -> Explanation:
    template = explain_template(finding.code, lang)
    provider = get_provider()
    if not provider.enabled:
        return template

    port = _port_of(finding, device)
    key = (
        finding.code.value,
        finding.ip,
        finding.port,
        lang,
        port.product if port else None,
        port.version if port else None,
    )
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]

    try:
        result = _personalise(provider, finding, device, lang)
    except LLMError as exc:
        log.info("LLM unavailable for %s: %s", finding.code.value, exc)
        return template  # not cached: a timeout or outage may be transient
    except Exception as exc:  # noqa: BLE001 - any rejected reply -> the template
        log.info("LLM explanation rejected for %s: %s", finding.code.value, exc)
        result = template  # cached, so a reply that fails the checks is not re-asked

    with _cache_lock:
        _cache[key] = result
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return result
