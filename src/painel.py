"""Do catálogo de métricas ao painel em abas, lendo só da gold.
 
Painel das viagens a serviço dos Institutos Federais do Nordeste. Importa a
consulta do src/catalogo.py, o mesmo catálogo do relatório, onde ficam todas as
métricas, as derivadas (a variação contra o ano anterior) inclusive. Calcula os
números de cada aba e grava painel/visoes.js, que o painel/painel.html lê. Nem
este arquivo nem a página escrevem uma fórmula de métrica: a métrica nova entra
no catálogo, e a página só desenha.
 
Como rodar, de dentro da pasta do projeto, depois do model.py:
 
    uv run python src/painel.py
 
e abrir painel/painel.html no navegador (com internet, para as bibliotecas de
gráfico).
 
Abas, uma pergunta de cada:
 
- Visão geral: as cinco métricas de CARTOES (src/catalogo.py) contra o ano anterior
- Institutos (P1): o custo médio por viagem difere entre institutos?
- Meses (P2): como o volume e o custo variam ao longo do ano?
- Duração (P3): a duração da viagem está associada ao custo?
 
Dependências: uv add duckdb pandas
"""
 
import json
from pathlib import Path
 
from catalogo import CARTOES, CATALOGO, consulta
 
DIR_PAINEL = Path("painel")
 
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
# Mesmos rótulos da coluna faixa_duracao da view do catálogo
ORDEM_FAIXAS = ["1", "2–3", "4–7", "8+"]
FAIXA_DESTAQUE = "4–7"  # a faixa que o título da aba Duração compara com a de 1 dia
 
 
def registros(df):
    """O DataFrame como lista de dicionários com tipos que o JSON aceita."""
    return json.loads(df.to_json(orient="records"))
 
 
def br(valor, casas=0):
    return f"{valor:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")
 
 
def seis_casas(x):
    """Arredonda todo número do arquivo a seis casas decimais.
 
    O DuckDB soma em paralelo, e a ordem da soma muda a última casa do ponto
    flutuante de uma execução para outra. Com o arredondamento, rodar de novo
    sobre a mesma gold grava o mesmo arquivo.
    """
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: seis_casas(v) for k, v in x.items()}
    if isinstance(x, list):
        return [seis_casas(v) for v in x]
    return x
 
 
