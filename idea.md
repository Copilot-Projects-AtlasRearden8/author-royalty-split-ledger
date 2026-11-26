Problem: An indie author who co-wrote a novel and hired a narrator needs to calculate each person's share from separate Amazon KDP and Kobo monthly CSV exports; a changed storefront export or corrected sale can otherwise leave collaborators disputing how payouts were derived.
Who: Self-publishing authors and small presses paying co-authors or narrators from multi-storefront sales.
Today: They copy rows into spreadsheets and manually apply percentages, which is error-prone, hard to reproduce after corrections, and leaves no reliable record of source rows and calculations.
Alternatives: Google Sheets royalty spreadsheets can calculate shares but require manual import and offer no consistent source-row audit trail; BookReport summarizes Amazon KDP sales and royalties but does not calculate configurable collaborator splits across imported storefront CSVs.
Why this wins: A local-first Python CLI can normalize a documented CSV format, apply explicit royalty shares, and produce reproducible per-storefront statements with an audit trail without uploading sales data.
VERDICT: BUILD
