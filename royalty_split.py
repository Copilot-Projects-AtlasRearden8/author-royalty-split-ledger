#!/usr/bin/env python3
"""Split royalty CSV exports among contributors and write auditable reports."""

import argparse
import csv
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path


CENT = Decimal("0.01")
REQUIRED_SALES = (
    "storefront",
    "transaction_id",
    "date",
    "title",
    "currency",
    "net_royalty",
)
REQUIRED_SPLITS = ("title", "contributor", "share_percent")


class InputError(ValueError):
    """Raised when an input file is invalid or incomplete."""


@dataclass(frozen=True)
class Sale:
    storefront: str
    transaction_id: str
    date: str
    title: str
    currency: str
    net_royalty: Decimal
    source_row: int


@dataclass(frozen=True)
class Split:
    contributor: str
    share_percent: Decimal


def _read_rows(path: Path, required: tuple[str, ...]) -> list[tuple[int, dict[str, str]]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if reader.fieldnames is None:
                raise InputError(f"{path}: missing CSV header")
            missing = [field for field in required if field not in reader.fieldnames]
            if missing:
                raise InputError(f"{path}: missing required columns: {', '.join(missing)}")
            rows = []
            for row in reader:
                if not any((value or "").strip() for value in row.values()):
                    continue
                rows.append((reader.line_num, row))
            return rows
    except (OSError, UnicodeError, csv.Error) as error:
        raise InputError(f"{path}: {error}") from error


def load_splits(path: Path) -> dict[str, list[Split]]:
    splits: dict[str, list[Split]] = defaultdict(list)
    seen: set[tuple[str, str]] = set()
    for row_number, row in _read_rows(path, REQUIRED_SPLITS):
        title = (row["title"] or "").strip()
        contributor = (row["contributor"] or "").strip()
        if not title or not contributor:
            raise InputError(f"{path}: row {row_number}: title and contributor are required")
        key = (title, contributor)
        if key in seen:
            raise InputError(
                f"{path}: row {row_number}: duplicate contributor {contributor!r} for {title!r}"
            )
        seen.add(key)
        try:
            percent = Decimal((row["share_percent"] or "").strip())
        except InvalidOperation as error:
            raise InputError(f"{path}: row {row_number}: invalid share_percent") from error
        if not percent.is_finite() or percent < 0 or percent > 100:
            raise InputError(f"{path}: row {row_number}: share_percent must be between 0 and 100")
        splits[title].append(Split(contributor, percent))

    for title, contributors in splits.items():
        total = sum((split.share_percent for split in contributors), Decimal("0"))
        if total != Decimal("100"):
            raise InputError(f"{path}: shares for {title!r} total {total}%, not 100%")
    if not splits:
        raise InputError(f"{path}: no contributor splits found")
    return dict(splits)


def load_sales(path: Path, splits: dict[str, list[Split]]) -> list[Sale]:
    sales = []
    for row_number, row in _read_rows(path, REQUIRED_SALES):
        values = {key: (row[key] or "").strip() for key in REQUIRED_SALES}
        for field in ("storefront", "transaction_id", "date", "title", "currency", "net_royalty"):
            if not values[field]:
                raise InputError(f"{path}: row {row_number}: {field} is required")
        if not re.fullmatch(r"[A-Za-z]{3}", values["currency"]):
            raise InputError(f"{path}: row {row_number}: currency must be a three-letter code")
        try:
            royalty = Decimal(values["net_royalty"])
        except InvalidOperation as error:
            raise InputError(f"{path}: row {row_number}: invalid net_royalty") from error
        if not royalty.is_finite():
            raise InputError(f"{path}: row {row_number}: net_royalty must be finite")
        try:
            date.fromisoformat(values["date"])
        except ValueError as error:
            raise InputError(f"{path}: row {row_number}: date must use YYYY-MM-DD") from error
        if values["title"] not in splits:
            raise InputError(f"{path}: row {row_number}: no contributor splits for {values['title']!r}")
        sales.append(
            Sale(
                storefront=values["storefront"],
                transaction_id=values["transaction_id"],
                date=values["date"],
                title=values["title"],
                currency=values["currency"].upper(),
                net_royalty=royalty,
                source_row=row_number,
            )
        )
    if not sales:
        raise InputError(f"{path}: no sales rows found")
    return sales


def _money(amount: Decimal) -> str:
    return format(amount.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def create_reports(
    sales: list[Sale], splits: dict[str, list[Split]]
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    audit = []
    totals: dict[tuple[str, str, str, str], Decimal] = defaultdict(Decimal)
    for sale in sales:
        contributors = splits[sale.title]
        allocated = Decimal("0")
        for index, split in enumerate(contributors):
            if index == len(contributors) - 1:
                payout = sale.net_royalty - allocated
            else:
                payout = (sale.net_royalty * split.share_percent / 100).quantize(
                    CENT, rounding=ROUND_HALF_UP
                )
                allocated += payout
            audit.append(
                {
                    "storefront": sale.storefront,
                    "transaction_id": sale.transaction_id,
                    "date": sale.date,
                    "title": sale.title,
                    "currency": sale.currency,
                    "source_net_royalty": _money(sale.net_royalty),
                    "contributor": split.contributor,
                    "share_percent": format(split.share_percent.normalize(), "f"),
                    "payout": _money(payout),
                    "source_row": str(sale.source_row),
                }
            )
            totals[(sale.storefront, sale.title, sale.currency, split.contributor)] += payout

    statement = [
        {
            "storefront": storefront,
            "title": title,
            "currency": currency,
            "contributor": contributor,
            "payout": _money(amount),
        }
        for (storefront, title, currency, contributor), amount in sorted(totals.items())
    ]
    return statement, audit


def _write_csv(path: Path, fields: tuple[str, ...], rows: list[dict[str, str]]) -> None:
    try:
        with path.open("w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    except OSError as error:
        raise InputError(f"cannot write {path}: {error}") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Split storefront royalty CSV rows among contributors."
    )
    parser.add_argument("--sales", required=True, type=Path, help="normalized storefront sales CSV")
    parser.add_argument("--splits", required=True, type=Path, help="title contributor split CSV")
    parser.add_argument("--statement", required=True, type=Path, help="summary statement CSV to write")
    parser.add_argument("--audit", required=True, type=Path, help="per-sale allocation CSV to write")
    args = parser.parse_args(argv)

    paths = [args.sales, args.splits, args.statement, args.audit]
    normalized = [path.resolve() for path in paths]
    if len(set(normalized)) != len(normalized):
        parser.error("sales, splits, statement, and audit paths must all be different")
    try:
        splits = load_splits(args.splits)
        sales = load_sales(args.sales, splits)
        statement, audit = create_reports(sales, splits)
        _write_csv(
            args.statement,
            ("storefront", "title", "currency", "contributor", "payout"),
            statement,
        )
        _write_csv(
            args.audit,
            (
                "storefront",
                "transaction_id",
                "date",
                "title",
                "currency",
                "source_net_royalty",
                "contributor",
                "share_percent",
                "payout",
                "source_row",
            ),
            audit,
        )
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Wrote {len(statement)} statement rows and {len(audit)} audit rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
