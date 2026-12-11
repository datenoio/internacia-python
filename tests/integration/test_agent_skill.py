"""The agent skill's normalization, script and SQL examples against a real database."""

import csv
import os
import re
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from internacia import InternaciaClient

SKILL = Path(__file__).resolve().parents[2] / "plugins" / "internacia" / "skills" / "internacia"
SCRIPT = SKILL / "scripts" / "normalize_countries.py"
SQL_EXAMPLES = re.findall(
    r"```sql\n(.*?)```", (SKILL / "references" / "sql.md").read_text(encoding="utf-8"), re.S
)


@pytest.mark.parametrize(
    ("value", "match", "code"),
    [
        ("fr", "code", "FR"),
        ("FRA", "iso3", "FR"),
        ("250", "numeric", "FR"),
        ("Allemagne", "name", "DE"),
        ("Россия", "name", "RU"),
        ("Korea, Republic of", "name", "KR"),
        ("Côte d’Ivoire", "name", "CI"),
        ("Bosnia & Herzegovina", "name", "BA"),
        ("Europe", "none", None),
    ],
)
def test_normalize(client: InternaciaClient, value: str, match: str, code: str | None) -> None:
    result = client.countries.normalize(value)
    assert (result["match"], result["code"]) == (match, code)


@pytest.mark.parametrize("sql", [s for s in SQL_EXAMPLES if "read_csv" not in s])
def test_sql_examples_run(real_db_path: Path, sql: str) -> None:
    con = duckdb.connect(str(real_db_path), read_only=True)
    try:
        assert con.execute(sql).fetchall()
    finally:
        con.close()


def test_normalize_script(real_db_path: Path, tmp_path: Path) -> None:
    source = tmp_path / "data.csv"
    source.write_text("id,country\n1,Germany\n2,Congo\n3,Germany\n4,\n5,Atlantis\n", "utf-8")
    output = tmp_path / "out.csv"
    env = {**os.environ, "INTERNACIA_DB_PATH": str(real_db_path)}
    run = subprocess.run(
        [sys.executable, str(SCRIPT), str(source), "--column", "country", "-o", str(output)],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    with output.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [row["country_code"] for row in rows] == ["DE", "", "DE", "", ""]
    assert rows[0]["country_iso3"] == "DEU"
    assert rows[1]["country_match"] == "ambiguous"
    assert rows[1]["country_candidates"].split() == ["CD", "CG"]
    assert "'Atlantis'" in run.stderr and "'Congo'" in run.stderr
