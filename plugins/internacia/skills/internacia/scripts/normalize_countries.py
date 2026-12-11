# /// script
# requires-python = ">=3.11"
# dependencies = ["internacia>=0.7"]
# ///
"""Normalize country names and codes in a CSV column, or in a list of values, to ISO codes.

    uv run normalize_countries.py data.csv --column country -o data.normalized.csv
    uv run normalize_countries.py values.txt -o mapping.csv   # one value per line

With ``--column``, the CSV gets ``<column>_code`` (alpha-2), ``<column>_iso3``,
``<column>_name``, ``<column>_match`` and ``<column>_candidates`` after the original columns.
Without it, every line of the input is one value and the output is a mapping table. Each
distinct value is matched once with ``CountriesClient.normalize``; the summary on stderr lists
the values whose match is ``partial``, ``ambiguous`` or ``none`` for review. The internacia-db
database is downloaded on first use (``INTERNACIA_DB_PATH`` or ``INTERNACIA_DATA_VERSION``
choose another one).
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path
from typing import TextIO

from internacia import CountryMatch, InternaciaClient, download_database
from internacia.config import Config

REVIEW = ("partial", "ambiguous", "none")
SUFFIXES = ("code", "iso3", "name", "match", "candidates")
MAPPING_FIELDS = ["input", "match", "code", "iso3code", "name", "code_status", "candidates"]


def open_client() -> InternaciaClient:
    if Config.get_db_path() is None:
        print("Downloading the internacia-db database...", file=sys.stderr)
        download_database(show_progress=False)
    return InternaciaClient()


def added_columns(column: str, match: CountryMatch) -> dict[str, str]:
    """The columns appended to a CSV row; candidates only when they need a decision."""
    review = match["match"] in ("partial", "ambiguous")
    values = (
        match["code"] or "",
        match["iso3code"] or "",
        match["name"] or "",
        match["match"],
        " ".join(match["candidates"]) if review else "",
    )
    return {f"{column}_{suffix}": value for suffix, value in zip(SUFFIXES, values, strict=True)}


def report(matches: dict[str, CountryMatch], values: list[str], out: TextIO) -> None:
    counts = Counter(matches[v]["match"] if v.strip() else "empty" for v in values)
    print(f"{len(matches)} distinct values; rows by match:", end="", file=out)
    print("".join(f" {kind}={n}" for kind, n in counts.most_common()), file=out)
    review = [m for m in matches.values() if m["match"] in REVIEW and m["input"].strip()]
    if review:
        print(f"Review {len(review)} distinct values:", file=out)
        for m in sorted(review, key=lambda m: (REVIEW.index(m["match"]), m["input"])):
            shown = " ".join(m["candidates"][:10]) + (" ..." if len(m["candidates"]) > 10 else "")
            print(f"  {m['match']:9}  {m['input']!r}  {shown}", file=out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n", 1)[0])
    parser.add_argument("input", type=Path, help="CSV/TSV file, or a text file of values")
    parser.add_argument("-c", "--column", help="CSV column with country names or codes")
    parser.add_argument("-o", "--output", type=Path, help="Output CSV (default: stdout)")
    parser.add_argument("--delimiter", help="CSV delimiter (default: tab for .tsv, else ,)")
    args = parser.parse_args(argv)

    with args.input.open(encoding="utf-8-sig", newline="") as f:
        if args.column is None:
            rows: list[dict[str, str]] = []
            values = [line.strip() for line in f if line.strip()]
        else:
            delimiter = args.delimiter or ("\t" if args.input.suffix == ".tsv" else ",")
            reader = csv.DictReader(f, delimiter=delimiter)
            fieldnames = list(reader.fieldnames or [])
            if args.column not in fieldnames:
                parser.error(f"column {args.column!r} is not one of {fieldnames}")
            rows = list(reader)
            values = [row[args.column] or "" for row in rows]

    client = open_client()
    matches = {value: client.countries.normalize(value) for value in dict.fromkeys(values)}

    out = args.output.open("w", encoding="utf-8", newline="") if args.output else sys.stdout
    try:
        if args.column is None:
            writer = csv.DictWriter(out, MAPPING_FIELDS, lineterminator="\n")
            writer.writeheader()
            for m in matches.values():
                writer.writerow({**m, "candidates": " ".join(m["candidates"])})
        else:
            extra = [f"{args.column}_{suffix}" for suffix in SUFFIXES]
            writer = csv.DictWriter(
                out, fieldnames + extra, delimiter=delimiter, lineterminator="\n"
            )
            writer.writeheader()
            for row, value in zip(rows, values, strict=True):
                writer.writerow({**row, **added_columns(args.column, matches[value])})
    finally:
        if args.output:
            out.close()

    print(f"internacia-db {client.meta()['version']}", file=sys.stderr)
    report(matches, values, sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
