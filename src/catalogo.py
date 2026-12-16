"""Catálogo de métricas da gold: viagens a serviço dos Institutos Federais do Nordeste.

    uv run python src/catalogo.py

Objetivo de gestão: acompanhar os gastos com viagens a serviço e planejar os recursos.
"""

import math
import re
from pathlib import Path

import duckdb
import pandas as pd

DIR_GOLD = Path("data/gold")
TRUSTED = Path("data/trusted/viagens.parquet")
for tabela in ("fato_viagem", "fato_viagem_duracao", "dim_data",
               "dim_instituto", "dim_classificacao_viagem"):
    if not (DIR_GOLD / f"{tabela}.parquet").exists():
        raise SystemExit(f"Falta {tabela}: rode src/model.py antes do catálogo")
con = duckdb.connect()


def escalar(sql):
    return con.execute(sql).fetchall()[0][0]


def coluna(sql):
    return [linha[0] for linha in con.execute(sql).fetchall()]


# 1. Views: somente junções de muitos para um.
# Uma linha por viagem (id); ano e mês da data de início.
con.sql("""
    CREATE VIEW viagens AS
    SELECT f.id, f.num_pcdp, f.data_inicio, f.data_fim,
           d.ano, d.mes, i.sigla AS instituto, i.nome AS nome_instituto,
           c.tipo_viagem, c.situacao, c.urgencia_viagem, f.duracao_dias,
           CASE WHEN f.duracao_dias = 1 THEN '1'
                WHEN f.duracao_dias <= 3 THEN '2–3'
                WHEN f.duracao_dias <= 7 THEN '4–7' ELSE '8+' END AS faixa_duracao,
           f.valor_total_viagem, f.valor_total_diarias, f.valor_total_passagem,
           f.valor_total_devolucao, f.valor_total_restituicao,
           f.valor_total_taxa_agenciamento, f.valor_multa
    FROM 'data/gold/fato_viagem.parquet' f
    JOIN 'data/gold/dim_data.parquet' d ON d.data = f.data_inicio
    JOIN 'data/gold/dim_instituto.parquet' i USING (instituto_sk)
    JOIN 'data/gold/dim_classificacao_viagem.parquet' c USING (classificacao_sk)
""")
# Uma linha por ano, instituto, tipo e faixa de duração.
con.sql("""
    CREATE VIEW viagens_duracao AS
    SELECT f.ano, i.sigla AS instituto, i.nome AS nome_instituto,
           f.tipo_viagem, f.faixa_duracao, f.quantidade_viagens,
           f.total_dias, f.custo_total, f.custo_medio, f.custo_mediano
    FROM 'data/gold/fato_viagem_duracao.parquet' f
    JOIN 'data/gold/dim_instituto.parquet' i USING (instituto_sk)
""")


