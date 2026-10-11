"""Calculator routing keeps only the values the person stated and the calculator accepts."""

from decimal import Decimal

from app.modules.ai.application.routing import prefill, stated_numbers
from app.modules.calculators.application.registry import CATALOGUE

CALC = {c.key: c for c in CATALOGUE}


def test_amounts_count_as_stated_however_they_are_written() -> None:
    stated = stated_numbers("Can I afford an ₹80L flat, or 1.2 crore, with 50k a month?", {"age": 40})
    for v in ("8000000", "12000000", "50000", "40"):
        assert Decimal(v).normalize() in stated, v


def test_keeps_stated_values_and_drops_the_rest() -> None:
    stated = stated_numbers("EMI on a 64 lakh loan?", {})
    kept, dropped = prefill(
        CALC["emi"],
        {"loan_amount": 6400000, "tenure_months": 240, "colour": "blue"},
        stated,
    )
    assert kept == {"loan_amount": "6400000"}
    assert len(dropped) == 2
    assert any("240" in d for d in dropped) and any("colour" in d for d in dropped)


def test_profile_values_count_as_stated() -> None:
    kept, dropped = prefill(
        CALC["retirement"],
        {"monthly_expenses": "120000"},
        stated_numbers("When can I retire?", {"x": Decimal(120000)}),
    )
    assert (kept, dropped) == ({"monthly_expenses": "120000"}, [])


def test_values_the_calculator_rejects_are_dropped() -> None:
    kept, dropped = prefill(
        CALC["compound-interest"],
        {"compounding": "hourly", "principal": 50000},
        stated_numbers("50000 at 8%", {}),
    )
    assert kept == {"principal": "50000"}
    assert len(dropped) == 1 and "hourly" in dropped[0]


def test_choices_and_switches_need_no_number() -> None:
    kept, dropped = prefill(CALC["epf"], {"eps_member": False}, set())
    assert (kept, dropped) == ({"eps_member": False}, [])


def test_a_cross_field_rule_drops_all_rather_than_guess() -> None:
    # Retiring before your current age breaks a rule across two fields, not one field's own limits.
    kept, dropped = prefill(
        CALC["retirement"], {"current_age": 50, "retirement_age": 45}, stated_numbers("50 45", {})
    )
    assert kept == {} and len(dropped) == 2
