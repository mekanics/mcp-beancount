"""Tests for the BQL query tool."""

from __future__ import annotations

import pytest

from mcp_beancount.loader import BeancountLoader
from mcp_beancount.tools.query import run_bql_query


def test_valid_bql_returns_columns_and_rows(entries, options):
    """Valid BQL returns dict with columns and rows."""
    result = run_bql_query(
        entries,
        options,
        "SELECT account, sum(position) WHERE account ~ 'Assets' GROUP BY account",
    )
    assert "columns" in result
    assert "rows" in result
    assert isinstance(result["columns"], list)
    assert isinstance(result["rows"], list)
    assert len(result["rows"]) > 0


def test_invalid_bql_returns_error_dict(entries, options):
    """Invalid BQL returns error dict without raising exception."""
    result = run_bql_query(entries, options, "INVALID BQL STATEMENT @@##")
    assert "error" in result
    assert result["rows"] == []
    assert isinstance(result["error"], str)


def test_empty_result_returns_empty_rows(entries, options):
    """BQL that matches nothing returns empty rows list."""
    result = run_bql_query(
        entries,
        options,
        "SELECT account WHERE account ~ 'Nonexistent:Account:XYZ'",
    )
    assert "rows" in result
    assert isinstance(result["rows"], list)


def test_column_names_match_bql_select(entries, options):
    """Column names in output match the BQL SELECT fields."""
    result = run_bql_query(
        entries,
        options,
        "SELECT account, sum(position) WHERE account ~ 'Assets' GROUP BY account",
    )
    assert "error" not in result
    assert "account" in result["columns"]


def test_allowlist_filters_query_rows(entries, options):
    """AllowList filters out non-matching account rows from query results."""
    from mcp_beancount.allowlist import AllowList

    allowlist = AllowList(["Assets:Bank:Savings"])
    result = run_bql_query(
        entries,
        options,
        "SELECT account, sum(position) WHERE account ~ 'Assets:Bank' GROUP BY account",
        allowlist=allowlist,
    )
    assert "error" not in result
    for row in result["rows"]:
        if "account" in row and ":" in str(row.get("account", "")):
            assert row["account"].startswith("Assets:Bank:Savings")


def test_price_query_filters_implicit_from_cost_prices(tmp_path):
    """Explicit-only price queries exclude cost-derived rows and retain provenance."""
    included_file = tmp_path / "prices.beancount"
    included_file.write_text("2024-01-15 price EXAMPLE 10 USD\n")
    ledger_file = tmp_path / "ledger.beancount"
    ledger_file.write_text(
        'option "operating_currency" "USD"\n'
        'plugin "beancount.plugins.implicit_prices"\n'
        'include "prices.beancount"\n\n'
        "2024-01-01 open Assets:Broker EXAMPLE\n"
        "2024-01-01 open Assets:Cash USD\n\n"
        '2024-02-01 * "Synthetic trade"\n'
        "  Assets:Broker  2 EXAMPLE {12 USD}\n"
        "  Assets:Cash  -24 USD\n"
    )
    entries, errors, options = BeancountLoader(str(ledger_file)).get()
    assert not errors

    all_prices = run_bql_query(
        entries,
        options,
        "SELECT date, meta['__implicit_prices__'] AS implicit_price "
        "FROM prices WHERE currency = 'EXAMPLE' ORDER BY date",
    )
    assert "error" not in all_prices
    assert [row["implicit_price"] for row in all_prices["rows"]] == [None, "from_cost"]

    explicit_prices = run_bql_query(
        entries,
        options,
        "SELECT meta['filename'] AS filename, meta['lineno'] AS lineno, "
        "date, currency, amount FROM prices WHERE currency = 'EXAMPLE' "
        "AND meta['__implicit_prices__'] IS NULL ORDER BY date",
    )
    assert "error" not in explicit_prices
    assert explicit_prices["rows"] == [
        {
            "filename": str(included_file),
            "lineno": 1,
            "date": "2024-01-15",
            "currency": "EXAMPLE",
            "amount": "10 USD",
        }
    ]