# Daqui para baixo, só quando o arquivo é rodado (uv run python src/painel.py).
# Quem importa o arquivo recebe as funções, sem gravar nada.
if __name__ == "__main__":
 
    ANOS = sorted(int(a) for a in consulta("quantidade_viagens", ["ano"])["ano"])
    ATUAL = ANOS[-1]
    ANTERIOR = ATUAL - 1
    if ANTERIOR not in ANOS:
        raise SystemExit(f"A gold não tem {ANTERIOR}: sem ano anterior, a Visão geral não compara")
 
    # 1. Aba Visão geral: as métricas dos cartões contra o ano anterior e o gasto por mês
 
    # Uma consulta dá o valor de cada ano e a variação contra o ano anterior (YoY).
    por_ano = consulta(CARTOES + [f"{k}_yoy" for k in CARTOES], ["ano"]).set_index("ano")
    cartoes = {k: {"atual": float(por_ano.at[ATUAL, k]),
                   "anterior": float(por_ano.at[ANTERIOR, k]),
                   "variacao": float(por_ano.at[ATUAL, f"{k}_yoy"]),
                   "unidade": CATALOGO["metricas"][f"{k}_yoy"]["comparacao"]}
               for k in CARTOES}
 
    # Os 12 meses de cada ano, em ordem. Mês sem viagem vale zero e não some.
    gasto_mes = consulta("custo_total", ["ano", "mes"], f"ano IN ({ANTERIOR}, {ATUAL})")
    r = {(int(a), int(m)): float(v) for a, m, v in gasto_mes.itertuples(index=False)}
    mensal = [{"ano": a, "mes": m, "custo": r.get((a, m), 0.0)}
              for a in (ANTERIOR, ATUAL) for m in range(1, 13)]
    acima = sum(r.get((ATUAL, m), 0) > r.get((ANTERIOR, m), 0) for m in range(1, 13))
 
    # 2. Aba Institutos (P1): custo médio e número de viagens por instituto ----------
 
    institutos = consulta(["custo_medio", "quantidade_viagens"], ["ano", "instituto"])
    do_atual = institutos[institutos["ano"] == ATUAL].sort_values("custo_medio", ascending=False)
    topo, piso = do_atual.iloc[0], do_atual.iloc[-1]
    fator = topo.custo_medio / piso.custo_medio
    if (topo.instituto, piso.instituto) == ("IFBA", "IFS"):
        # A comparação IFBA/IFS é a hipótese P1 e tem métrica no catálogo: tem de coincidir
        razao = consulta("razao_custo_ifba_ifs", ["ano"]).set_index("ano").at[ATUAL, "razao_custo_ifba_ifs"]
        assert abs(float(razao) - fator) < 1e-6, "o título e o catálogo divergem na razão IFBA/IFS"
    do_anterior = institutos[institutos["ano"] == ANTERIOR].sort_values("custo_medio", ascending=False)
    mesmas_pontas = (do_anterior.iloc[0].instituto == topo.instituto
                     and do_anterior.iloc[-1].instituto == piso.instituto)
 
    # 3. Aba Meses (P2): viagens e custo médio por mês, nos dois anos ----------------
 
    meses = consulta(["quantidade_viagens", "custo_medio"], ["ano", "mes"],
                     f"ano IN ({ANTERIOR}, {ATUAL})")
    pico = meses[meses["ano"] == ATUAL].sort_values("quantidade_viagens", ascending=False).iloc[0]
    razao_nov = consulta("razao_volume_novembro", ["ano"]).set_index("ano")["razao_volume_novembro"]
    dif_inicio = consulta("diferenca_custo_inicio_ano", ["ano"]).set_index("ano")["diferenca_custo_inicio_ano"]
    dif = float(dif_inicio[ATUAL])
 
    # 4. Aba Duração (P3): mediana do custo por faixa de duração, viagens nacionais ---
 
    duracao = consulta(["custo_mediano_nacional", "quantidade_viagens_nacionais"],
                       ["ano", "faixa_duracao"], f"ano IN ({ANTERIOR}, {ATUAL})")
    razao_dur = consulta("razao_mediana_duracao", ["ano"]).set_index("ano")["razao_mediana_duracao"]
    medianas = {(int(a), f): float(v) for a, f, v, _ in duracao.itertuples(index=False)}
    cresce_sempre = all(
        all(medianas[(a, ORDEM_FAIXAS[i])] < medianas[(a, ORDEM_FAIXAS[i + 1])]
            for i in range(len(ORDEM_FAIXAS) - 1))
        for a in (ANTERIOR, ATUAL))
 
    # 5. O arquivo que o painel lê 
 
    # Os títulos dizem o achado e são escritos aqui, ao lado do número que os sustenta.
    visoes = {
        "ano": ATUAL, "anterior": ANTERIOR,
        "cartoes": cartoes,
        "mensal": mensal,
        "institutos": registros(institutos[institutos["ano"].isin([ANTERIOR, ATUAL])]),
        "destaque_instituto": [topo.instituto, piso.instituto],
        "meses": registros(meses),
        "duracao": registros(duracao),
        "ordem_faixas": ORDEM_FAIXAS,
        "destaque_faixa": FAIXA_DESTAQUE,
        "subtitulos": {
            "volume": f"Viagens por mês de início; o mês de pico de {ATUAL} foi {MESES[int(pico.mes) - 1]}, "
                      f"com {br(pico.quantidade_viagens)} viagens",
        },
        "titulos": {
            "mensal": (f"Em {ATUAL}, o gasto superou o de {ANTERIOR} em {acima} dos 12 meses" if acima >= 6
                       else f"Em {ATUAL}, o gasto ficou abaixo do de {ANTERIOR} em {12 - acima} dos 12 meses"),
            "instituto": f"O {topo.instituto} gasta R$ {br(topo.custo_medio)} por viagem, "
                         f"{br(fator, 1)} vezes o {piso.instituto}",
            "instituto_anos": (f"O {topo.instituto} tem o maior custo médio e o {piso.instituto} o menor nos dois anos"
                               if mesmas_pontas else
                               f"O instituto de maior e o de menor custo médio mudaram de {ANTERIOR} para {ATUAL}"),
            "volume": f"Novembro teve {br(razao_nov[ATUAL], 1)} vezes a média dos outros meses em {ATUAL}, "
                      f"contra {br(razao_nov[ANTERIOR], 1)} em {ANTERIOR}",
            "custo_mes": (f"Em janeiro e fevereiro de {ATUAL}, cada viagem custou R$ {br(abs(dif))} "
                          f"{'a menos' if dif < 0 else 'a mais'} que no resto do ano"),
            "duracao": f"Em {ATUAL}, a viagem nacional de 4 a 7 dias custa {br(razao_dur[ATUAL], 1)} vezes "
                       f"a mediana da de 1 dia ({br(razao_dur[ANTERIOR], 1)} em {ANTERIOR})",
            "duracao_anos": ("A mediana cresce a cada faixa de duração nos dois anos" if cresce_sempre
                             else "A ordem das medianas entre as faixas de duração muda de um ano para o outro"),
        },
    }
 
    DIR_PAINEL.mkdir(exist_ok=True)
    destino = DIR_PAINEL / "visoes.js"
    destino.write_text("window.VISOES = " + json.dumps(seis_casas(visoes), ensure_ascii=False)
                       + ";", encoding="utf-8")
 
    print(f"Gravado: {destino} ({destino.stat().st_size} bytes)")
    for k, v in cartoes.items():
        print(f"  {k:22} {ATUAL}: {br(v['atual'], 4):>16}   {ANTERIOR}: {br(v['anterior'], 4):>16}"
              f"   YoY: {br(v['variacao'], 1)} {v['unidade']}")
    for titulo in visoes["titulos"].values():
        print(f"  título: {titulo}")
    print(f"  {visoes['subtitulos']['volume']}")
 