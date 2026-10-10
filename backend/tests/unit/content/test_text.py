from app.modules.content.domain.text import SLUG_MAX, reading_minutes, slugify


def test_slugify_makes_plain_web_addresses() -> None:
    assert slugify("  SIP vs. Lumpsum: Which wins in 2026? ") == "sip-vs-lumpsum-which-wins-in-2026"
    assert slugify("Café — ₹500/month") == "cafe-500-month"
    assert slugify("₹ ₹ ₹") == ""


def test_slugify_trims_long_titles_without_a_trailing_hyphen() -> None:
    slug = slugify("word " * 100)
    assert len(slug) <= SLUG_MAX
    assert not slug.endswith("-")


def test_reading_minutes_rounds_up_and_never_says_zero() -> None:
    assert reading_minutes("") == 1
    assert reading_minutes("word " * 200) == 1
    assert reading_minutes("word " * 201) == 2
