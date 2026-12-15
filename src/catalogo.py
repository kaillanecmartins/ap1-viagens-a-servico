import re
import math
from pathlib import Path

import duckdb

DIR_GOLD = Path("data/gold")

TABELAS = (
    "fato_viagem",
    "fato_viagem_duracao",
    "dim_data",
    "dim_instituto",
    "dim_classificacao_viagem"
)

for tabela in TABELAS:
    arquivo = DIR_GOLD / f"{tabela}.parquet"

    if not arquivo.exists():
        raise SystemExit(
            f"Falta {tabela}: rode src/model.py "
            "antes do catálogo"
        )

con = duckdb.connect()