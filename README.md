# Author Royalty Split Ledger

A small, local-first Python CLI for splitting normalized storefront royalty CSV rows among co-authors, narrators, or other contributors. It creates a grouped payment statement and a row-level audit file that preserves each source transaction and its input row number. Sales data stays on your computer.

Created for practical, beginner-friendly publishing tools by **Asdale Dynamics, LLC**.

## Requirements

Python 3.10 or later. The CLI uses only the Python standard library. Tests use pytest.

## Usage

Prepare a sales CSV with these columns: `storefront,transaction_id,date,title,currency,net_royalty`. Dates must be ISO `YYYY-MM-DD`; currency must be a three-letter code. Each royalty is a signed amount in that currency. Prepare a split CSV with `title,contributor,share_percent`; each title's percentages must add up to exactly 100.

Run the included example from the repository folder:

```bash
python3 royalty_split.py --sales examples/sales.csv --splits examples/splits.csv --statement statement.csv --audit audit.csv
```

Use your own exports after mapping their columns to the documented input format:

```bash
python3 royalty_split.py --sales my-sales.csv --splits my-splits.csv --statement payments.csv --audit allocation-audit.csv
```

The statement groups payouts by storefront, title, currency, and contributor. The audit file records one allocation per source sale and contributor, including source transaction ID, royalty, split percentage, payout, and source row. Outputs round to cents using half-up rounding; any per-row rounding remainder is assigned to the last contributor listed for that title so the allocations reconcile to the source royalty. Keep the original sales CSV alongside the audit report for a complete record.

## Input examples

`examples/sales.csv`:

```csv
storefront,transaction_id,date,title,currency,net_royalty
KDP,order-1001,2026-10-01,The Helpful Handbook,USD,4.25
```

`examples/splits.csv`:

```csv
title,contributor,share_percent
The Helpful Handbook,Dylan Asdale,70
The Helpful Handbook,Jamie Reader,30
```

## Tests

Install pytest if it is not already available, then run:

```bash
python3 -m pytest -q
```

The test suite runs locally without network access.

## Limitations

Storefront exports are not parsed automatically; map their data to the normalized columns first. This tool does not handle tax, fees outside the provided net royalty, currency conversion, payout execution, or currencies that require precision other than two decimal places. It is not accounting or tax advice.

## License

MIT. See [LICENSE](LICENSE).
