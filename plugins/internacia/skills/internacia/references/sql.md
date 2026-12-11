# internacia-db in DuckDB

The SDK's database is one DuckDB file. Find it with:

```bash
uvx --from internacia python -c "from internacia import download_database; print(download_database())"
```

`download_database()` returns the cached file without downloading again. Open it read-only:
`duckdb -readonly <path>`, or `duckdb.connect(path, read_only=True)` in Python. Every example
below runs against the current release (`tests/integration/test_agent_skill.py` checks them).

## Tables and views

| Relation | Key | Contents |
|---|---|---|
| `countries` | `code` (alpha-2) | One row per country or territory: `iso3code`, `numeric_code`, `name`, `official_name`, `other_names` (list of `{id: language, name}`), `capital_city`, `region`, `incomeLevel`, `currencies`, `languages`, `borders` (alpha-3 list), `un_member`, `independent`, `code_status`, `wikidata_id`, ... |
| `intblocks` | `id` | International organizations and groupings: `name`, `acronyms`, `blocktype` (list), `status` (`formal`, `informal`, `de-facto`, `historical`), `scope_category`, `geographic_scope`, `founded`, `dissolved`, `includes` (members), `wikidata_id`, ... |
| `memberships` | (`intblock_id`, `country_code`) | One row per membership: `status` (`member`, `founding_member`, `observer`, `partner`, `former_member`, ...), `joined`, `left`, `role` |
| `current_memberships` | same | `memberships` without former members, `left` dates, or historical and dissolved blocks |
| `blocktypes` | `id` | Block type taxonomy (`economic`, `military`, `fta`, ...) |
| `trade_agreements` | `id` | Trade and investment agreements: `agreement_type`, `status`, `signed`, `in_force`, `ended`, `intblock_id`, ... |
| `trade_agreement_parties` | (`agreement_id`, `party_id`) | Parties; `party_type` is `country` or `intblock` |
| `country_trade_agreements` | (`country_code`, `agreement_id`) | Agreements per country, including those through a bloc (`via`) |
| `country_borders` | (`country_code`, `neighbor_iso3`) | Land borders with alpha-3 neighbor codes |
| `country_currencies`, `country_languages`, `country_timezones` | `country_code` | Flattened lists |
| `countries_aliases`, `intblocks_aliases` | `alias` | Retired and renamed ids with their `target` |
| `_meta` | `dataset` | `version`, `contract_version`, `build_date`, `data_license` |

Join intblocks to countries on the alpha-2 code (`memberships.country_code` or
`includes[].id`), never on names. `borders` and `country_borders.neighbor_iso3` are alpha-3:
join them on `countries.iso3code`.

## Examples

Data version:

```sql
SELECT DISTINCT version, data_license FROM _meta;
```

Full members of an organization, with names and alpha-3 codes:

```sql
SELECT c.code, c.iso3code, c.name, m.joined
FROM current_memberships m JOIN countries c ON c.code = m.country_code
WHERE m.intblock_id = 'NATO' AND m.status IN ('member', 'founding_member')
ORDER BY c.name;
```

Organizations of one country, by block type:

```sql
SELECT i.id, i.name, m.status, i.blocktype
FROM current_memberships m JOIN intblocks i ON i.id = m.intblock_id
WHERE m.country_code = 'KZ'
ORDER BY i.id;
```

Countries in both of two organizations:

```sql
SELECT country_code FROM current_memberships
WHERE intblock_id = 'EU' AND status IN ('member', 'founding_member')
INTERSECT
SELECT country_code FROM current_memberships
WHERE intblock_id = 'NATO' AND status IN ('member', 'founding_member')
ORDER BY country_code;
```

Neighbors with their alpha-2 codes:

```sql
SELECT b.country_code, n.code AS neighbor_code, n.name AS neighbor
FROM country_borders b JOIN countries n ON n.iso3code = b.neighbor_iso3
WHERE b.country_code = 'DE'
ORDER BY n.name;
```

Free trade agreements in force for a country, directly or through a bloc:

```sql
SELECT t.agreement_id, a.name, t.via, t.in_force
FROM country_trade_agreements t JOIN trade_agreements a ON a.id = t.agreement_id
WHERE t.country_code = 'CL' AND t.agreement_type = 'fta' AND t.agreement_status = 'in_force'
ORDER BY t.in_force;
```

Names of a country in other languages:

```sql
SELECT o.id AS language, o.name
FROM countries, UNNEST(other_names) AS u(o)
WHERE code = 'CI';
```

Membership counts of organizations of one block type:

```sql
SELECT i.id, i.name, count(*) AS members
FROM intblocks i JOIN current_memberships m ON m.intblock_id = i.id
WHERE list_contains(i.blocktype, 'military') AND m.status IN ('member', 'founding_member')
GROUP BY i.id, i.name
ORDER BY members DESC
LIMIT 10;
```

Join your own table on normalized codes (after `normalize_countries.py`):

```sql
SELECT d.*, c.region.value AS region, c.incomeLevel.value AS income_level
FROM read_csv_auto('data.normalized.csv') d
LEFT JOIN countries c ON c.code = d.country_code;
```
