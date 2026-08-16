# pg-triage

> Health checks rápidos e **somente leitura** para PostgreSQL, direto do terminal.

[![CI](https://github.com/Ruamms/pg-triage/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruamms/pg-triage/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![PostgreSQL](https://img.shields.io/badge/postgresql-10%E2%80%9317-336791)
![License](https://img.shields.io/badge/license-MIT-green)

🇺🇸 [Read in English](README.md)

O `pgtriage` conecta em um banco PostgreSQL e responde, em segundos, as perguntas com que
toda triagem de performance começa: *quais índices são peso morto, quais queries queimam
mais tempo, quais tabelas estão inchadas e há algo bloqueado agora?*

![Saída de exemplo do pg-triage](docs/demo.svg)

*Saída de exemplo renderizada a partir de dados representativos.*

## Por quê

Toda investigação de banco lento começa com os mesmos 30 minutos copiando queries de
catálogo de anotações antigas. O `pgtriage` empacota essa primeira meia hora em um comando
**seguro para apontar em produção**: a sessão é forçada a somente leitura
(`default_transaction_read_only = on`) e toda query tem statement timeout.

## Checks

| Check | O que encontra |
|---|---|
| `overview` | Versão do servidor, tamanho do banco, conexões, uptime |
| `unused-indexes` | Índices com zero scans (excluindo PK/unique/constraints) |
| `duplicate-indexes` | Índices estruturalmente idênticos — pura amplificação de escrita |
| `slow-queries` | Top queries por tempo total via `pg_stat_statements` (layouts PG 12 e 13+) |
| `bloat` | Espaço morto estimado por tabela (estimativa derivada do check_postgres) |
| `vacuum-health` | Tabelas onde tuplas mortas superam o autovacuum |
| `locks` | Sessões bloqueadas agora, e quem as bloqueia |
| `long-transactions` | Transações longas e idle-in-transaction (as assassinas silenciosas do VACUUM) |
| `cache-hit` | Taxa de acerto do buffer cache para tabelas e índices |

## Instalação

```bash
pipx install pg-triage        # recomendado
# ou
pip install pg-triage
```

## Uso

```bash
# Conexão via URI, flags ou variáveis de ambiente padrão da libpq (PGHOST, PGPASSWORD, ~/.pgpass)
pgtriage postgresql://user@localhost:5432/meubanco
pgtriage --host db.interno -U app -d meubanco -W

# Rodar um subconjunto de checks
pgtriage --checks locks,long-transactions,slow-queries

# Gerar relatório Markdown para entregar ao cliente ou colar num ticket
pgtriage -d meubanco --format markdown -o relatorio.md

# JSON para scripts / pipelines de monitoramento
pgtriage -d meubanco --format json | jq '.overall'

# Listar checks disponíveis
pgtriage --list-checks
```

### Códigos de saída

Amigável para CI e cron:

| Código | Significado |
|---|---|
| `0` | Saudável (ou apenas achados informativos) |
| `1` | Warnings encontrados |
| `2` | Achados críticos (ex.: sessões bloqueadas) |
| `3` | Erro de conexão ou de uso |

Use `--exit-zero` quando quiser só o relatório, sem o veredito.

## Segurança

- **Somente leitura por construção** — a sessão define `default_transaction_read_only = on`;
  a ferramenta não consegue escrever nem por acidente.
- **Limitada** — toda query roda sob timeout (`--timeout`, padrão 30 s); um check nunca vai
  piorar um servidor que já está sofrendo.
- **Sem senha na linha de comando** — autenticação segue as convenções da libpq
  (`PGPASSWORD`, `~/.pgpass`, service files) ou prompt interativo via `-W`.

## Compatibilidade

- Python 3.9+
- PostgreSQL 10 a 17 (trata a renomeação de colunas do `pg_stat_statements` no PG 13)
- `pg_stat_statements` é opcional — o check degrada graciosamente quando ausente

## Licença

[MIT](LICENSE) — © Ruan Sampaio

---

Feito por **Ruan Sampaio** — desenvolvedor backend especializado em triagem de performance
PostgreSQL em sistemas ERP de grande porte.
