"""NFR-06: AI text may not mention anything that is not in the scan.

``check(text, allowed)`` pulls every fact-like token out of an LLM reply and rejects the
reply if one of them is not in ``allowed`` (built from the scan and the template text):

* integers, version numbers (``8.0.36``), catalog codes, ``CVE-…`` ids and phone-like
  numbers must appear in the evidence;
* IPv4 and MAC addresses are **always** rejected: the user never sees them, and the LLM
  was never given any (the pair's privacy decision);
* a reply longer than ``max_sentences`` sentences is rejected.

The template text is part of the evidence, so a reply that only rewords the template
always passes (no false positives on our own text).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from delvara.catalog import CATALOG, MAX_SCORE
from delvara.explain.plain_language import sentences
from delvara.models import AnalysisResult, FindingCode

MAX_SENTENCES = 3

_IPV4 = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")
_MAC = re.compile(r"\b[0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-fXx]{2}){5}\b")
_CVE = re.compile(r"\bCVE-\d{4}-\d{4,}\b", re.IGNORECASE)
_PHONE = re.compile(r"\+?\d[\d \t-]{7,}\d")
_VERSION = re.compile(r"\d+(?:\.\d+)+")
_INTEGER = re.compile(r"\d+")
_CODE = re.compile(r"\b[A-Z]+(?:_[A-Z]+)+\b")
_CODES = frozenset(code.value for code in FindingCode)


@dataclass(frozen=True)
class Facts:
    """Fact-like tokens found in a piece of text."""

    ips: tuple[str, ...] = ()
    macs: tuple[str, ...] = ()
    cves: frozenset[str] = frozenset()
    phones: frozenset[str] = frozenset()
    versions: frozenset[str] = frozenset()
    integers: frozenset[int] = frozenset()
    codes: frozenset[str] = frozenset()


def _blank(text: str, pattern: re.Pattern[str], found: list[str]) -> str:
    def repl(match: re.Match[str]) -> str:
        found.append(match.group(0))
        return " "

    return pattern.sub(repl, text)


def extract(text: str) -> Facts:
    ips: list[str] = []
    macs: list[str] = []
    cves: list[str] = []
    phones: list[str] = []
    versions: list[str] = []
    rest = _blank(text, _MAC, macs)
    rest = _blank(rest, _IPV4, ips)
    rest = _blank(rest, _CVE, cves)
    rest = _blank(rest, _PHONE, phones)
    rest = _blank(rest, _VERSION, versions)
    return Facts(
        ips=tuple(ips),
        macs=tuple(macs),
        cves=frozenset(c.upper() for c in cves),
        phones=frozenset(re.sub(r"\D", "", p) for p in phones),
        versions=frozenset(versions),
        integers=frozenset(int(n) for n in _INTEGER.findall(rest)),
        codes=frozenset(c for c in _CODE.findall(text) if c in _CODES),
    )


@dataclass(frozen=True)
class Evidence:
    """What a reply is allowed to mention."""

    integers: frozenset[int] = frozenset()
    versions: frozenset[str] = frozenset()
    codes: frozenset[str] = frozenset()
    cves: frozenset[str] = frozenset()
    phones: frozenset[str] = frozenset()

    @classmethod
    def from_texts(cls, *texts: str) -> Evidence:
        """Everything fact-like in ``texts`` is allowed (template text, labels, ...)."""
        facts = [extract(t) for t in texts if t]
        return cls(
            integers=frozenset().union(*(f.integers for f in facts)),
            versions=frozenset().union(*(f.versions for f in facts)),
            codes=frozenset().union(*(f.codes for f in facts)),
            cves=frozenset().union(*(f.cves for f in facts)),
            phones=frozenset().union(*(f.phones for f in facts)),
        )

    @classmethod
    def from_values(
        cls,
        integers: Iterable[int] = (),
        versions: Iterable[str] = (),
        codes: Iterable[str] = (),
        texts: Iterable[str] = (),
    ) -> Evidence:
        """Numbers and codes from the scan, plus the fact-like tokens of ``texts``.

        Version strings are split the same way a reply is (``8.4p1 Debian 5+deb11u3`` ->
        ``8.4``, ``5``, ``11``, ``3``), so a reply quoting them matches.
        """
        version_texts = [v for v in versions if v]
        return cls(integers=frozenset(integers), codes=frozenset(str(c) for c in codes)).merge(
            cls.from_texts(*version_texts, *texts)
        )

    def merge(self, other: Evidence) -> Evidence:
        return Evidence(
            integers=self.integers | other.integers,
            versions=self.versions | other.versions,
            codes=self.codes | other.codes,
            cves=self.cves | other.cves,
            phones=self.phones | other.phones,
        )


def evidence_from_result(result: AnalysisResult, *texts: str) -> Evidence:
    """Allowed facts for a whole scan: ports, versions, codes, points, score, counts.

    No IPs, no MACs, no hostnames: they are never allowed in a reply.
    """
    open_ports = [p for d in result.devices for p in d.ports if p.is_open]
    integers: set[int] = {MAX_SCORE, len(result.devices), len(result.findings), len(open_ports)}
    if result.score is not None:
        integers.add(result.score)
    integers.update(p.number for d in result.devices for p in d.ports)
    integers.update(f.port for f in result.findings if f.port is not None)
    integers.update(CATALOG[f.code].points for f in result.findings)
    per_device: dict[str, int] = {}
    for f in result.findings:
        per_device[f.ip] = per_device.get(f.ip, 0) + CATALOG[f.code].points
    integers.update(per_device.values())
    integers.update(range(1, len(result.devices) + 1))  # "2 devices", "[D3]"
    versions = [p.version for d in result.devices for p in d.ports if p.version]
    products = [p.product for d in result.devices for p in d.ports if p.product]
    return Evidence.from_values(
        integers=integers,
        versions=versions,
        codes=[f.code.value for f in result.findings],
        texts=[*products, *texts],
    )


@dataclass(frozen=True)
class GroundingResult:
    ok: bool
    problems: list[str] = field(default_factory=list)


def check(text: str, allowed: Evidence, *, max_sentences: int = MAX_SENTENCES) -> GroundingResult:
    facts = extract(text)
    problems: list[str] = []
    problems += [f"IP address not allowed: {ip}" for ip in facts.ips]
    problems += [f"MAC address not allowed: {mac}" for mac in facts.macs]
    problems += [f"unknown CVE: {c}" for c in sorted(facts.cves - allowed.cves)]
    problems += [f"phone-like number: {p}" for p in sorted(facts.phones - allowed.phones)]
    problems += [f"unknown version: {v}" for v in sorted(facts.versions - allowed.versions)]
    problems += [f"unknown number: {n}" for n in sorted(facts.integers - allowed.integers)]
    problems += [f"unknown finding code: {c}" for c in sorted(facts.codes - allowed.codes)]
    count = len(sentences(text))
    if count > max_sentences:
        problems.append(f"too long: {count} sentences (max {max_sentences})")
    return GroundingResult(ok=not problems, problems=problems)
