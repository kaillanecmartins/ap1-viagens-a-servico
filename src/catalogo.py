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

# 1. Views da camada gold

# Granularidade: uma viagem identificada pelo id.

con.sql("""
    CREATE VIEW viagens AS
    SELECT
        f.id,
        f.num_pcdp,
        f.data_inicio,
        f.data_fim,
        d.ano,
        d.mes,
        i.sigla AS instituto,
        i.nome AS nome_instituto,
        c.tipo_viagem,
        c.situacao,
        c.urgencia_viagem,
        f.duracao_dias,

        CASE
            WHEN f.duracao_dias = 1 THEN '1'
            WHEN f.duracao_dias <= 3 THEN '2–3'
            WHEN f.duracao_dias <= 7 THEN '4–7'
            ELSE '8+'
        END AS faixa_duracao,

        f.valor_total_viagem,
        f.valor_total_diarias,
        f.valor_total_passagem,
        f.valor_total_devolucao,
        f.valor_total_restituicao,
        f.valor_total_taxa_agenciamento,
        f.valor_multa

    FROM 'data/gold/fato_viagem.parquet' f

    JOIN 'data/gold/dim_data.parquet' d
        ON d.data = f.data_inicio

    JOIN 'data/gold/dim_instituto.parquet' i
        USING (instituto_sk)

    JOIN 'data/gold/dim_classificacao_viagem.parquet' c
        USING (classificacao_sk)
""")

# Granularidade: ano, instituto, tipo e faixa de duração.

con.sql("""
    CREATE VIEW viagens_duracao AS
    SELECT
        f.ano,
        i.sigla AS instituto,
        i.nome AS nome_instituto,
        f.tipo_viagem,
        f.faixa_duracao,
        f.quantidade_viagens,
        f.total_dias,
        f.custo_total,
        f.custo_medio,
        f.custo_mediano

    FROM 'data/gold/fato_viagem_duracao.parquet' f

    JOIN 'data/gold/dim_instituto.parquet' i
        USING (instituto_sk)
""")

# 2. Declaração do catálogo

CATALOGO = {
    "fatos": {
        "viagens": {
            "granularidade": "uma viagem (id)",
            "dimensoes": [
                "ano",
                "mes",
                "instituto",
                "nome_instituto",
                "tipo_viagem",
                "situacao",
                "urgencia_viagem",
                "faixa_duracao",
                "duracao_dias"
            ]
        },

        "viagens_duracao": {
            "granularidade": (
                "um ano, instituto, tipo e faixa de duração"
            ),
            "dimensoes": [
                "ano",
                "instituto",
                "nome_instituto",
                "tipo_viagem",
                "faixa_duracao"
            ]
        }
    },

    "metricas": {}
}