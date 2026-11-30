# Changelog

All notable changes to mcp-beancount are documented here.

## [Unreleased]

## [0.5.0] — 2026-11-30

### Added

- **`get_prices` tool** — query explicit Beancount `price` directives with optional
  commodity/pair filters, newest-first results, history, limits, and source provenance.
- Documented the distinction between explicit market marks and transaction-derived
  implicit prices, including when to use `get_prices` versus `query`.

## [0.4.0] — 2026-03-29

### Fixed

- **Multi-hop currency conversion** — positions priced via an intermediate currency
  (e.g. VT→USD→CHF) are now correctly converted to the base currency instead of
  landing in `skipped_positions`. Implements a `convert_chain()` helper in `utils.py`
  that discovers intermediaries from the price map and chains up to 3 hops.
  Resolves issue #21. Applies to both `get_net_worth` and `get_income_statement`.

## [0.3.0] — 2026-03-29

### Breaking Changes

- **`get_income_statement` return shape changed** — `income_breakdown` and `expense_breakdown`
  are now `{account: {currency: float}}` instead of `{account: float}`. `total_income`,
  `total_expenses`, and `net` are now per-currency dicts instead of scalars.

### Added

- **`total_income_converted` / `total_expenses_converted`** — scalar totals in base currency
  via price map (same approach as `net_worth_converted`).
- **`BeancountLoader.last_errors`** — property exposing the errors list from the last load.

### Fixed

- **`BeancountLoader.get()` TOCTOU race** — lock now held across the full check-and-load
  sequence; no more double-parse under concurrent requests.
- **`BeancountLoader` silent parse errors** — errors are now logged as warnings via stdlib
  `logging`.
- **`_matches()` glob fallback** — removed broken `startswith` fallback that caused
  `Assets:*:USD` to incorrectly match `Assets:Broker:EUR`. `fnmatch` handles globs correctly.
- **`get_transactions` `units=None` postings** — now logs a warning instead of silently
  dropping the posting.

## [0.2.0] — 2026-03-29

### Added

- **`get_net_worth` date aliases** — `date="today"` and `date="end-of-month"` now accepted
  in addition to ISO 8601 strings.
- **`get_balances` date parameter** — new optional `date` param (ISO 8601, `"today"`,
  `"end-of-month"`) to retrieve balances as of a specific point in time.
- **`get_transactions` until parameter** — new optional `until` param (ISO 8601) to cap
  results at an end date.
- **Shared `tools/utils.py`** — `resolve_date()` helper centralising date parsing and
  alias resolution.

### Fixed

- **`get_net_worth` defaulted to future ledger date** — when the ledger contained
  future-dated entries, price lookups silently failed and positions landed in
  `skipped_positions`. Default is now `today` instead of the latest transaction date.

### Breaking Changes

- **`get_net_worth` return shape changed** — The tool now returns per-currency dicts
  instead of scalar floats. Callers must update to the new shape.

  **Before:**
  ```json
  {
    "as_of": "2026-03-28",
    "assets": {"Assets:Bank:UBS": 50000.0, "Assets:Broker:IBKR": 30000.0},
    "liabilities": {"Liabilities:CreditCard": -2000.0},
    "total_assets": 80000.0,
    "total_liabilities": -2000.0,
    "net_worth": 78000.0,
    "currency": "CHF"
  }
  ```

  **After:**
  ```json
  {
    "as_of": "2026-03-28",
    "base_currency": "CHF",
    "assets": {
      "Assets:Bank:UBS":    {"CHF": 50000.0},
      "Assets:Broker:IBKR": {"USD": 30000.0}
    },
    "liabilities": {
      "Liabilities:CreditCard": {"CHF": -2000.0}
    },
    "total_assets":       {"CHF": 50000.0, "USD": 30000.0},
    "total_liabilities":  {"CHF": -2000.0},
    "net_worth":          {"CHF": 48000.0, "USD": 30000.0},
    "net_worth_converted": 74700.0,
    "skipped_positions":  []
  }
  ```

### Added

- **Multi-currency net worth** — assets and liabilities are now tracked per currency
  without silent mixing. Each account entry is `{currency: amount}`.
- **`net_worth_converted`** — scalar total in `base_currency`, computed via beancount's
  `price` directives and `price_map`. Always present.
- **`skipped_positions`** — list of currencies/commodities that had no price directive
  as of the cutoff date and were therefore excluded from `net_worth_converted`.
- **`base_currency` field** — resolved from `operating_currency[0]` in the ledger options,
  or overridden via `BASE_CURRENCY` environment variable.
- **`BASE_CURRENCY` env var** — allows overriding the base currency without changing the
  ledger file.

### Fixed

- **Silent currency mixing** — previously, USD nominal values were silently added to CHF
  totals when an account had no CHF balance. This is now fixed: each currency stays in
  its own bucket.
