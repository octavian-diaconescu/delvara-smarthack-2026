"""FR-07/FR-08: RO/EN templates per finding code (<= 2 sentences, 1-5 steps).

Text lives in ``templates/{en,ro}.json``:

* ``findings``: one object per catalog code, ``{title, summary, steps[], references[]}``
* ``device_types``: device type -> label shown to the user
* ``generic``: other user-facing strings (e.g. "the scan cannot answer this")
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from delvara.models import DeviceType, Explanation, FindingCode, Lang, Reference

TEMPLATE_DIR = Path(__file__).with_name("templates")
LANGS: tuple[Lang, ...] = ("en", "ro")


@cache
def load(lang: Lang) -> dict[str, Any]:
    """The parsed template file for ``lang`` (read once per process)."""
    if lang not in LANGS:
        raise ValueError(f"unsupported language: {lang!r}")
    return json.loads((TEMPLATE_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def explain_template(code: FindingCode, lang: Lang) -> Explanation:
    entry = load(lang)["findings"][FindingCode(code).value]
    return Explanation(
        code=FindingCode(code),
        lang=lang,
        title=entry["title"],
        summary=entry["summary"],
        steps=list(entry["steps"]),
        references=[Reference(**ref) for ref in entry["references"]],
        source="template",
    )


def device_type_label(device_type: DeviceType, lang: Lang) -> str:
    return load(lang)["device_types"][DeviceType(device_type).value]


def generic(key: str, lang: Lang, **values: object) -> str:
    """A ``generic`` string, with ``{placeholders}`` filled from ``values``."""
    text: str = load(lang)["generic"][key]
    return text.format(**values) if values else text


def explanation_text(explanation: Explanation) -> str:
    """Title, summary and steps in reading order: the unit the plain-language checks use."""
    return " ".join([explanation.title, explanation.summary, *explanation.steps])
