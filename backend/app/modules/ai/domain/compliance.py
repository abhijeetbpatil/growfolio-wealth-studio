"""Checks on AI-drafted content before an editor uses it: language Indian regulators treat as advice or a
promise of returns, a missing market-risk disclaimer, and Smart Picks without risks or an exit. Pure, so
every rule is unit-tested. Findings are shown to the editor; publishing stays their decision."""

import re
from typing import NamedTuple

MARKET_RISK = (
    "Mutual fund investments are subject to market risks, read all scheme related documents carefully."
)


class Finding(NamedTuple):
    code: str
    message: str
    excerpt: str | None = None
    """The words that triggered it, to find them in the draft."""


_PROMISES = [
    (re.compile(r"\b(?:guaranteed|assured|fixed|risk[- ]free)\s+(?:high\s+)?returns?\b", re.I), "promise"),
    (re.compile(r"\b(?:no|zero|without)\s+risk\b", re.I), "promise"),
    (re.compile(r"\b(?:sure[- ]shot|can(?:no|')t\s+lose|double\s+your\s+money)\b", re.I), "promise"),
    (re.compile(r"\bmulti-?baggers?\b", re.I), "hype"),
    (re.compile(r"\b(?:you\s+)?(?:must|should)\s+(?:buy|sell|invest\s+in)\b", re.I), "advice"),
    (re.compile(r"\b(?:buy|sell)\s+(?:now|today|immediately)\b", re.I), "advice"),
]
_MESSAGES = {
    "promise": "Promises returns or no risk. Regulators don't allow this; describe the range and the risk.",
    "hype": "Hype language. Describe the investment plainly.",
    "advice": "Reads as a personal instruction to buy or sell. Explain trade-offs instead.",
}
_INVESTING = re.compile(
    r"\b(?:mutual\s+funds?|sips?|equity|equities|stocks?|shares?|nifty|sensex|elss|index\s+funds?)\b", re.I
)
_HAS_DISCLAIMER = re.compile(r"subject\s+to\s+market\s+risks?", re.I)


def language(text: str) -> list[Finding]:
    return [
        Finding(f"language_{kind}", _MESSAGES[kind], m.group(0))
        for pattern, kind in _PROMISES
        for m in pattern.finditer(text)
    ]


def lint_post(text: str) -> list[Finding]:
    """A blog post: advice or promises anywhere, and the market-risk line when it discusses investing."""
    out = language(text)
    if _INVESTING.search(text) and not _HAS_DISCLAIMER.search(text):
        out.append(Finding("missing_disclaimer", f"Discusses investing without the line: “{MARKET_RISK}”"))
    return out


def lint_pick(text: str, risks: list[str], exit_plan: str) -> list[Finding]:
    """A Smart Pick: buyers must be told what can go wrong and when to get out."""
    out = language(text)
    if not [r for r in risks if r.strip()]:
        out.append(Finding("missing_risks", "Lists no risks. Say what could go wrong."))
    if not exit_plan.strip():
        out.append(Finding("missing_exit", "Has no exit plan. Say when to sell or review."))
    return out
