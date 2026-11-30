"""Tests for the explicit-price get_prices tool."""

from __future__ import annotations

import pytest

from mcp_beancount.loader import BeancountLoader
from mcp_beancount.tools.prices import get_prices


@pytest.fixture()
def price_entries(tmp_path):
    """Load explicit marks in an include plus a later implicit trade price."""
    included_file = tmp_path / "prices.beancount"
    included_file.write_text(
        "2024-01-15 price EXAMPLE 10 USD\n"
        "2024-02-15 price EXAMPLE 11 USD\n"
        "2024-02-14 price EXAMPLE 0.91 EUR\n"
        "2024-01-10 price OTHER 20 USD\n"
    )
    ledger_file = tmp_path / "ledger.beancount"
    ledger_file.write_text(
        'option "operating_currency" "USD"\n'
        'plugin "beancount.plugins.implicit_prices"\n'
        'include "prices.beancount"\n\n'
        "2024-01-01 open Assets:Broker EXAMPLE\n"
        "2024-01-01 open Assets:Cash USD\n\n"
        '2024-03-01 * "Synthetic trade"\n'
        "  Assets:Broker  2 EXAMPLE {12 USD}\n"
        "  Assets:Cash  -24 USD\n"
    )
    entries, errors, options = BeancountLoader(str(ledger_file)).get()
    assert not errors
    return entries, options, included_file


def test_latest_only_is_default_and_excludes_implicit_prices(price_entries):
    """The default returns the latest explicit mark, not a later trade cost."""
    entries, options, included_file = price_entries

    result = get_prices(entries, options, commodity="EXAMPLE", quote="USD")

    assert result == {
        "summary": "Latest mark as of 2024-02-15",
        "prices": [
            {
                "date": "2024-02-15",
                "commodity": "EXAMPLE",
                "price": "11",
                "currency": "USD",
                "filename": str(included_file),
                "lineno": 2,
            }
        ],
    }


def test_latest_only_false_returns_newest_first_full_series(price_entries):
    """Opting out of latest-only returns all explicit marks newest first."""
    entries, options, included_file = price_entries

    result = get_prices(
        entries,
        options,
        commodity="EXAMPLE",
        quote="USD",
        latest_only=False,
    )

    assert [row["date"] for row in result["prices"]] == ["2024-02-15", "2024-01-15"]
    assert [row["price"] for row in result["prices"]] == ["11", "10"]
    assert all(row["filename"] == str(included_file) for row in result["prices"])
    assert result["summary"] == "Latest mark as of 2024-02-15"


def test_latest_only_applies_per_commodity_currency_pair(price_entries):
    """An unfiltered latest request keeps the latest mark for every pair."""
    entries, options, _included_file = price_entries

    result = get_prices(entries, options)

    assert [(row["commodity"], row["currency"], row["date"]) for row in result["prices"]] == [
        ("EXAMPLE", "USD", "2024-02-15"),
        ("EXAMPLE", "EUR", "2024-02-14"),
        ("OTHER", "USD", "2024-01-10"),
    ]


def test_base_alias_and_multi_currency_filtering(price_entries):
    """Base is an alias for commodity and quote selects the price currency."""
    entries, options, _included_file = price_entries

    all_quotes = get_prices(entries, options, base="EXAMPLE", latest_only=False)
    euros = get_prices(entries, options, base="EXAMPLE", quote="EUR")

    assert len(all_quotes["prices"]) == 3
    assert {row["currency"] for row in all_quotes["prices"]} == {"USD", "EUR"}
    assert [(row["price"], row["currency"]) for row in euros["prices"]] == [("0.91", "EUR")]


def test_limit_returns_n_most_recent(price_entries):
    """Limit is applied after newest-first ordering and latest-pair selection."""
    entries, options, _included_file = price_entries

    limited_series = get_prices(
        entries,
        options,
        commodity="EXAMPLE",
        quote="USD",
        latest_only=False,
        limit=1,
    )
    limited_pairs = get_prices(entries, options, limit=2)

    assert [row["date"] for row in limited_series["prices"]] == ["2024-02-15"]
    assert len(limited_pairs["prices"]) == 2


def test_no_matching_explicit_prices(price_entries):
    """Unknown commodities return an empty result with a useful summary."""
    entries, options, _included_file = price_entries

    result = get_prices(entries, options, commodity="MISSING")

    assert result == {"summary": "No explicit price directives found", "prices": []}
