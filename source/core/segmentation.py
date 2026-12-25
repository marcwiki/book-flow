"""OmegaT-style (SRX) rule-based sentence segmentation for Book-Flow."""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class SegmentationRule:
    before: re.Pattern[str]
    after: re.Pattern[str]
    is_break: bool

    @classmethod
    def from_dict(cls, data: dict) -> SegmentationRule:
        return cls(
            before=re.compile(data["before"] + "$"),
            after=re.compile("^" + data["after"]),
            is_break=bool(data.get("break", True)),
        )


def _find_protected_spans(text: str) -> list[tuple[int, int]]:
    """Finds areas (`...` and $...$) where segmentation must never occur."""
    spans: list[tuple[int, int]] = []
    for pattern in (r"`[^`]+`", r"\$[^$]+\$"):
        for match in re.finditer(pattern, text):
            spans.append((match.start(), match.end()))
    return spans


def segment_text(text: str, rules: list[SegmentationRule]) -> list[str]:
    """
    Parse a paragraph according to OmegaT's logic (first-match-wins with break/exception rules).
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        return []

    protected = _find_protected_spans(cleaned)
    segments: list[str] = []
    last_cut = 0

    for ws_match in re.finditer(r"\s+", cleaned):
        pos = ws_match.start()

        # Never separate within inline code or formulas
        if any(start < pos < end for start, end in protected):
            continue

        prefix = cleaned[last_cut:pos]
        suffix = cleaned[pos:]

        for rule in rules:
            if rule.before.search(prefix) and rule.after.search(suffix):
                if rule.is_break:
                    seg = prefix.strip()
                    if seg:
                        segments.append(seg)
                    last_cut = ws_match.end()
                # The first matching rule wins (regardless of whether break=True or break=False)
                break

    tail = cleaned[last_cut:].strip()
    if tail:
        segments.append(tail)

    return segments

DEFAULT_SEGMENTATION_RULES: list[SegmentationRule] = [
    SegmentationRule.from_dict(
        {"before": r"(?:z\.\s*B|d\.\s*h|u\.\s*a|bzw|vgl|etc|ca|Nr|Abb|Kap|S|e\.g|i\.e)\.", "after": r"\s+", "break": False}
    ),
    SegmentationRule.from_dict(
        {"before": r'[.!?]+["»”)]*', "after": r'\s+(?=[A-ZÄÖÜ0-9«„"(])', "break": True}
    ),
]
