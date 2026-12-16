import re
import math
from pathlib import Path
import duckdb

DIR_GOLD = Path("data/gold")
for tabela in ("fato_viagem", "fato_viagem_duracao", "dim_data",
               "dim_instituto", "dim_classificacao_viagem"):
    if not (DIR_GOLD / f"{tabela}.parquet").exists():
        raise SystemExit(f"Falta {tabela}: rode src/model.py antes do catálogo")
con = duckdb.connect()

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

# 2. Definições. Objetivo de gestão proposto: acompanhar gastos e planejar recursos.
# KPI é uma escolha da gestão, não uma propriedade matemática da métrica.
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
        'custo_total': {'fato': 'viagens', 'formula': 'SUM(valor_total_viagem)', 'kpi': True, 'perguntas': 'P1, P2'},
        'quantidade_viagens': {'fato': 'viagens', 'formula': 'COUNT(*)', 'kpi': True, 'perguntas': 'P2'},
        'custo_medio': {'fato': 'viagens', 'formula': 'SUM(valor_total_viagem) / NULLIF(COUNT(*), 0)', 'kpi': True, 'perguntas': 'P1, P2, P3'},
        'custo_mediano': {'fato': 'viagens', 'formula': 'MEDIAN(valor_total_viagem)', 'kpi': False, 'perguntas': 'P1, P3'},
        'total_dias': {'fato': 'viagens', 'formula': 'SUM(duracao_dias)', 'kpi': False, 'perguntas': 'P3'},
        'duracao_media': {'fato': 'viagens', 'formula': 'SUM(duracao_dias) / NULLIF(COUNT(*), 0)', 'kpi': False, 'perguntas': 'P1, P3'},
        'custo_por_dia': {'fato': 'viagens', 'formula': 'SUM(valor_total_viagem) / NULLIF(SUM(duracao_dias), 0)', 'kpi': False, 'perguntas': 'P3'},
        'total_diarias': {'fato': 'viagens', 'formula': 'SUM(valor_total_diarias)', 'kpi': False, 'perguntas': 'P3'},
        'total_passagens': {'fato': 'viagens', 'formula': 'SUM(valor_total_passagem)', 'kpi': False, 'perguntas': 'P1'},
        'participacao_diarias': {'fato': 'viagens', 'formula': 'SUM(valor_total_diarias) / NULLIF(SUM(valor_total_viagem), 0)', 'kpi': False, 'perguntas': 'P3'},
        'participacao_passagens': {'fato': 'viagens', 'formula': 'SUM(valor_total_passagem) / NULLIF(SUM(valor_total_viagem), 0)', 'kpi': False, 'perguntas': 'P1'},
        'proporcao_com_passagem': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE valor_total_passagem > 0) / NULLIF(COUNT(*), 0)', 'kpi': False, 'perguntas': 'P1'},
        'proporcao_internacionais': {'fato': 'viagens', 'formula': "COUNT(*) FILTER (WHERE tipo_viagem = 'Internacional') / NULLIF(COUNT(*), 0)", 'kpi': False, 'perguntas': 'P1'},
        'custo_mediano_nacional': {'fato': 'viagens', 'formula': 'MEDIAN(valor_total_viagem)', 'kpi': False, 'perguntas': 'P3', 'filtro': "tipo_viagem = 'Nacional'"},
        'custo_medio_agregada': {'fato': 'viagens_duracao', 'formula': 'SUM(custo_total) / NULLIF(SUM(quantidade_viagens), 0)', 'kpi': False, 'perguntas': 'P3'},
        'quantidade_custo_zero': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE valor_total_viagem = 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1, P3'},
        'proporcao_custo_zero': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE valor_total_viagem = 0) / NULLIF(COUNT(*), 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1, P3'},
        'mediana_diarias': {'fato': 'viagens', 'formula': 'MEDIAN(valor_total_diarias)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        'quantidade_viagens_nacionais': {'fato': 'viagens', 'formula': "COUNT(*) FILTER (WHERE tipo_viagem = 'Nacional')", 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P3'},
        'razao_custo_ifba_ifs': {'fato': 'viagens', 'formula': "AVG(valor_total_viagem) FILTER (WHERE instituto = 'IFBA') / NULLIF(AVG(valor_total_viagem) FILTER (WHERE instituto = 'IFS'), 0)", 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P1', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        'razao_volume_novembro': {'fato': 'viagens', 'formula': 'COUNT(*) FILTER (WHERE mes = 11) / NULLIF(COUNT(*) FILTER (WHERE mes <> 11) / 11.0, 0)', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P2', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        'diferenca_custo_inicio_ano': {'fato': 'viagens', 'formula': 'AVG(valor_total_viagem) FILTER (WHERE mes IN (1, 2)) - AVG(valor_total_viagem) FILTER (WHERE mes NOT IN (1, 2))', 'filtro': 'TRUE', 'kpi': False, 'perguntas': 'P2', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        'razao_mediana_duracao': {'fato': 'viagens', 'formula': 'MEDIAN(valor_total_viagem) FILTER (WHERE duracao_dias BETWEEN 4 AND 7) / NULLIF(MEDIAN(valor_total_viagem) FILTER (WHERE duracao_dias = 1), 0)', 'filtro': "tipo_viagem = 'Nacional'", 'kpi': False, 'perguntas': 'P3', 'dimensoes_permitidas': ['ano'], 'recorte_anual': True},
        "custo_total_yoy": {"base": "custo_total", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "quantidade_viagens_yoy": {"base": "quantidade_viagens", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "custo_medio_yoy": {"base": "custo_medio", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "duracao_media_yoy": {"base": "duracao_media", "deslocamento_meses": 12, "comparacao": '%', "kpi": False},
        "participacao_diarias_yoy": {"base": "participacao_diarias", "deslocamento_meses": 12, "comparacao": 'p.p.', "kpi": False},
    },
}

# Ausência de filtro permanente é declarada explicitamente.
for definicao in CATALOGO["metricas"].values():
    if "base" not in definicao:
        definicao.setdefault("filtro", "TRUE")

CARTOES = ['custo_total', 'quantidade_viagens', 'custo_medio', 'duracao_media', 'participacao_diarias']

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
        if con.sql("SELECT ano FROM viagens GROUP BY ano HAVING COUNT(DISTINCT mes) <> 12").fetchall():
            raise ValueError("Comparação anual exige presença dos 12 meses em cada ano")
    colunas = ", ".join([*agrupamento, f"{m['formula']} AS {nome}"])
    return f"""SELECT {colunas} FROM {m['fato']}
        WHERE ({m.get('filtro', 'TRUE')}) AND ({recorte}) GROUP BY ALL"""


def sql_derivada(metrica, agrupamento, recorte):
    # A variação se pede com o tempo no agrupamento, nunca no recorte: com o
    # recorte "ano = 2025", o ano anterior sairia da conta antes da comparação.
    m = CATALOGO["metricas"][metrica]
    assert "ano" in agrupamento, f"{metrica}: agrupe por ano e escolha a linha do período"
    assert not re.search(r"\b(ano|mes)\b", recorte), (
        f"{metrica}: o período vai no agrupamento, e não no recorte; escolha a linha depois")
    assert m["deslocamento_meses"] % 12 == 0 or "mes" in agrupamento, (
        f"{metrica}: agrupe também por mes")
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


# 3. Conferência independente: fato atômica sem as views do catálogo.
# A fato foi conferida contra a trusted no model.py. Aqui verificamos também
# os recortes anuais e as derivadas, sem fixar números de uma única coleta.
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
    # Referência direta: a classificação é consultada por chave, sem usar a view.
    fonte = """(SELECT f.*, year(data_inicio) AS ano, month(data_inicio) AS mes,
        (SELECT i.sigla FROM 'data/gold/dim_instituto.parquet' i
         WHERE i.instituto_sk = f.instituto_sk) AS instituto,
        (SELECT c.tipo_viagem FROM 'data/gold/dim_classificacao_viagem.parquet' c
         WHERE c.classificacao_sk = f.classificacao_sk) AS tipo_viagem
        FROM 'data/gold/fato_viagem.parquet' f)"""
    for fato, arquivo in (("viagens", "fato_viagem"),
                          ("viagens_duracao", "fato_viagem_duracao")):
        assert con.sql(f"SELECT COUNT(*) FROM {fato}").fetchone()[0] == con.sql(
            f"SELECT COUNT(*) FROM 'data/gold/{arquivo}.parquet'").fetchone()[0], fato
    anos = [r[0] for r in con.sql(f"SELECT DISTINCT ano FROM {fonte} ORDER BY ano").fetchall()]
    valores = {}
    for nome, (expressao, filtro) in REFERENCIAS.items():
        esperado = con.sql(f"SELECT {expressao} FROM {fonte} WHERE {filtro}").fetchone()[0]
        conferir_valor(nome, consulta(nome), esperado)
        valores[nome] = {}
        for ano in anos:
            esperado = con.sql(f"SELECT {expressao} FROM {fonte} WHERE ({filtro}) AND ano = {ano}").fetchone()[0]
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
    # Referências independentes para as quatro comparações anuais.
    def agregado(ano, expressao, filtro):
        return con.sql(f"SELECT {expressao} FROM {fonte} WHERE ano = {ano} AND ({filtro})").fetchone()[0]

    def razao(a, b):
        return None if a is None or b in (None, 0) else float(a) / float(b)

    for nome in ("razao_custo_ifba_ifs", "razao_volume_novembro",
                 "diferenca_custo_inicio_ano", "razao_mediana_duracao"):
        resultado = consulta(nome, ["ano"]).set_index("ano")
        for ano in anos:
            if nome == "razao_custo_ifba_ifs":
                esperado = razao(agregado(ano, "AVG(valor_total_viagem)", "instituto = 'IFBA'"),
                                 agregado(ano, "AVG(valor_total_viagem)", "instituto = 'IFS'"))
            elif nome == "razao_volume_novembro":
                esperado = razao(agregado(ano, "COUNT(*)", "mes = 11"),
                                 agregado(ano, "COUNT(*)", "mes <> 11") / 11)
            elif nome == "diferenca_custo_inicio_ano":
                a = agregado(ano, "AVG(valor_total_viagem)", "mes IN (1, 2)")
                b = agregado(ano, "AVG(valor_total_viagem)", "mes NOT IN (1, 2)")
                esperado = None if a is None or b is None else a - b
            else:
                esperado = razao(agregado(ano, "MEDIAN(valor_total_viagem)", "tipo_viagem = 'Nacional' AND duracao_dias BETWEEN 4 AND 7"),
                                 agregado(ano, "MEDIAN(valor_total_viagem)", "tipo_viagem = 'Nacional' AND duracao_dias = 1"))
            conferir_valor(nome, resultado.at[ano, nome], esperado)
        print(f"  {nome}: conferida por ano")
    print(f"Catálogo conferido: {len(CATALOGO['metricas'])} métricas.")


def conferir_relatorio():
    """Conferência da coleta documentada em 12/12/2026; não usar para outra coleta."""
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
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conferir-relatorio", action="store_true")
    args = parser.parse_args()
    conferir()
    if args.conferir_relatorio:
        conferir_relatorio()
