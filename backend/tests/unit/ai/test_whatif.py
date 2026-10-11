"""What-if applies only changes the person stated, and Python does the arithmetic."""

from datetime import date
from decimal import Decimal

from app.modules.ai.application.routing import stated_numbers
from app.modules.ai.domain.explain import Driver
from app.modules.ai.domain.whatif import Change, Field, apply, compare, plus_years

FIELDS = {
    f.name: f
    for f in (
        Field("monthly_contribution", "Monthly contribution", "inr"),
        Field("target_date", "Target date", "date"),
        Field("target_age", "Your age at the target date", "years"),
        Field("metro", "Metro", "bool"),
        Field("compounding", "Compounding", "choice", ("monthly", "yearly")),
    )
}
BASE = {
    "monthly_contribution": Decimal("25000"),
    "target_date": "2041-06-01",
    "target_age": Decimal(55),
    "metro": False,
    "compounding": "yearly",
}


def test_stated_values_are_set_and_added_by_python() -> None:
    stated = stated_numbers("What if I retire at 57 and put in 5k more a month?", {})
    changed, dropped = apply(
        BASE,
        [Change("target_age", "57"), Change("monthly_contribution", "5000", "add")],
        FIELDS,
        stated,
    )
    assert changed == {"target_age": Decimal(57), "monthly_contribution": Decimal(30000)}
    assert dropped == []


def test_values_not_in_the_question_are_dropped() -> None:
    # The model worked out 30000 itself: the person only said "5k more".
    changed, dropped = apply(
        BASE, [Change("monthly_contribution", "30000")], FIELDS, stated_numbers("5k more a month", {})
    )
    assert changed == {}
    assert dropped == ["Monthly contribution: 30000 isn't in your question"]


def test_a_reduction_is_stated_as_its_size() -> None:
    changed, _ = apply(
        BASE, [Change("monthly_contribution", "-5000", "add")], FIELDS, stated_numbers("5k less", {})
    )
    assert changed == {"monthly_contribution": Decimal(20000)}


def test_dates_move_by_whole_stated_years_or_take_a_stated_year() -> None:
    stated = stated_numbers("two years later, or in 2045", {})
    assert apply(BASE, [Change("target_date", "2", "add")], FIELDS, stated)[0] == {
        "target_date": "2043-06-01"
    }
    assert apply(BASE, [Change("target_date", "2045-01-01")], FIELDS, stated)[0] == {
        "target_date": "2045-01-01"
    }
    _, dropped = apply(BASE, [Change("target_date", "2050-01-01")], FIELDS, stated)
    assert dropped == ["Target date: 2050 isn't in your question"]
    assert plus_years(date(2028, 2, 29), 1) == date(2029, 2, 28)


def test_unknown_fields_bad_values_repeats_and_no_ops() -> None:
    stated = stated_numbers("25000 a month, monthly compounding", {})
    changed, dropped = apply(
        BASE,
        [
            Change("salary", "25000"),
            Change("metro", "maybe"),
            Change("compounding", "hourly"),
            Change("compounding", "monthly"),
            Change("compounding", "yearly"),
            Change("monthly_contribution", "25000"),  # what it is already: not a change
        ],
        FIELDS,
        stated,
    )
    assert changed == {"compounding": "monthly"}
    assert dropped == [
        "“salary” can't be changed here",
        "Metro: “maybe” isn't yes or no",
        "Compounding: “hourly” isn't one of monthly, yearly",
        "Compounding was changed twice; the first one is used",
    ]
    assert apply(BASE, [Change("metro", "yes")], FIELDS, set())[0] == {"metro": True}


def test_compare_gives_the_change_for_figures_only() -> None:
    before = [
        Driver("Shortfall", Decimal(900)),
        Driver("Status", "behind", "text"),
        Driver("Months", Decimal(5)),
    ]
    after = [
        Driver("Shortfall", Decimal(400)),
        Driver("Status", "on track", "text"),
        Driver("Months", Decimal(5)),
    ]
    assert [(c.label, c.change) for c in compare(before, after)] == [
        ("Shortfall", Decimal(-500)),
        ("Status", None),
        ("Months", None),
    ]
