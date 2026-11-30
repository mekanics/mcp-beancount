"""get_prices tool — explicit market price directives with provenance."""

from __future__ import annotations

from typing import Any

from mcp_beancount.tools.query import run_bql_query

MAX_LIMIT = 200


def get_prices(
    entries: list[Any],
    options: dict[str, Any],
    commodity: str | None = None,
    base: str | None = None,
    quote: str | None = None,
    latest_only: bool = True,
    limit: int = 50,
) -> dict[str, Any]:
    """Return explicit price directives, newest first.

    Args:
        entries: Beancount entries from loader.get().
        options: Beancount options dict.
        commodity: Commodity/currency to filter by (e.g. "VT" or "USD").
        base: Alias for commodity, for base/quote pair queries.
        quote: Price currency to filter by (e.g. "USD").
        latest_only: Return only the latest mark per commodity/currency pair.
        limit: Maximum number of marks to return (capped at 200).

    Returns:
        Dict with a convenience summary and a "prices" list. Each price includes
        its date, commodity, price, currency, source filename, and source line.
    """
    if commodity is not None and base is not None and commodity != base:
        raise ValueError("commodity and base must match when both are provided")

    selected_commodity = commodity if commodity is not None else base
    effective_limit = min(max(limit, 1), MAX_LIMIT)
    conditions = ["meta['__implicit_prices__'] IS NULL"]
    if selected_commodity:
        conditions.append(f"currency = '{_quote_literal(selected_commodity)}'")
    if quote:
        conditions.append(f"amount.currency = '{_quote_literal(quote)}'")

    result = run_bql_query(
        entries,
        options,
        "SELECT date, currency AS commodity, amount.number AS price, "
        "amount.currency AS currency, meta['filename'] AS filename, "
        "meta['lineno'] AS lineno FROM prices WHERE "
        + " AND ".join(conditions)
        + " ORDER BY date DESC",
    )
    if "error" in result:
        return {
            "summary": "Price query failed",
            "prices": [],
            "error": result["error"],
        }

    prices = result["rows"]
    if latest_only:
        latest_prices = []
        seen_pairs = set()
        for price in prices:
            pair = (price["commodity"], price["currency"])
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            latest_prices.append(price)
        prices = latest_prices

    prices = prices[:effective_limit]
    summary = (
        f"Latest mark as of {prices[0]['date']}"
        if prices
        else "No explicit price directives found"
    )
    return {"summary": summary, "prices": prices}


def _quote_literal(value: str) -> str:
    """Quote a value for use as a BQL string literal."""
    return value.replace("'", "''")