CATALOGO = {
    "fatos": {
        "viagens": {"granularidade": "uma viagem (id)",
                    "dimensoes": ["ano", "mes", "instituto", "nome_instituto",
                                  "tipo_viagem", "situacao", "urgencia_viagem",
                                  "faixa_duracao", "duracao_dias"]},
        "viagens_duracao": {"granularidade": "um ano, instituto, tipo e faixa de duração",
                            "dimensoes": ["ano", "instituto", "nome_instituto",
                                          "tipo_viagem", "faixa_duracao"]},
    },
    "metricas": {
        'custo_total': {'fato': 'viagens', 'formula': 'SUM(valor_total_viagem)', 'filtro': 'TRUE', 'kpi': True,
                        'nome': 'Custo total das viagens', 'objetivo': 'Acompanhamento dos recursos financeiros utilizados.', 'perguntas': 'P1, P2'},
        'quantidade_viagens': {'fato': 'viagens', 'formula': 'COUNT(*)', 'filtro': 'TRUE', 'kpi': True,
                               'nome': 'Quantidade de viagens', 'objetivo': 'Acompanhamento da demanda por viagens a serviço.', 'perguntas': 'P2'},
        'custo_medio': {'fato': 'viagens', 'formula': 'SUM(valor_total_viagem) / NULLIF(COUNT(*), 0)', 'filtro': 'TRUE', 'kpi': True,
                        'nome': 'Custo médio por viagem', 'objetivo': 'Acompanhamento do gasto médio e apoio às estimativas orçamentárias.', 'perguntas': 'P1, P2, P3'},
        'custo_mediano': {'fato': 'viagens', 'formula': 'MEDIAN(valor_total_viagem)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1, P3'},
        'total_dias': {'fato': 'viagens', 'formula': 'SUM(duracao_dias)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        'duracao_media': {'fato': 'viagens', 'formula': 'SUM(duracao_dias) / NULLIF(COUNT(*), 0)', 'filtro': 'TRUE', 'kpi': False,
                          'nome': 'Duração média das viagens', 'perguntas': 'P1, P3'},
        'custo_por_dia': {'fato': 'viagens', 'formula': 'SUM(valor_total_viagem) / NULLIF(SUM(duracao_dias), 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        'total_diarias': {'fato': 'viagens', 'formula': 'SUM(valor_total_diarias)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        'total_passagens': {'fato': 'viagens', 'formula': 'SUM(valor_total_passagem)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1'},
        'participacao_diarias': {'fato': 'viagens', 'formula': 'SUM(valor_total_diarias) / NULLIF(SUM(valor_total_viagem), 0)', 'filtro': 'TRUE', 'kpi': False,
                                 'nome': 'Participação das diárias no custo', 'perguntas': 'P3'},
        'participacao_passagens': {'fato': 'viagens', 'formula': 'SUM(valor_total_passagem) / NULLIF(SUM(valor_total_viagem), 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1'},
        'proporcao_com_passagem': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE valor_total_passagem > 0) / NULLIF(COUNT(*), 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1'},
        'proporcao_internacionais': {'fato': 'viagens', 'formula': "COUNT(*) FILTER (WHERE tipo_viagem = 'Internacional') / NULLIF(COUNT(*), 0)", 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1'},
        'custo_mediano_nacional': {'fato': 'viagens', 'formula': 'MEDIAN(valor_total_viagem)', 'filtro': "tipo_viagem = 'Nacional'", 'kpi': False, 'perguntas': 'P3'},
        'custo_medio_agregada': {'fato': 'viagens_duracao', 'formula': 'SUM(custo_total) / NULLIF(SUM(quantidade_viagens), 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        'quantidade_custo_zero': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE valor_total_viagem = 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1, P3'},
        'proporcao_custo_zero': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE valor_total_viagem = 0) / NULLIF(COUNT(*), 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1, P3'},
        'mediana_diarias': {'fato': 'viagens', 'formula': 'MEDIAN(valor_total_diarias)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        'quantidade_viagens_nacionais': {'fato': 'viagens', 'formula': "COUNT(*) FILTER (WHERE tipo_viagem = 'Nacional')", 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        # Comparações das hipóteses da exploração: população completa de cada ano.
        'razao_custo_ifba_ifs': {'fato': 'viagens', 'formula': "AVG(valor_total_viagem) FILTER (WHERE instituto = 'IFBA') / NULLIF(AVG(valor_total_viagem) FILTER (WHERE instituto = 'IFS'), 0)", 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        'razao_volume_novembro': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE mes = 11) / NULLIF(COUNT(*) FILTER (WHERE mes <> 11) / 11.0, 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P2', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        'diferenca_custo_inicio_ano': {'fato': 'viagens', 'formula': 'AVG(valor_total_viagem) FILTER (WHERE mes IN (1, 2)) - AVG(valor_total_viagem) FILTER (WHERE mes NOT IN (1, 2))', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P2', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        # A faixa vem da coluna faixa_duracao da view, para a definição existir num lugar só.
        'razao_mediana_duracao': {'fato': 'viagens', 'formula': "MEDIAN(valor_total_viagem) FILTER (WHERE faixa_duracao = '4–7') / NULLIF(MEDIAN(valor_total_viagem) FILTER (WHERE faixa_duracao = '1'), 0)", 'filtro': "tipo_viagem = 'Nacional'", 'kpi': False, 'perguntas': 'P3', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        "custo_total_yoy": {"base": "custo_total", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "quantidade_viagens_yoy": {"base": "quantidade_viagens", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "custo_medio_yoy": {"base": "custo_medio", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "duracao_media_yoy": {"base": "duracao_media", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "participacao_diarias_yoy": {"base": "participacao_diarias", "deslocamento_meses": 12, "comparacao": 'p.p.', "kpi": False},
    },
}

# Cartões da Visão geral (de 4 a 7, cada um comparado ao ano anterior). As três KPIs vêm
# primeiro; duração média e participação das diárias são métricas de apoio, não KPIs.
CARTOES = ['custo_total', 'quantidade_viagens', 'custo_medio', 'duracao_media', 'participacao_diarias']


def validar_catalogo():
    """Falha cedo se o catálogo estiver incompleto, em vez de assumir um padrão."""
    for fato, f in CATALOGO["fatos"].items():
        if not f.get("granularidade"):
            raise ValueError(f"{fato}: declare a granularidade")
    metricas = CATALOGO["metricas"]
    for nome, m in metricas.items():
        if "base" in m:
            if m["base"] not in metricas:
                raise ValueError(f"{nome}: base {m['base']} não existe")
            continue
        for campo in ("fato", "formula", "filtro", "kpi", "perguntas"):
            if campo not in m:
                raise ValueError(f"{nome}: falta '{campo}'")
        if m["fato"] not in CATALOGO["fatos"]:
            raise ValueError(f"{nome}: fato {m['fato']} não existe")
        if m["kpi"] and not m.get("objetivo"):
            raise ValueError(f"{nome}: KPI precisa de 'objetivo'")
        if m["kpi"] and nome not in CARTOES:
            raise ValueError(f"{nome}: KPI precisa estar na Visão geral (CARTOES)")
    for nome in CARTOES:
        if nome not in metricas or f"{nome}_yoy" not in metricas:
            raise ValueError(f"{nome}: cartão precisa de {nome}_yoy para a comparação com o ano anterior")
    if not 4 <= len(CARTOES) <= 7:
        raise ValueError(f"A Visão geral pede de 4 a 7 métricas; há {len(CARTOES)}")


validar_catalogo()


def sql_simples(metrica, agrupamento, recorte, nome):
    m = CATALOGO["metricas"][metrica]
    dimensoes = CATALOGO["fatos"][m["fato"]]["dimensoes"]
    dimensoes = m.get("dimensoes_permitidas", dimensoes)
    if not set(agrupamento) <= set(dimensoes):
        raise ValueError(f"{metrica} não se agrupa por {agrupamento}")
    if m.get("recorte_anual"):
        # Comparações específicas usam a população completa de cada ano.
        if list(agrupamento) != ["ano"] or recorte.strip().upper() != "TRUE":
            raise ValueError(f"{metrica}: use agrupamento=['ano'] sem recorte; selecione o ano no resultado")
        if con.execute("SELECT ano FROM viagens GROUP BY ano HAVING COUNT(DISTINCT mes) <> 12").fetchall():
            raise ValueError("Comparação anual exige presença dos 12 meses em cada ano")
    colunas = ", ".join([*agrupamento, f"{m['formula']} AS {nome}"])
    return f"""SELECT {colunas} FROM {m['fato']}
        WHERE ({m['filtro']}) AND ({recorte}) GROUP BY ALL"""


def sql_derivada(metrica, agrupamento, recorte):
    m = CATALOGO["metricas"][metrica]
    if "ano" not in agrupamento:
        raise ValueError(f"{metrica}: agrupe por ano e escolha a linha do período")
    if re.search(r"\b(ano|mes)\b", recorte):
        raise ValueError(f"{metrica}: o período vai no agrupamento, e não no recorte; escolha a linha depois")
    if m["deslocamento_meses"] % 12 != 0 and "mes" not in agrupamento:
        raise ValueError(f"{metrica}: agrupe também por mes")
    periodo = "ano * 12 + mes" if "mes" in agrupamento else "ano * 12"
    outras = [d for d in agrupamento if d not in ("ano", "mes")]
    juncao = " AND ".join([f"ant.periodo = atual.periodo - {m['deslocamento_meses']}",
                           *[f"ant.{d} = atual.{d}" for d in outras]])
    if m["comparacao"] == "p.p.":
        variacao = "100 * (atual.v - ant.v)"
    else:
        variacao = "100 * (atual.v / NULLIF(ant.v, 0) - 1)"
    colunas = ", ".join([f"atual.{d}" for d in agrupamento] + [f"{variacao} AS {metrica}"])
    return f"""WITH b AS (SELECT *, {periodo} AS periodo
                         FROM ({sql_simples(m['base'], agrupamento, recorte, 'v')}))
        SELECT {colunas} FROM b atual LEFT JOIN b ant ON {juncao}"""


def consulta(metricas, agrupamento=(), recorte="TRUE"):
    if isinstance(metricas, str):
        metricas = [metricas]
    partes = []
    for metrica in metricas:
        if "base" in CATALOGO["metricas"][metrica]:
            partes.append(f"({sql_derivada(metrica, agrupamento, recorte)})")
        else:
            partes.append(f"({sql_simples(metrica, agrupamento, recorte, metrica)})")
    juncao = " NATURAL JOIN " if agrupamento else " CROSS JOIN "
    resultado = con.sql("SELECT * FROM " + juncao.join(partes) + " ORDER BY ALL").df()
    if agrupamento or len(metricas) > 1:
        return resultado
    return resultado[metricas[0]].item()


# 3. Conferências. A primeira (conferir) só olha a gold por outro caminho; a segunda
# (conferir_trusted) recalcula tudo na trusted, com pandas: outra fonte e outro motor.
REFERENCIAS = {
    'custo_total': ('SUM(valor_total_viagem)', 'TRUE'),
    'quantidade_viagens': ('COUNT(*)', 'TRUE'),
    'custo_medio': ('AVG(valor_total_viagem)', 'TRUE'),
    'custo_mediano': ('MEDIAN(valor_total_viagem)', 'TRUE'),
    'total_dias': ('SUM(duracao_dias)', 'TRUE'),
    'duracao_media': ('AVG(duracao_dias)', 'TRUE'),
    'custo_por_dia': ('SUM(valor_total_viagem) / NULLIF(SUM(duracao_dias), 0)', 'TRUE'),
    'total_diarias': ('SUM(valor_total_diarias)', 'TRUE'),
    'total_passagens': ('SUM(valor_total_passagem)', 'TRUE'),
    'participacao_diarias': ('SUM(valor_total_diarias) / NULLIF(SUM(valor_total_viagem), 0)', 'TRUE'),
    'participacao_passagens': ('SUM(valor_total_passagem) / NULLIF(SUM(valor_total_viagem), 0)', 'TRUE'),
    'proporcao_com_passagem': ('AVG(CASE WHEN valor_total_passagem > 0 THEN 1.0 ELSE 0.0 END)', 'TRUE'),
    'proporcao_internacionais': ("AVG(CASE WHEN tipo_viagem = 'Internacional' THEN 1.0 ELSE 0.0 END)", 'TRUE'),
    'custo_mediano_nacional': ('MEDIAN(valor_total_viagem)', "tipo_viagem = 'Nacional'"),
    'custo_medio_agregada': ('AVG(valor_total_viagem)', 'TRUE'),
    'quantidade_custo_zero': ('SUM(CASE WHEN valor_total_viagem = 0 THEN 1 ELSE 0 END)', 'TRUE'),
    'proporcao_custo_zero': ('AVG(CASE WHEN valor_total_viagem = 0 THEN 1.0 ELSE 0.0 END)', 'TRUE'),
    'mediana_diarias': ('MEDIAN(valor_total_diarias)', 'TRUE'),
    'quantidade_viagens_nacionais': ("SUM(CASE WHEN tipo_viagem = 'Nacional' THEN 1 ELSE 0 END)", 'TRUE'),
}


def conferir_valor(nome, obtido, esperado):
    if esperado is None or (isinstance(esperado, float) and math.isnan(esperado)):
        assert obtido is None or math.isnan(float(obtido)), nome
    else:
        tolerancia = 1e-8 if nome.startswith(("participacao", "proporcao", "quantidade")) or nome.endswith("_yoy") else 0.01
        assert obtido is not None and abs(float(obtido) - float(esperado)) < tolerancia, (
            f"{nome}: catálogo={obtido}, referência={esperado}")


def conferir():
    fonte = """(SELECT f.*, year(data_inicio) AS ano, month(data_inicio) AS mes,
        (SELECT i.sigla FROM 'data/gold/dim_instituto.parquet' i
         WHERE i.instituto_sk = f.instituto_sk) AS instituto,
        (SELECT c.tipo_viagem FROM 'data/gold/dim_classificacao_viagem.parquet' c
         WHERE c.classificacao_sk = f.classificacao_sk) AS tipo_viagem
        FROM 'data/gold/fato_viagem.parquet' f)"""
    for fato, arquivo in (("viagens", "fato_viagem"),
                          ("viagens_duracao", "fato_viagem_duracao")):
        assert escalar(f"SELECT COUNT(*) FROM {fato}") == escalar(
            f"SELECT COUNT(*) FROM 'data/gold/{arquivo}.parquet'"), fato
    anos = coluna(f"SELECT DISTINCT ano FROM {fonte} ORDER BY ano")
    valores = {}
    for nome, (expressao, filtro) in REFERENCIAS.items():
        esperado = escalar(f"SELECT {expressao} FROM {fonte} WHERE {filtro}")
        conferir_valor(nome, consulta(nome), esperado)
        valores[nome] = {}
        for ano in anos:
            esperado = escalar(f"SELECT {expressao} FROM {fonte} WHERE ({filtro}) AND ano = {ano}")
            conferir_valor(nome, consulta(nome, recorte=f"ano = {ano}"), esperado)
            valores[nome][ano] = esperado
        print(f"  {nome}: conferida (total e por ano)")
    for nome, m in CATALOGO["metricas"].items():
        if "base" not in m:
            continue
        base = valores[m["base"]]
        resultado = consulta(nome, ["ano"]).set_index("ano")
        for ano in anos:
            atual, anterior = base[ano], base.get(ano - 1)
            esperado = None
            if atual is not None and anterior is not None:
                if m["comparacao"] == "p.p.":
                    esperado = 100 * (atual - anterior)
                elif anterior != 0:
                    esperado = 100 * (atual / anterior - 1)
            conferir_valor(nome, resultado.at[ano, nome], esperado)
        print(f"  {nome}: conferida contra os valores anuais")
    print(f"Catálogo conferido contra a própria gold: {len(CATALOGO['metricas'])} métricas.")


def conferir_trusted():
    """Recalcula as métricas na trusted (pandas) e compara com o catálogo, em todos os anos."""
    if not TRUSTED.exists():
        print(f"AVISO: {TRUSTED} não existe; conferência contra a trusted não feita.")
        return
    t = pd.read_parquet(TRUSTED)
    t["ano"] = t["dataInicioAfastamento"].dt.year
    t["mes"] = t["dataInicioAfastamento"].dt.month
    t["dias"] = (t["dataFimAfastamento"] - t["dataInicioAfastamento"]).dt.days + 1

    def metricas(g):
        v, d, p = g["valorTotalViagem"], g["valorTotalDiarias"], g["valorTotalPassagem"]
        nacional = g["tipoViagem"] == "Nacional"
        return {
            "custo_total": v.sum(), "quantidade_viagens": len(g), "custo_medio": v.mean(),
            "custo_mediano": v.median(), "total_dias": g["dias"].sum(), "duracao_media": g["dias"].mean(),
            "custo_por_dia": v.sum() / g["dias"].sum(), "total_diarias": d.sum(), "total_passagens": p.sum(),
            "participacao_diarias": d.sum() / v.sum(), "participacao_passagens": p.sum() / v.sum(),
            "proporcao_com_passagem": (p > 0).mean(),
            "proporcao_internacionais": (g["tipoViagem"] == "Internacional").mean(),
            "custo_mediano_nacional": v[nacional].median(), "custo_medio_agregada": v.mean(),
            "quantidade_custo_zero": int((v == 0).sum()), "proporcao_custo_zero": (v == 0).mean(),
            "mediana_diarias": d.median(), "quantidade_viagens_nacionais": int(nacional.sum()),
        }

    for rotulo, g in [("total", t), *t.groupby("ano")]:
        recorte = "TRUE" if rotulo == "total" else f"ano = {rotulo}"
        for nome, esperado in metricas(g).items():
            conferir_valor(nome, consulta(nome, recorte=recorte), esperado)
    print(f"  {len(metricas(t))} métricas simples conferidas contra a trusted (total e por ano)")

    for ano, g in t.groupby("ano"):
        v = g["valorTotalViagem"]
        novembro = int((g["mes"] == 11).sum())
        nac = g[g["tipoViagem"] == "Nacional"]
        esperado = {
            "razao_custo_ifba_ifs": v[g["orgao.sigla"] == "IFBA"].mean() / v[g["orgao.sigla"] == "IFS"].mean(),
            "razao_volume_novembro": novembro / ((len(g) - novembro) / 11),
            "diferenca_custo_inicio_ano": v[g["mes"] <= 2].mean() - v[g["mes"] > 2].mean(),
            "razao_mediana_duracao": (nac.loc[nac["dias"].between(4, 7), "valorTotalViagem"].median()
                                      / nac.loc[nac["dias"] == 1, "valorTotalViagem"].median()),
        }
        for nome, valor in esperado.items():
            obtido = consulta(nome, ["ano"]).set_index("ano").at[ano, nome]
            conferir_valor(nome, obtido, valor)
    print("  4 comparações anuais conferidas contra a trusted")
    print("Catálogo conferido contra a trusted.")


def conferir_relatorio():
    """Conferência da coleta documentada em 12/12/2026; roda só se a coleta for essa."""
    if consulta("quantidade_viagens") != 47357:
        print("Coleta diferente da documentada no relatório; referências do relatório não conferidas.")
        return
    referencias = [
        ("quantidade_viagens", "ano = 2024", 22419),
        ("quantidade_viagens", "ano = 2025", 24938),
        ("quantidade_custo_zero", "ano = 2025", 303),
        ("quantidade_viagens_nacionais", "ano = 2025", 24854),
        ("custo_medio", "ano = 2025 AND instituto = 'IFBA'", 1793.46),
        ("custo_medio", "ano = 2025 AND instituto = 'IFS'", 550.60),
        ("quantidade_viagens", "ano = 2025 AND mes = 11", 3210),
        ("quantidade_viagens", "ano = 2025 AND mes = 10", 3229),
    ]
    for faixa, quantidade, custo, diarias in [("1", 7255, 122.05, 122.05),
            ("2–3", 10293, 597.50, 591.60), ("4–7", 7055, 1500.59, 1378.86),
            ("8+", 251, 3054.26, 2622.75)]:
        recorte = f"ano = 2025 AND tipo_viagem = 'Nacional' AND faixa_duracao = '{faixa}'"
        referencias.extend([("quantidade_viagens", recorte, quantidade),
                            ("custo_mediano_nacional", recorte, custo),
                            ("mediana_diarias", recorte, diarias)])
    for nome, recorte, esperado in referencias:
        conferir_valor(nome, consulta(nome, recorte=recorte), esperado)
    for nome, esperado in [("razao_custo_ifba_ifs", 3.26),
                            ("razao_volume_novembro", 1.63),
                            ("diferenca_custo_inicio_ano", -315.76),
                            ("razao_mediana_duracao", 12.29)]:
        obtido = consulta(nome, ["ano"]).set_index("ano").at[2025, nome]
        conferir_valor(nome, obtido, esperado)
    print("Referências do relatório da Etapa 3 conferidas.")


if __name__ == "__main__":
    conferir()
    conferir_trusted()
    conferir_relatorio()