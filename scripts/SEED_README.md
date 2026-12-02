# Seed completo (CEMAA)

Este script popula o SQLite com dados realistas de **5+ anos** para o runtime atual (`app.py` + `sqlite3`).

## Como rodar

Exemplo padrão (5.5 anos, escala medium):

```bash
python scripts/seed_fake_data.py --db banco.db --years 5.5 --scale medium --seed 1234 --truncate
```

Outros exemplos:

```bash
# Modo pequeno
python scripts/seed_fake_data.py --db banco.db --years 5.5 --scale small --seed 1234 --truncate

# Modo grande
python scripts/seed_fake_data.py --db banco.db --years 5.5 --scale large --seed 1234 --truncate
```

## Flags
- `--db PATH`: caminho do banco (default: `banco.db`).
- `--years N`: janela de tempo (ex.: `5.5` anos).
- `--scale small|medium|large`: volume de dados.
- `--seed 1234`: reprodutibilidade.
- `--truncate`: limpa tabelas (mantendo `usuarios`, `species`, `unidades_medida`).
- `--dry-run`: valida schema e sai sem inserir dados.

## Reset/backup
- Faça backup antes de rodar: `cp banco.db backups/banco_YYYYMMDD_HHMMSS.db`
- Use `--truncate` para começar com base limpa (sem apagar `usuarios/species/unidades`).

## Performance
- Inserções em lote (`executemany`) e transações reduzidas.
- PRAGMAs de performance (WAL, temp_store) ativados durante o seed.

## Observações
- O schema atual (`animais.cpf`) é **único**; portanto, múltiplos animais do mesmo tutor só são possíveis se essa constraint for removida.
- O script lê o schema dinamicamente e ignora colunas/tabelas inexistentes.
- O runtime oficial é `app.py` (SQLite). Não é usado SQLAlchemy no seed.
