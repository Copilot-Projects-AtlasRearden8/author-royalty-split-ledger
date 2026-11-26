# Status

## Built

Local Python CLI that validates normalized storefront sales and contributor split CSVs, computes contributor payouts, and writes a grouped statement plus a per-sale audit trail. Includes example CSVs, pytest coverage, README usage instructions, and an MIT license credited to Asdale Dynamics, LLC.

## How to run

```bash
python3 royalty_split.py --sales examples/sales.csv --splits examples/splits.csv --statement statement.csv --audit audit.csv
python3 -m pytest -q
```

## Verification

- `python3 -m pytest -q`: 6 passed.
- Ran the documented example command; it generated 4 statement allocations and 4 audit allocations.
- Scanned project files for TODO, FIXME, placeholder, and lorem ipsum markers; none found.

## Known gaps

- Storefront exports must be mapped manually to the normalized CSV schema.
- Amounts are treated as two-decimal currencies; currency conversion, taxes, and payout execution are out of scope.
- The tool does not provide accounting or tax advice.
