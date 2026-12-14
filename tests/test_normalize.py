"""CountriesClient.normalize against a small countries table."""

import duckdb
import pytest

from internacia import InternaciaClient
from internacia.countries import CountriesClient, _name_key
from internacia.database import DatabaseManager
from internacia.exceptions import ValidationError
from internacia.tools import call_tool

SCHEMA = """
CREATE TABLE countries (
    code VARCHAR, iso3code VARCHAR, numeric_code VARCHAR, name VARCHAR, official_name VARCHAR,
    code_status VARCHAR, common_names VARCHAR[], other_names STRUCT(id VARCHAR, name VARCHAR)[],
    native_names MAP(VARCHAR, STRUCT(official VARCHAR, common VARCHAR))
);
INSERT INTO countries VALUES
    ('AF', 'AFG', '004', 'Afghanistan', 'Islamic Republic of Afghanistan', 'official_iso3166_1',
     [], [], NULL),
    ('BO', 'BOL', '068', 'Bolivia', 'Plurinational State of Bolivia', 'official_iso3166_1',
     [], [], NULL),
    ('CD', 'COD', '180', 'Congo, Dem. Rep.', 'Democratic Republic of the Congo',
     'official_iso3166_1', ['Congo', 'DRC'],
     [{'id': 'fr', 'name': 'République démocratique du Congo'}],
     MAP {'fr': {'official': 'République démocratique du Congo', 'common': 'RD Congo'}}),
    ('CG', 'COG', '178', 'Congo, Rep.', 'Republic of the Congo', 'official_iso3166_1',
     ['Congo'], [], NULL),
    ('CI', 'CIV', '384', 'Cote d''Ivoire', 'Republic of Côte d''Ivoire', 'official_iso3166_1',
     [], [{'id': 'en', 'name': 'Ivory Coast'}], NULL),
    ('DE', 'DEU', '276', 'Germany', 'Federal Republic of Germany', 'official_iso3166_1',
     [], [{'id': 'ru', 'name': 'Германия'}],
     MAP {'de': {'official': 'Bundesrepublik Deutschland', 'common': 'Deutschland'}}),
    ('GB', 'GBR', '826', 'United Kingdom',
     'United Kingdom of Great Britain and Northern Ireland', 'official_iso3166_1',
     ['UK'], [], NULL),
    ('GN', 'GIN', '324', 'Guinea', 'Republic of Guinea', 'official_iso3166_1', [], [], NULL),
    ('GW', 'GNB', '624', 'Guinea-Bissau', 'Republic of Guinea-Bissau', 'official_iso3166_1',
     [], [], NULL),
    ('KN', 'KNA', '659', 'St. Kitts and Nevis', 'Federation of Saint Christopher and Nevis',
     'official_iso3166_1', [], [], NULL),
    ('KR', 'KOR', '410', 'Korea, Rep.', 'Republic of Korea', 'official_iso3166_1',
     ['South Korea'], [], NULL),
    ('XK', 'XKX', NULL, 'Kosovo', 'Republic of Kosovo', 'user_assigned', [], [], NULL);
"""

ALIASES = """
CREATE TABLE countries_aliases (
    alias VARCHAR, target VARCHAR, reason VARCHAR, since VARCHAR, note VARCHAR
);
INSERT INTO countries_aliases VALUES
    ('KV', 'XK', 'renamed', '1.11.0', NULL), ('KSV', 'XKX', 'renamed', '1.11.0', NULL);
"""


def _client(path, aliases=True) -> CountriesClient:
    con = duckdb.connect(str(path))
    con.execute(SCHEMA + (ALIASES if aliases else ""))
    con.close()
    return CountriesClient(DatabaseManager(path))


@pytest.fixture
def countries(tmp_path) -> CountriesClient:
    return _client(tmp_path / "countries.duckdb")


@pytest.mark.parametrize(
    ("value", "match", "code"),
    [
        ("de", "code", "DE"),
        ("DEU", "iso3", "DE"),
        ("4", "numeric", "AF"),
        ("004", "numeric", "AF"),
        ("KV", "alias", "XK"),
        ("ksv", "alias", "XK"),
        ("UK", "name", "GB"),
        ("Германия", "name", "DE"),
        ("  Deutschland ", "name", "DE"),
        ("CÔTE D’IVOIRE", "name", "CI"),
        ("ivory coast", "name", "CI"),
        ("St Kitts & Nevis", "name", "KN"),
        ("Korea, Republic of", "name", "KR"),
        ("Korea (the Republic of)", "name", "KR"),
        ("Congo, The Democratic Republic of the", "name", "CD"),
        ("Bolivia (Plurinational State of)", "name", "BO"),
        ("Bolivia (Andean)", "partial", "BO"),
        ("Great Britain", "partial", "GB"),
        ("Guinea-Bissau Embassy", "partial", "GW"),
        ("Guinea", "name", "GN"),
        ("Europe", "none", None),
        ("XX", "none", None),
        ("999", "none", None),
        ("", "none", None),
    ],
)
def test_normalize(countries, value, match, code):
    result = countries.normalize(value)
    assert (result["match"], result["code"]) == (match, code)
    assert result["input"] == value
    assert result["candidates"] == ([code] if code else [])


def test_matched_country_fields(countries):
    assert countries.normalize("Kosovo") == {
        "input": "Kosovo",
        "match": "name",
        "code": "XK",
        "iso3code": "XKX",
        "name": "Kosovo",
        "code_status": "user_assigned",
        "candidates": ["XK"],
    }


def test_ambiguous_names_list_candidates(countries):
    result = countries.normalize("Congo")
    assert result["match"] == "ambiguous"
    assert result["code"] is None and result["iso3code"] is None
    assert result["candidates"] == ["CD", "CG"]
    assert countries.normalize("Republic")["match"] == "ambiguous"


def test_retired_codes_without_alias_table(tmp_path):
    countries = _client(tmp_path / "old.duckdb", aliases=False)
    assert countries.normalize("KV")["match"] == "none"


def test_rejects_non_strings(countries):
    with pytest.raises(ValidationError):
        countries.normalize(None)  # type: ignore[arg-type]


def test_name_key():
    assert _name_key("The Gambia") == _name_key("gambia")
    assert _name_key("St. Lucia") == _name_key("Saint Lucia")
    assert _name_key("Bosnia & Herzegovina") == _name_key("Bosnia and Herzegovina")
    assert _name_key("Guinea-Bissau") == "guinea bissau"
    assert _name_key("Côte d’Ivoire") == _name_key("Cote d'Ivoire") == "cote divoire"
    assert _name_key("中国") == "中国"


def test_country_lookup_remaps_retired_alpha2_and_alpha3_codes(tmp_path):
    path = tmp_path / "countries.duckdb"
    _client(path)
    client = InternaciaClient(db_path=path, check_contract=False)
    for args in ({"code": "KV"}, {"code": "KSV"}, {"iso3code": "KSV"}, {"iso3code": "xkx"}):
        assert call_tool(client, "country_lookup", args)["code"] == "XK", args
    assert call_tool(client, "country_lookup", {"code": "DEU"})["code"] == "DE"
    # Names are for the name argument: "UK" is not a code.
    assert call_tool(client, "country_lookup", {"code": "UK"}) is None
    assert call_tool(client, "country_lookup", {"iso3code": "XXX"}) is None
