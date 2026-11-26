import csv
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from royalty_split import InputError, create_reports, load_sales, load_splits


ROOT = Path(__file__).resolve().parents[1]


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(header)
        writer.writerows(rows)


def test_splits_rounding_reconciles_and_groups_by_storefront(tmp_path):
    split_file = tmp_path / "splits.csv"
    sales_file = tmp_path / "sales.csv"
    write_csv(
        split_file,
        ["title", "contributor", "share_percent"],
        [["A Book", "Author", "70"], ["A Book", "Narrator", "30"]],
    )
    write_csv(
        sales_file,
        ["storefront", "transaction_id", "date", "title", "currency", "net_royalty"],
        [
            ["KDP", "one", "2026-01-02", "A Book", "usd", "1.01"],
            ["Kobo", "two", "2026-01-03", "A Book", "USD", "2.00"],
        ],
    )
    splits = load_splits(split_file)
    sales = load_sales(sales_file, splits)
    statement, audit = create_reports(sales, splits)

    assert len(statement) == 4
    assert [row["payout"] for row in audit[:2]] == ["0.71", "0.30"]
    assert sum(Decimal(row["payout"]) for row in audit[:2]) == Decimal("1.01")
    assert [row["storefront"] for row in statement] == ["KDP", "KDP", "Kobo", "Kobo"]
    assert all(row["source_row"] in {"2", "3"} for row in audit)


@pytest.mark.parametrize(
    ("shares", "message"),
    [
        ([["A Book", "Author", "80"]], "not 100%"),
        ([["A Book", "Author", "100"], ["A Book", "Author", "0"]], "duplicate contributor"),
        ([["A Book", "Author", "NaN"]], "between 0 and 100"),
    ],
)
def test_rejects_invalid_splits(tmp_path, shares, message):
    path = tmp_path / "splits.csv"
    write_csv(path, ["title", "contributor", "share_percent"], shares)
    with pytest.raises(InputError, match=message):
        load_splits(path)


def test_rejects_missing_title_split(tmp_path):
    split_file = tmp_path / "splits.csv"
    sales_file = tmp_path / "sales.csv"
    write_csv(split_file, ["title", "contributor", "share_percent"], [["Other", "Author", "100"]])
    write_csv(
        sales_file,
        ["storefront", "transaction_id", "date", "title", "currency", "net_royalty"],
        [["KDP", "one", "2026-01-02", "A Book", "USD", "1.00"]],
    )
    with pytest.raises(InputError, match="no contributor splits"):
        load_sales(sales_file, load_splits(split_file))


def test_cli_creates_statement_and_audit(tmp_path):
    sales = tmp_path / "sales.csv"
    splits = tmp_path / "splits.csv"
    statement = tmp_path / "statement.csv"
    audit = tmp_path / "audit.csv"
    write_csv(
        sales,
        ["storefront", "transaction_id", "date", "title", "currency", "net_royalty"],
        [["KDP", "one", "2026-01-02", "A Book", "USD", "10.00"]],
    )
    write_csv(splits, ["title", "contributor", "share_percent"], [["A Book", "Author", "100"]])

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "royalty_split.py"),
            "--sales",
            str(sales),
            "--splits",
            str(splits),
            "--statement",
            str(statement),
            "--audit",
            str(audit),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    with statement.open(newline="", encoding="utf-8") as source:
        assert list(csv.DictReader(source))[0]["payout"] == "10.00"
    with audit.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    assert rows[0]["transaction_id"] == "one"
    assert rows[0]["source_row"] == "2"
