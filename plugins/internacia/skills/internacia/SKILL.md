---
name: internacia
description: >-
  Normalize country names and codes in data to ISO 3166-1 codes, and look up reference data on
  countries, international organizations and groupings (EU, NATO, ASEAN, African Union, OECD,
  G20, ...), their member states, and trade and investment agreements, from internacia-db. Use
  when cleaning a country column in a CSV, spreadsheet or DataFrame; converting between alpha-2,
  alpha-3, numeric codes and names in any language; answering "which countries are members of
  X", "which organizations or trade agreements is country Y part of", "what are the neighbors,
  currencies or languages of Y"; or joining datasets on country codes.
---

# Internacia: countries, international organizations, trade agreements

internacia-db (CC BY 4.0) covers 256 countries and territories (249 official ISO 3166-1 codes,
plus user-assigned codes such as `XK` Kosovo), 1,700+ international organizations, treaties,
forums and groupings ("intblocks") with their memberships, and 5,000+ trade and investment
agreements. It is reference data: identifiers, names, memberships, dates. It has population,
area and Gini but no other economic or social indicators: do not invent them.

## Choose an access path

1. **MCP tools** from the `internacia` server (installed with this plugin; some clients show
   them with a prefix such as `mcp__plugin_internacia_internacia__`). Use them for a handful of
   lookups.
2. **Python SDK** for many values, files and scripts: `uv run` the bundled script below, or
   `uvx --from internacia python script.py`, or `pip install internacia`. The database
   (about 9 MB) downloads to `~/.internacia/` on first use of the bundled script and the MCP
   server; in your own code call `from internacia import download_database; download_database()`
   once.
3. **DuckDB SQL** on the same database file for joins and aggregates: see
   [references/sql.md](references/sql.md).

If none of these is available (no network, no Python), say so instead of answering from memory.

Every tool and SDK method, with arguments: [references/tools.md](references/tools.md).

## Normalize country values

One value: the `countries_normalize` tool, or `client.countries.normalize(value)` in Python.

A column or a list: run the bundled script (its path is relative to this skill's folder). It
matches each distinct value once and prints the values that need review:

```bash
uv run scripts/normalize_countries.py data.csv --column country -o data.normalized.csv
uv run scripts/normalize_countries.py values.txt -o mapping.csv   # one value per line
```

Without `uv`: `pip install "internacia>=0.7"`, then `python scripts/normalize_countries.py ...`.

Every result has a `match`:

| `match` | Meaning | What to do |
|---|---|---|
| `code`, `iso3`, `numeric` | ISO alpha-2, alpha-3 or numeric code (`"4"` is `004`) | Use it |
| `alias` | Retired code, e.g. `KV` → `XK` | Use the new code |
| `name` | A known name in any language, ignoring case, accents, punctuation, `&`/`and`, `St.`/`Saint`, and list order such as `Korea, Republic of` | Use it |
| `partial` | Matched only after dropping text, or as whole words of a longer name (`Great Britain` → `GB`) | Check it, then use or fix it |
| `ambiguous` | Several countries, listed in `candidates` (`Congo` → `CD CG`) | Decide from context or ask; never pick silently |
| `none` | Not a country: regions (`Europe`), sub-national units (`England`), typos | Report it; do not invent a code |

Rules:

- Use the alpha-2 `code` as the join key; add `iso3code` when the target data uses alpha-3.
- `code_status` is `official_iso3166_1`, `user_assigned` (`XK`, `XA`, ...) or `obsolete`
  (`AN`). Flag the last two when the user needs strict ISO 3166-1.
- `name` is the dataset's display name in World Bank style (`Korea, Rep.`). If the user wants
  another form, read `official_name` or `other_names` (by language) from the country record.
- Eurostat and the EU use `EL` for Greece and `UK` for the United Kingdom. `UK` is a known
  name (→ `GB`); `EL` is not, so map it to `GR` yourself when the source is European.
- Report counts per `match` and every value you could not resolve with the result.

## Countries

`country_lookup` (by `code`, `iso3code` or `name`) or `countries_get_by_code` return the full
record: names in several languages, capital, World Bank region and income level, currencies,
languages, time zones, calling codes, `un_member`, `independent`, `wikidata_id`, and more.

- `borders` holds **alpha-3** codes (`FR` → `AND BEL DEU ...`). Convert them with
  `countries_get_by_iso3`, or join on `iso3code`.
- Lists: `countries_get_un_members`, `countries_get_by_region`, `countries_get_by_continent`,
  `countries_get_by_currency`, `countries_get_by_language`.

## International organizations (intblocks)

- Find the id first: `intblock_lookup` with `name` (any language) or `id`. Ids are uppercase
  (`EU`, `NATO`, `ASEAN`, `AU`), but do not guess them. An id that moved to the trade
  agreements registry (`USKR`, `CETA`) returns the agreement.
- Members: `memberships_get_by_intblock(block_id)`. Current memberships still include every
  status: `member`, `founding_member`, `observer`, `associate_member`, `partner`, ... For
  "members of X" keep `member` and `founding_member` unless the user asks otherwise (ASEAN's
  current edges include `partner` countries such as `AU` and `CN`).
- A country's organizations: `memberships_get_by_country(country_code)` (edges with status)
  or `intblocks_get_by_member(country_code, current_only=True)` (full records).
- One check: `memberships_is_member(country_code, block_id)` (any status).
- History: pass `current_only=False` to include former members (`left` date,
  `former_member`) and dissolved or `historical` organizations.
- Join on country codes (`memberships.country_code`, `includes[].id`), never on names.

## Trade and investment agreements

- A country's current agreements, directly or through a bloc such as the EU (`via`):
  `trade_agreements_get_by_country(country_code)`. Filter on `agreement_type` (`fta`,
  `customs_union`, `investment`, ...) and `agreement_status` (`in_force`, `signed`, ...).
- One agreement: `trade_agreements_get_by_id`; parties: `trade_agreements_get_parties`. A bloc
  party (EU) is one row; expand it with `memberships_get_by_intblock`.

## Answering

- Name the data version (`client.meta()["version"]`, or the `version` column of `_meta` in
  SQL) when the answer depends on current memberships or statuses.
- Quote dates as stored (`joined`, `left`, `in_force`); some are years only.
- The data has gaps: say "not in internacia-db" rather than filling them from memory.
