# pg-triage

> Fast, **read-only** PostgreSQL health checks from your terminal.

[![CI](https://github.com/Ruamms/pg-triage/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruamms/pg-triage/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![PostgreSQL](https://img.shields.io/badge/postgresql-10%E2%80%9317-336791)
![License](https://img.shields.io/badge/license-MIT-green)

🇧🇷 [Leia em português](README.pt-BR.md)

`pgtriage` connects to a PostgreSQL database and answers, in seconds, the questions a
performance triage always starts with: *which indexes are dead weight, which queries burn
the most time, which tables are bloated, and is anything blocked right now?*

![pg-triage sample output](docs/demo.svg)

*Sample output rendered from representative data.*

## Why

Every slow-database investigation starts with the same 30 minutes of copy-pasting catalog
queries from old notes. `pgtriage` packages that first half hour into one command that is
**safe to point at production**: the session is forced read-only
(`default_transaction_read_only = on`) and every query is capped by a statement timeout.

## Checks

| Check | What it finds |
|---|---|
| `overview` | Server version, database size, connections, uptime |
| `unused-indexes` | Indexes with zero scans (excluding PK/unique/constraint indexes) |
| `duplicate-indexes` | Structurally identical indexes — pure write amplification |
| `slow-queries` | Top queries by total time via `pg_stat_statements` (PG 12 and 13+ layouts) |
| `bloat` | Estimated dead space per table (check_postgres-derived estimation) |
| `vacuum-health` | Tables where dead tuples outpace autovacuum |
| `locks` | Sessions blocked right now, and who is blocking them |
| `long-transactions` | Long-running and idle-in-transaction sessions (the silent VACUUM killers) |
| `cache-hit` | Buffer cache hit ratio for tables and indexes |

## Install

```bash
pipx install pg-triage        # recommended
# or
pip install pg-triage
```

## Usage

```bash
# Connection via URI, flags, or standard libpq environment variables (PGHOST, PGPASSWORD, ~/.pgpass)
pgtriage postgresql://user@localhost:5432/mydb
pgtriage --host db.internal -U app -d mydb -W

# Run a subset of checks
pgtriage --checks locks,long-transactions,slow-queries

# Generate a Markdown report you can hand to a client or paste in a ticket
pgtriage -d mydb --format markdown -o report.md

# JSON for scripting / monitoring pipelines
pgtriage -d mydb --format json | jq '.overall'

# List available checks
pgtriage --list-checks
```

### Exit codes

CI- and cron-friendly:

| Code | Meaning |
|---|---|
| `0` | Healthy (or informational findings only) |
| `1` | Warnings found |
| `2` | Critical findings (e.g. blocked sessions) |
| `3` | Connection or usage error |

Use `--exit-zero` when you only want the report, not the verdict.

## Safety

- **Read-only by design** — the session sets `default_transaction_read_only = on`; the tool
  cannot write even by accident.
- **Bounded** — every statement runs under a timeout (`--timeout`, default 30 s), so a check
  can never pile onto an already struggling server.
- **No password on the command line** — authentication follows libpq conventions
  (`PGPASSWORD`, `~/.pgpass`, service files) or interactive prompt via `-W`.

## Compatibility

- Python 3.9+
- PostgreSQL 10 through 17 (handles the `pg_stat_statements` column rename in PG 13)
- `pg_stat_statements` is optional — the check degrades gracefully when absent

## Roadmap

- `--compare` mode: diff two reports to show what changed after tuning
- Index bloat estimation
- Replication lag check

## License

[MIT](LICENSE) — © Ruan Sampaio

---

Built by **Ruan Sampaio** — backend developer specialized in PostgreSQL performance triage
on large ERP systems. Found it useful or need help with a slow database?
[Open an issue](https://github.com/Ruamms/pg-triage/issues) or reach out on
[GitHub](https://github.com/Ruamms).
