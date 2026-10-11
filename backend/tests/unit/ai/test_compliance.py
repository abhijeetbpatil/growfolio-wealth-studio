from datetime import date

from app.modules.ai.application.assist import _valid_filters, change
from app.modules.ai.domain.compliance import MARKET_RISK, lint_pick, lint_post
from app.modules.ai.schemas.admin import AuditQueryDraft


def _codes(findings: list) -> list[str]:  # type: ignore[type-arg]
    return [f.code for f in findings]


def test_promises_hype_and_advice_are_flagged_with_the_words() -> None:
    text = (
        "Guaranteed returns with zero risk! This multibagger is a sure-shot. "
        "You should buy it today. Buy now."
    )
    found = lint_post(text)
    assert _codes(found) == [
        "language_promise",
        "language_promise",
        "language_promise",
        "language_hype",
        "language_advice",
        "language_advice",
    ]
    assert found[0].excerpt == "Guaranteed returns"
    assert lint_post("Fixed deposits pay a fixed rate; returns depend on the bank.") == []


def test_posts_about_investing_need_the_market_risk_line() -> None:
    assert _codes(lint_post("Start a SIP in an index fund.")) == ["missing_disclaimer"]
    assert lint_post(f"Start a SIP in an index fund.\n\n{MARKET_RISK}") == []
    assert lint_post("How to build an emergency fund in a savings account.") == []


def test_picks_need_risks_and_an_exit() -> None:
    assert _codes(lint_pick("A gold ETF.", [" "], "")) == ["missing_risks", "missing_exit"]
    assert lint_pick("A gold ETF.", ["Gold can fall for years."], "Review yearly.") == []


def test_period_comparison_is_computed_not_guessed() -> None:
    kpis = ("revenue", "orders", "customers", "items_sold", "average_order", "coupon_discounts")
    a = dict.fromkeys(kpis, "0") | {"revenue": "200.00", "orders": 4}
    b = dict.fromkeys(kpis, "0") | {"revenue": "250.00", "orders": 3}
    c = change(a, b)
    assert c["revenue"] == {"first": "200.00", "second": "250.00", "change": "50.00", "change_pct": "25.0"}
    assert (c["orders"]["change"], c["orders"]["change_pct"]) == ("-1", "-25.0")
    assert c["customers"]["change_pct"] is None  # no base to compare against


def test_audit_filters_keep_only_what_can_match() -> None:
    known = ["auth.login", "wallet.credit", "wallet.debit"]

    def draft(**kw: object) -> AuditQueryDraft:
        return AuditQueryDraft.model_validate({"explanation": "x"} | kw)

    f, dropped = _valid_filters(draft(action="wallet.", actor="[email]"), known, ["a@example.com"])
    assert (f.action, f.actor, dropped) == ("wallet.", "a@example.com", [])
    f, dropped = _valid_filters(draft(action="tax.", actor="[PAN]"), known, [])
    assert (f.action, f.actor, len(dropped)) == (None, None, 2)
    f, _ = _valid_filters(draft(action="auth.login", actor="[email]"), known, [])
    assert (f.action, f.actor) == ("auth.login", None)

    f, dropped = _valid_filters(draft(start="2026-05-01", end="2026-04-01"), known, [])
    assert (f.start, f.end, len(dropped)) == (None, None, 1)
    f, dropped = _valid_filters(draft(start="2024-01-01", end="2026-01-01"), known, [])
    assert (f.start, f.end, len(dropped)) == (None, date(2026, 1, 1), 1)
