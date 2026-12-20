"""Confere, na parte guardada (2025), as hipoteses P1-P3 da exploracao (2024).

Roda depois do transform.py e le so a camada trusted:

    uv run python src/analise.py

A exploracao (analises/exploracao.qmd) usou 2024. O ano de 2025 ficou guardado
para esta conferencia. O ano de cada viagem e o da data de inicio, como na
exploracao e no model.py.

Ordem (aula de Analise):

1. LIMITES      antes de qualquer calculo, cada comparacao tem escrita aqui a
                menor diferenca que mudaria a conclusao, com o motivo. Os
                limites sao os das previsoes do Bloco 7 da exploracao, fixadas
                com os dados de 2024, antes de olhar 2025
2. estimativas  o valor de cada comparacao em 2025 (e em 2024, so para referencia)
3. bootstrap    IC de 95% e p-valor das comparacoes de intervalo, com semente fixa
4. veredito     duas familias de comparacao, como na aula 10:

                (a) intervalo: IC de 95% inteiro do lado previsto do limite
                    -> confirmada; inteiro do outro lado -> nao confirmada;
                    cruzando o limite -> os dados nao decidem
                (b) ordem: a previsao e sobre quem fica em primeiro ou em
                    ultimo, e a aula manda verificar se a mesma ordem se
                    repetiu, com p combinatorio (1/11, 1/12, 1/24), sem
                    bootstrap. Ordem repetida -> confirmada; nao repetida ->
                    nao confirmada; empate -> os dados nao decidem

                Uma hipotese com varias condicoes e confirmada se todas forem
                confirmadas; nao confirmada se alguma nao for; senao, os dados
                nao decidem.

Bootstrap: reamostra as viagens de 2025 com reposicao e recalcula todas as
estatisticas de uma vez. Cada viagem conta como uma unidade: em 2025 ha 24.937
numeros de PCDP para 24.938 viagens (um unico processo com duas viagens), entao
tratar as viagens como independentes e defensavel nesta base.

p-valor das comparacoes de intervalo: H0 = a estatistica e igual ao limite. Sai
da inversao do IC bootstrap (bicaudal). Assim, p < 0,05 equivale a um IC de 95%
que nao contem o limite. Com N_BOOT reamostras, o menor p mostravel e 1/N_BOOT.

Dependencias: pandas e numpy (ja no projeto).
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# Saida redirecionada (arquivo ou pipe) em UTF-8, para o texto acentuado nao
# depender da pagina de codigo do Windows. No console, o Python ja escreve
# direto pela API Unicode do terminal.
if not sys.stdout.isatty():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # stdout sem reconfigure: segue como esta
        pass

RAIZ = Path(__file__).resolve().parent.parent
TRUSTED = RAIZ / "data" / "trusted" / "viagens.parquet"

SEED = 20261207  # semente fixa: duas execucoes dao os mesmos numeros
N_BOOT = 10_000  # reamostras do bootstrap
CONFIANCA = 0.95

ANO_EXPLORACAO = 2024
ANO_GUARDADO = 2025

# Faixas de duracao da exploracao e do model.py
FAIXAS = ("1", "2-3", "4-7", "8+")

MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


# ---------------------------------------------------------------------------
# 1. LIMITES: escritos antes de qualquer calculo
# ---------------------------------------------------------------------------
#
# Para cada comparacao: o limite (a menor diferenca que mudaria a conclusao),
# o lado em que a previsao diz que o valor vai ficar, o criterio de veredito e
# o motivo do limite.
#
# criterio="intervalo" -> decide pelo IC de 95% (Bloco 7)
# criterio="ordem"     -> decide pela repeticao da ordem, com p combinatorio
#                         (aula 10); o limite 0 continua sendo a menor
#                         diferenca que muda a decisao
# confirmar_igual / negar_igual seguem a letra do Bloco 7 ("igual ou acima",
# "igual ou abaixo") nas condicoes em que ele escreve a igualdade.


@dataclass(frozen=True)
class Limite:
    hipotese: str
    chave: str  # nome da estatistica calculada em estatisticas()
    condicao: str
    lado: str  # "acima", "abaixo" ou "entre"
    valor: float | tuple[float, float]
    unidade: str
    motivo: str
    criterio: str = "intervalo"
    combinatorio: float | None = None
    confirmar_igual: bool = False
    negar_igual: bool = False


LIMITES = (
    # P1: custo medio por instituto
    Limite(
        "P1", "ifba_menos_maior_rival",
        "(a) IFBA tem o maior custo médio: média do IFBA - maior média entre os outros 10",
        "acima", 0.0, "R$",
        "A previsão é sobre a ordem: qualquer diferença acima de zero mantém o "
        "IFBA em primeiro; abaixo de zero, outro instituto passa a ter o maior "
        "custo médio e é ele que precisaria ser investigado. Em 2024 a "
        "diferença foi de R$ 309,36.",
        criterio="ordem", combinatorio=1 / 11,
    ),
    Limite(
        "P1", "menor_rival_menos_ifs",
        "(b) IFS tem o menor custo médio: menor média entre os outros 10 - média do IFS",
        "acima", 0.0, "R$",
        "A previsão é sobre a outra ponta da ordem: qualquer diferença acima "
        "de zero mantém o IFS em último; abaixo de zero, outro instituto passa "
        "a ter o menor custo médio. Em 2024 a diferença foi de R$ 234,31.",
        criterio="ordem", combinatorio=1 / 11,
    ),
    Limite(
        "P1", "razao_ifba_ifs",
        "(c) custo médio do IFBA / custo médio do IFS",
        "acima", 2.0, "vezes",
        "Até o dobro, a diferença cabe nas variações de duração, passagem e "
        "destino vistas entre institutos em 2024 e não justificaria tratar o "
        "IFBA à parte no planejamento de gastos; acima do dobro, sim. Em 2024 "
        "a razão foi 3,18. O Bloco 7 manda considerar não confirmada também a "
        "razão igual ou abaixo de 2.",
        negar_igual=True,
    ),
    # P2: variacao mensal
    Limite(
        "P2", "nov_menos_maior_outro",
        "(a) novembro tem mais viagens: viagens de novembro - maior mês entre os outros 11",
        "acima", 0.0, "viagens",
        "A previsão é sobre a ordem: qualquer diferença acima de zero mantém "
        "novembro como o mês de pico em 2025. Em 2024 novembro ficou 1.619 "
        "viagens à frente do segundo mês.",
        criterio="ordem", combinatorio=1 / 12,
    ),
    Limite(
        "P2", "razao_nov_media_outros",
        "(b) viagens de novembro / média mensal dos outros 11 meses",
        "acima", 2.0, "vezes",
        "Um pico de pelo menos o dobro da média pediria reforço de orçamento e "
        "de equipe em novembro; abaixo disso, o planejamento mensal comum "
        "absorve a demanda. Em 2024 a razão foi 2,50. O Bloco 7 manda "
        "confirmar também a razão igual a 2.",
        confirmar_igual=True,
    ),
    Limite(
        "P2", "menor_outro_menos_jan",
        "(c) janeiro tem menos viagens: menor mês entre os outros 11 - viagens de janeiro",
        "acima", 0.0, "viagens",
        "A previsão é sobre a ordem: qualquer diferença acima de zero mantém "
        "janeiro como o mês de menor movimento. Em 2024 janeiro ficou 640 "
        "viagens atrás do segundo menor mês.",
        criterio="ordem", combinatorio=1 / 12,
    ),
    Limite(
        "P2", "custo_janfev_menos_outros",
        "(d) custo médio de jan-fev - custo médio dos outros 10 meses",
        "abaixo", 0.0, "R$",
        "A previsão só diz que janeiro e fevereiro custam menos; qualquer "
        "diferença abaixo de zero a sustenta. Em 2024 a diferença foi de "
        "-R$ 559,92.",
    ),
    # P3: duracao x custo, viagens nacionais
    Limite(
        "P3", "mediana_2a3_menos_1",
        "(a1) mediana do custo em 2-3 dias - mediana em 1 dia (nacionais)",
        "acima", 0.0, "R$",
        "Primeiro passo da ordem prevista: a mediana de 1 dia tem de ficar "
        "abaixo da de 2-3 dias. Em 2024 a diferença foi de R$ 531,22.",
        criterio="ordem", combinatorio=1 / 24,
    ),
    Limite(
        "P3", "mediana_4a7_menos_2a3",
        "(a2) mediana do custo em 4-7 dias - mediana em 2-3 dias (nacionais)",
        "acima", 0.0, "R$",
        "Segundo passo da mesma ordem: a mediana de 2-3 dias tem de ficar "
        "abaixo da de 4-7 dias. Em 2024 a diferença foi de R$ 859,39.",
        criterio="ordem", combinatorio=1 / 24,
    ),
    Limite(
        "P3", "mediana_8_menos_4a7",
        "(a3) mediana do custo em 8+ dias - mediana em 4-7 dias (nacionais)",
        "acima", 0.0, "R$",
        "Terceiro passo da mesma ordem: a mediana de 4-7 dias tem de ficar "
        "abaixo da de 8+ dias. Em 2024 a diferença foi de R$ 1.049,10.",
        criterio="ordem", combinatorio=1 / 24,
    ),
    Limite(
        "P3", "razao_mediana_4a7_1",
        "(b) mediana do custo em 4-7 dias / mediana em 1 dia (nacionais)",
        "entre", (8.0, 16.0), "vezes",
        "Em 2024 a razão foi 11,11. Abaixo de 8, a duração explicaria bem "
        "menos do custo do que em 2024; acima de 16, outros fatores (como "
        "passagens) pesariam mais nas viagens longas. Nos dois casos, a "
        "duração deixaria de servir como referência simples para estimar "
        "custos.",
    ),
)

ENUNCIADOS = {
    "P1": "Em 2025, o IFBA terá o maior custo médio e o IFS o menor, com razão "
          "IFBA/IFS acima de 2.",
    "P2": "Em 2025, novembro terá o maior número de viagens, com pelo menos o "
          "dobro da média dos outros onze meses; janeiro terá o menor; e o "
          "custo médio de jan-fev ficará abaixo do dos outros dez meses.",
    "P3": "Em 2025, nas viagens nacionais, a mediana do custo crescerá nas "
          "quatro faixas de duração, e a razão entre as medianas de 4-7 dias "
          "e de 1 dia ficará entre 8 e 16.",
}

# p combinatorio das posicoes previstas, para o resumo (aula 10)
COMBINATORIOS = {
    "P1": 1 / (11 * 10),  # IFBA em 1o e IFS em 11o, entre 11 institutos
    "P2": 1 / (12 * 11),  # novembro em 1o e janeiro em 12o, entre 12 meses
    "P3": 1 / 24,         # ordem das 4 faixas de duracao
}


def mostrar_limites() -> None:
    print("=" * 78)
    print("1. LIMITES (escritos antes dos cálculos)")
    print("=" * 78)
    for hipotese, enunciado in ENUNCIADOS.items():
        print(f"\n{hipotese}: {enunciado}")
        for lim in (l for l in LIMITES if l.hipotese == hipotese):
            print(f"  {lim.condicao}")
            print(f"    previsto: {texto_lado(lim)}")
            print(f"    critério: {texto_criterio(lim)}")
            print(f"    motivo: {lim.motivo}")
    print()


def texto_lado(lim: Limite) -> str:
    if lim.lado == "entre":
        a, b = lim.valor
        return f"entre {com_unidade(a, lim.unidade)} e {com_unidade(b, lim.unidade)}"
    return f"{lim.lado} de {com_unidade(lim.valor, lim.unidade)}"


def texto_criterio(lim: Limite) -> str:
    if lim.criterio == "ordem":
        return (
            "repetição da ordem, com p combinatório "
            f"{texto_combinatorio(lim.combinatorio)}; a menor diferença que "
            "muda a decisão é zero"
        )
    if lim.lado == "entre":
        a, b = lim.valor
        return (
            f"o IC de {CONFIANCA:.0%} tem de caber inteiro entre "
            f"{numero(a)} e {numero(b)}"
        )
    return f"o IC de {CONFIANCA:.0%} tem de ficar inteiro {lim.lado} do limite"


# ---------------------------------------------------------------------------
# Leitura e preparo
# ---------------------------------------------------------------------------


def carregar() -> pd.DataFrame:
    if not TRUSTED.exists():
        raise SystemExit(f"{TRUSTED} não encontrado: rode antes o src/transform.py")
    try:
        df = pd.read_parquet(
            TRUSTED,
            columns=[
                "id", "orgao.sigla", "tipoViagem", "dataInicioAfastamento",
                "dataFimAfastamento", "valorTotalViagem", "valorTotalDiarias",
            ],
        )
    except Exception as erro:  # coluna faltando, arquivo corrompido
        raise SystemExit(
            f"não foi possível ler {TRUSTED}: {erro}\n"
            "a trusted não tem o contrato esperado: rode de novo o src/transform.py"
        ) from erro
    inicio = pd.to_datetime(df["dataInicioAfastamento"])
    fim = pd.to_datetime(df["dataFimAfastamento"])
    df["ano"] = inicio.dt.year
    df["mes"] = inicio.dt.month
    df["duracao_dias"] = (fim - inicio).dt.days + 1  # como no model.py
    df["faixa"] = pd.cut(
        df["duracao_dias"], bins=[0, 1, 3, 7, np.inf], labels=list(FAIXAS)
    ).astype(str)
    return df


@dataclass
class Base:
    """O ano ja convertido em arrays, para o bootstrap rodar rapido."""

    n: int
    custo: np.ndarray
    instituto: np.ndarray  # codigo 0..K-1
    siglas: list[str]
    i_ifba: int
    i_ifs: int
    mes: np.ndarray  # 1..12
    janfev: np.ndarray  # bool
    ordem_faixa: dict[str, np.ndarray]  # indices das nacionais da faixa, por custo
    custo_faixa: dict[str, np.ndarray]  # custos ja ordenados


def preparar(df_ano: pd.DataFrame) -> Base:
    if df_ano.empty:
        raise SystemExit("ano sem viagens: a conferência não pode ser feita")
    ano = int(df_ano["ano"].iloc[0])
    if df_ano["orgao.sigla"].isna().any():
        raise SystemExit(f"orgao.sigla vazio em {ano}: a trusted está inconsistente")
    custo = df_ano["valorTotalViagem"].to_numpy(dtype=float)
    if not np.isfinite(custo).all():
        raise SystemExit(f"custo não numérico em {ano}: a trusted está inconsistente")
    if (custo < 0).any():
        raise SystemExit(f"custo negativo em {ano}: a trusted está inconsistente")
    codigos, siglas = pd.factorize(df_ano["orgao.sigla"], sort=True)
    siglas = list(siglas)
    for sigla in ("IFBA", "IFS"):
        if sigla not in siglas:
            raise SystemExit(
                f"{sigla} não aparece em {ano}: a P1 não pode ser conferida"
            )
    nacional = (df_ano["tipoViagem"] == "Nacional").to_numpy()
    if not nacional.any():
        raise SystemExit(f"nenhuma viagem nacional em {ano}: a P3 não pode ser conferida")
    faixa = df_ano["faixa"].to_numpy()
    ordem, valores = {}, {}
    for f in FAIXAS:
        idx = np.flatnonzero(nacional & (faixa == f))
        if len(idx) == 0:
            raise SystemExit(
                f"nenhuma viagem nacional na faixa {f} em {ano}: "
                "a P3 não pode ser conferida"
            )
        idx = idx[np.argsort(custo[idx], kind="stable")]
        ordem[f], valores[f] = idx, custo[idx]
    mes = df_ano["mes"].to_numpy()
    return Base(
        n=len(df_ano), custo=custo, instituto=codigos, siglas=siglas,
        i_ifba=siglas.index("IFBA"), i_ifs=siglas.index("IFS"),
        mes=mes, janfev=np.isin(mes, (1, 2)), ordem_faixa=ordem, custo_faixa=valores,
    )


def conferir_cobertura(df_ano: pd.DataFrame) -> None:
    """A P2 compara meses: com o ano incompleto, pico e vale viram artefato."""
    meses = sorted(int(m) for m in df_ano["mes"].unique())
    faltando = [m for m in range(1, 13) if m not in meses]
    inicio = df_ano["dataInicioAfastamento"].min()
    fim = df_ano["dataInicioAfastamento"].max()
    print(f"  cobertura: {len(meses)} de 12 meses, de {inicio:%d/%m/%Y} "
          f"a {fim:%d/%m/%Y}")
    if faltando:
        print(f"  AVISO: meses sem viagens em {ANO_GUARDADO}: {faltando}; "
              "o pico e o vale da P2 podem ser falha de coleta")
    if len(df_ano) < 200:
        print(f"  AVISO: só {len(df_ano)} viagens em {ANO_GUARDADO}; "
              "o IC do bootstrap fica frágil")


# ---------------------------------------------------------------------------
# 2. Estatisticas (com peso por viagem: 1 nos dados, contagem no bootstrap)
# ---------------------------------------------------------------------------


def mediana_ponderada(valores_ordenados: np.ndarray, pesos: np.ndarray) -> float:
    """Com todos os pesos iguais a 1, da o mesmo que np.median.

    Peso total zero (faixa que nao saiu no sorteio) devolve NaN, e nao um
    valor inventado: o IC e o p-valor ja sabem descartar NaN.
    """
    acumulado = np.cumsum(pesos)
    total = acumulado[-1]
    if total <= 0:
        return float("nan")
    metade = total / 2
    i = np.searchsorted(acumulado, metade, side="left")
    j = min(np.searchsorted(acumulado, metade, side="right"), len(acumulado) - 1)
    return float((valores_ordenados[i] + valores_ordenados[j]) / 2)


def estatisticas(b: Base, peso: np.ndarray) -> dict[str, float]:
    k = len(b.siglas)
    with np.errstate(invalid="ignore", divide="ignore"):
        media = (np.bincount(b.instituto, weights=peso * b.custo, minlength=k)
                 / np.bincount(b.instituto, weights=peso, minlength=k))
    outros = np.delete(media, [b.i_ifba, b.i_ifs])
    rivais_ifba = np.append(outros, media[b.i_ifs])
    rivais_ifs = np.append(outros, media[b.i_ifba])

    viagens = np.bincount(b.mes, weights=peso, minlength=13)[1:]  # jan..dez
    sem_nov = np.delete(viagens, 10)
    sem_jan = np.delete(viagens, 0)

    p_jf, p_out = peso * b.janfev, peso * ~b.janfev
    custo_jf = (p_jf * b.custo).sum() / p_jf.sum()
    custo_out = (p_out * b.custo).sum() / p_out.sum()

    med = {f: mediana_ponderada(b.custo_faixa[f], peso[b.ordem_faixa[f]])
           for f in FAIXAS}

    return {
        "ifba_menos_maior_rival": media[b.i_ifba] - np.nanmax(rivais_ifba),
        "menor_rival_menos_ifs": np.nanmin(rivais_ifs) - media[b.i_ifs],
        "razao_ifba_ifs": media[b.i_ifba] / media[b.i_ifs],
        "nov_menos_maior_outro": viagens[10] - sem_nov.max(),
        "razao_nov_media_outros": viagens[10] / sem_nov.mean(),
        "menor_outro_menos_jan": sem_jan.min() - viagens[0],
        "custo_janfev_menos_outros": custo_jf - custo_out,
        "mediana_2a3_menos_1": med["2-3"] - med["1"],
        "mediana_4a7_menos_2a3": med["4-7"] - med["2-3"],
        "mediana_8_menos_4a7": med["8+"] - med["4-7"],
        "razao_mediana_4a7_1": med["4-7"] / med["1"],
    }


def extremos(b: Base) -> dict[str, object]:
    """Quem esta em cada ponta, para explicar o veredito das condicoes de ordem."""
    k = len(b.siglas)
    contagem = np.bincount(b.instituto, minlength=k)
    with np.errstate(invalid="ignore", divide="ignore"):
        media = np.bincount(b.instituto, weights=b.custo, minlength=k) / contagem
    ordem = np.argsort(-media, kind="stable")  # do maior para o menor
    viagens = np.bincount(b.mes, minlength=13)[1:]
    ordem_mes = np.argsort(-viagens, kind="stable")
    posicao = {b.siglas[i]: int(np.flatnonzero(ordem == i)[0]) + 1 for i in range(k)}
    return {
        "instituto_max": b.siglas[ordem[0]],
        "instituto_2": b.siglas[ordem[1]],
        "instituto_min": b.siglas[ordem[-1]],
        "instituto_penultimo": b.siglas[ordem[-2]],
        "media_max": float(media[ordem[0]]),
        "media_2": float(media[ordem[1]]),
        "media_min": float(media[ordem[-1]]),
        "media_penultimo": float(media[ordem[-2]]),
        "media_ifba": float(media[b.i_ifba]),
        "media_ifs": float(media[b.i_ifs]),
        "pos_ifba": posicao["IFBA"],
        "pos_ifs": posicao["IFS"],
        "mes_max": int(ordem_mes[0]) + 1,
        "mes_min": int(ordem_mes[-1]) + 1,
        "viagens_max": int(viagens[ordem_mes[0]]),
        "viagens_min": int(viagens[ordem_mes[-1]]),
        "viagens_nov": int(viagens[10]),
        "viagens_jan": int(viagens[0]),
        "medianas": {f: float(np.median(b.custo_faixa[f])) for f in FAIXAS},
    }


# ---------------------------------------------------------------------------
# 3. Bootstrap: IC de 95% e p-valor
# ---------------------------------------------------------------------------


def bootstrap(b: Base, rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Reamostra as viagens com reposicao. O peso de cada viagem e quantas
    vezes ela saiu no sorteio; todas as estatisticas usam o mesmo sorteio."""
    reamostras = {lim.chave: np.full(N_BOOT, np.nan) for lim in LIMITES}
    for r in range(N_BOOT):
        peso = np.bincount(rng.integers(0, b.n, size=b.n), minlength=b.n).astype(float)
        for chave, valor in estatisticas(b, peso).items():
            if chave in reamostras:
                reamostras[chave][r] = valor
    return reamostras


def intervalo(reamostras: np.ndarray) -> tuple[float, float]:
    cauda = (1 - CONFIANCA) / 2
    lo, hi = np.nanquantile(reamostras, [cauda, 1 - cauda])
    return float(lo), float(hi)


def p_valor(reamostras: np.ndarray, limite: float) -> float:
    """H0: estatistica = limite, pela inversao do IC bootstrap (bicaudal).

    Comparacao estrita: uma reamostra exatamente no limite nao conta em
    nenhuma das caudas.
    """
    validas = reamostras[np.isfinite(reamostras)]
    if validas.size == 0:
        return float("nan")
    abaixo = float(np.mean(validas < limite))
    acima = float(np.mean(validas > limite))
    return float(min(1.0, 2 * min(abaixo, acima)))


# ---------------------------------------------------------------------------
# 4. Veredito
# ---------------------------------------------------------------------------

CONFIRMADA = "confirmada"
NAO_CONFIRMADA = "não confirmada"
NAO_DECIDEM = "os dados não decidem"


def decidir(lim: Limite, ic: tuple[float, float]) -> str:
    """Veredito das comparacoes de intervalo, pela regra do Bloco 7."""
    lo, hi = ic
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return NAO_DECIDEM
    if lim.lado == "acima":
        confirmada = lo >= lim.valor if lim.confirmar_igual else lo > lim.valor
        negada = hi <= lim.valor if lim.negar_igual else hi < lim.valor
        if confirmada:
            return CONFIRMADA
        if negada:
            return NAO_CONFIRMADA
        return NAO_DECIDEM
    if lim.lado == "abaixo":
        confirmada = hi <= lim.valor if lim.confirmar_igual else hi < lim.valor
        negada = lo >= lim.valor if lim.negar_igual else lo > lim.valor
        if confirmada:
            return CONFIRMADA
        if negada:
            return NAO_CONFIRMADA
        return NAO_DECIDEM
    a, b = lim.valor
    if a <= lo and hi <= b:
        return CONFIRMADA
    if hi < a or lo > b:
        return NAO_CONFIRMADA
    return NAO_DECIDEM


def decidir_ordem(valor: float) -> str:
    """Veredito das comparacoes de ordem: a ordem prevista se repetiu?"""
    if not np.isfinite(valor):
        return NAO_DECIDEM
    if valor > 0:
        return CONFIRMADA
    if valor < 0:
        return NAO_CONFIRMADA
    return NAO_DECIDEM


def veredito_de(lim: Limite, valor: float, ic: tuple[float, float]) -> str:
    if lim.criterio == "ordem":
        return decidir_ordem(valor)
    return decidir(lim, ic)


def juntar(vereditos: list[str]) -> str:
    if not vereditos:
        return NAO_DECIDEM
    if NAO_CONFIRMADA in vereditos:
        return NAO_CONFIRMADA
    if all(v == CONFIRMADA for v in vereditos):
        return CONFIRMADA
    return NAO_DECIDEM


# ---------------------------------------------------------------------------
# Saida
# ---------------------------------------------------------------------------


def numero(x: float, casas: int = 2) -> str:
    """Formato brasileiro: 1.234,56. NaN e infinito saem como n/d."""
    if not np.isfinite(x):
        return "n/d"
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def com_unidade(x: float, unidade: str) -> str:
    if unidade == "R$":
        sinal = "-" if x < 0 else ""
        return f"{sinal}R$ {numero(abs(x))}"
    casas = 0 if unidade == "viagens" else 2
    return f"{numero(x, casas)} {unidade}"


def texto_p(p: float) -> str:
    if not np.isfinite(p):
        return "n/d"
    return f"< {numero(1 / N_BOOT, 4)}" if p < 1 / N_BOOT else numero(p, 4)


def texto_combinatorio(p: float | None) -> str:
    if p is None:
        return "n/d"
    inverso = round(1 / p)
    if inverso > 0 and abs(p * inverso - 1) < 1e-12:
        return f"1/{inverso} = {numero(p, 4)}"
    return numero(p, 4)


def referencia(lim: Limite, estimativas_2024: dict[str, float]) -> str:
    if lim.chave not in estimativas_2024:
        return "n/d"
    return com_unidade(estimativas_2024[lim.chave], lim.unidade)


def explicar_ordem(lim: Limite, ext: dict[str, object]) -> str:
    """Diz, em uma linha, quem ficou em cada ponta em 2025."""
    if lim.chave == "ifba_menos_maior_rival":
        if ext["instituto_max"] == "IFBA":
            return (f"o maior custo médio é o do IFBA ({com_unidade(ext['media_max'], 'R$')});"
                    f" o 2º é {ext['instituto_2']} ({com_unidade(ext['media_2'], 'R$')})")
        return (f"o maior custo médio é o do {ext['instituto_max']}"
                f" ({com_unidade(ext['media_max'], 'R$')}); o IFBA fica em"
                f" {ext['pos_ifba']}º, com {com_unidade(ext['media_ifba'], 'R$')}")
    if lim.chave == "menor_rival_menos_ifs":
        if ext["instituto_min"] == "IFS":
            return (f"o menor custo médio é o do IFS ({com_unidade(ext['media_min'], 'R$')});"
                    f" o penúltimo é {ext['instituto_penultimo']}"
                    f" ({com_unidade(ext['media_penultimo'], 'R$')})")
        return (f"o menor custo médio é o do {ext['instituto_min']}"
                f" ({com_unidade(ext['media_min'], 'R$')}); o IFS fica em"
                f" {ext['pos_ifs']}º, com {com_unidade(ext['media_ifs'], 'R$')}")
    if lim.chave in ("nov_menos_maior_outro", "menor_outro_menos_jan"):
        pico = numero(float(ext["viagens_max"]), 0)
        vale = numero(float(ext["viagens_min"]), 0)
        nov = numero(float(ext["viagens_nov"]), 0)
        jan = numero(float(ext["viagens_jan"]), 0)
        return (f"pico: {MESES[int(ext['mes_max']) - 1]} ({pico} viagens);"
                f" vale: {MESES[int(ext['mes_min']) - 1]} ({vale} viagens);"
                f" novembro: {nov}; janeiro: {jan}")
    medianas = ext["medianas"]
    return "medianas: " + " < ".join(
        com_unidade(medianas[f], "R$") for f in FAIXAS
    )


def tabelas(df_ano: pd.DataFrame) -> None:
    """As tabelas de 2025 que sustentam as comparacoes."""
    print("Custo por instituto (P1):")
    t = (df_ano.groupby("orgao.sigla")
         .agg(viagens=("id", "size"),
              media=("valorTotalViagem", "mean"),
              mediana=("valorTotalViagem", "median"),
              zeros=("valorTotalViagem", lambda s: int((s <= 0).sum())))
         .sort_values("media", ascending=False))
    for sigla, r in t.iterrows():
        print(f"  {sigla:10} {int(r.viagens):6d} viagens   média R$ {numero(r.media):>9}"
              f"   mediana R$ {numero(r.mediana):>9}   custo zero {int(r.zeros):4d}")

    print("\nViagens e custo por mês de início (P2):")
    t = (df_ano.groupby("mes")
         .agg(viagens=("id", "size"), media=("valorTotalViagem", "mean"))
         .reindex(range(1, 13)))
    for mes, r in t.iterrows():
        if pd.isna(r.viagens):
            print(f"  mês {mes:2d}   sem viagens na trusted")
            continue
        print(f"  mês {mes:2d}   {int(r.viagens):6d} viagens"
              f"   custo médio R$ {numero(r.media):>9}")

    print("\nCusto por faixa de duração, viagens nacionais (P3):")
    nac = df_ano[df_ano["tipoViagem"] == "Nacional"]
    t = (nac.groupby("faixa")
         .agg(viagens=("id", "size"),
              mediana=("valorTotalViagem", "median"),
              diarias=("valorTotalDiarias", "median"))
         .reindex(list(FAIXAS)))
    for faixa, r in t.iterrows():
        if pd.isna(r.viagens):
            print(f"  {faixa:4} dias   sem viagens nacionais")
            continue
        print(f"  {faixa:4} dias {int(r.viagens):6d} viagens"
              f"   mediana R$ {numero(r.mediana):>9}"
              f"   mediana das diárias R$ {numero(r.diarias):>9}")
    print()


def sensibilidade(df_ano: pd.DataFrame) -> None:
    """Quanto as viagens de custo zero pesam nas duas comparacoes de custo."""
    zeros = df_ano[df_ano["valorTotalViagem"] <= 0]
    if zeros.empty:
        return
    por_sigla = zeros.groupby("orgao.sigla").size().sort_values(ascending=False)
    print(f"Sensibilidade ao custo zero ({len(zeros)} viagens em {ANO_GUARDADO}: "
          + ", ".join(f"{s} {int(n)}" for s, n in por_sigla.items()) + "):")
    sem_zero = df_ano[df_ano["valorTotalViagem"] > 0]
    try:
        com = estatisticas(preparar(df_ano), np.ones(len(df_ano)))
        sem = estatisticas(preparar(sem_zero), np.ones(len(sem_zero)))
    except SystemExit as erro:
        print(f"  não calculada: {erro}")
        return
    print("  P1: IFBA - maior rival = "
          f"{com_unidade(com['ifba_menos_maior_rival'], 'R$')} com zero; "
          f"{com_unidade(sem['ifba_menos_maior_rival'], 'R$')} sem zero")
    print("  P3: razão 4-7/1 = "
          f"{numero(com['razao_mediana_4a7_1'])} com zero; "
          f"{numero(sem['razao_mediana_4a7_1'])} sem zero")
    print()


def resultados() -> dict[str, object]:
    """Os mesmos calculos do main(), sem imprimir, para o relatorio citar.

    Devolve:
      condicoes     uma linha por comparacao, com os textos ja formatados
      vereditos     veredito de cada hipotese (P1, P2, P3)
      estimativas   valor numerico de cada comparacao em 2025 e em 2024
      ic            IC de 95% numerico das comparacoes de intervalo
      extremos      quem ficou em cada ponta em 2025
      sensibilidade as comparacoes de custo com e sem as viagens de custo zero
      zeros         viagens de custo zero em 2025, por instituto
      n_2025        quantidade de viagens na parte guardada
    """
    df = carregar()
    guardado = df[df["ano"] == ANO_GUARDADO]
    explorado = df[df["ano"] == ANO_EXPLORACAO]
    base = preparar(guardado)
    estimado = estatisticas(base, np.ones(base.n))
    base_2024 = preparar(explorado)
    estimativas_2024 = estatisticas(base_2024, np.ones(base_2024.n))
    reamostras = bootstrap(base, np.random.default_rng(SEED))
    ext = extremos(base)

    linhas, vereditos, ics = [], {h: [] for h in ENUNCIADOS}, {}
    for lim in LIMITES:
        estimativa = estimado[lim.chave]
        ic = intervalo(reamostras[lim.chave])
        v = veredito_de(lim, estimativa, ic)
        vereditos[lim.hipotese].append(v)
        if lim.criterio == "ordem":
            ic_texto = "-"
            p_texto = f"{texto_combinatorio(lim.combinatorio)} (combinatório)"
        else:
            ics[lim.chave] = ic
            ic_texto = (f"[{com_unidade(ic[0], lim.unidade)}; "
                        f"{com_unidade(ic[1], lim.unidade)}]")
            limites = lim.valor if lim.lado == "entre" else (lim.valor,)
            p_texto = "; ".join(texto_p(p_valor(reamostras[lim.chave], x))
                                for x in limites)
        linhas.append({
            "Hipótese": lim.hipotese,
            "Condição": lim.condicao.split(":")[0],
            "Previsto": texto_lado(lim),
            "2024": referencia(lim, estimativas_2024),
            "2025": com_unidade(estimativa, lim.unidade),
            "IC 95%": ic_texto,
            "p": p_texto,
            "Veredito": v,
        })

    sem_zero = guardado[guardado["valorTotalViagem"] > 0]
    sem = estatisticas(preparar(sem_zero), np.ones(len(sem_zero)))
    zeros = (guardado[guardado["valorTotalViagem"] <= 0]
             .groupby("orgao.sigla").size().sort_values(ascending=False))

    return {
        "condicoes": pd.DataFrame(linhas),
        "vereditos": {h: juntar(lista) for h, lista in vereditos.items()},
        "estimativas": {"2025": estimado, "2024": estimativas_2024},
        "ic": ics,
        "extremos": ext,
        "sensibilidade": {
            "ifba_menos_maior_rival": (estimado["ifba_menos_maior_rival"],
                                       sem["ifba_menos_maior_rival"]),
            "razao_mediana_4a7_1": (estimado["razao_mediana_4a7_1"],
                                    sem["razao_mediana_4a7_1"]),
        },
        "zeros": zeros,
        "n_2025": len(guardado),
    }


def main() -> None:
    # 1. Limites antes de qualquer leitura dos dados
    mostrar_limites()

    df = carregar()
    guardado = df[df["ano"] == ANO_GUARDADO]
    explorado = df[df["ano"] == ANO_EXPLORACAO]
    if guardado.empty:
        raise SystemExit(f"nenhuma viagem com início em {ANO_GUARDADO} na trusted")

    print("=" * 78)
    print(f"2. ESTIMATIVAS na parte guardada ({ANO_GUARDADO}: {len(guardado)} viagens;"
          f" {ANO_EXPLORACAO} só como referência: {len(explorado)})")
    print("=" * 78)
    conferir_cobertura(guardado)
    base = preparar(guardado)  # valida antes de qualquer tabela
    tabelas(guardado)
    sensibilidade(guardado)

    estimado = estatisticas(base, np.ones(base.n))
    ext_2025 = extremos(base)

    # 2024 entra so como referencia: se falhar, a conferencia de 2025 continua
    try:
        base_2024 = preparar(explorado)
        estimativas_2024 = estatisticas(base_2024, np.ones(base_2024.n))
    except SystemExit as erro:
        print(f"referência de {ANO_EXPLORACAO} indisponível: {erro}\n")
        estimativas_2024 = {}

    print("=" * 78)
    print(f"3-4. IC DE {CONFIANCA:.0%}, P-VALOR E VEREDITO "
          f"(bootstrap: {N_BOOT} reamostras, semente {SEED})")
    print("=" * 78)
    reamostras = bootstrap(base, np.random.default_rng(SEED))
    for chave, valores in reamostras.items():
        nan = int(np.isnan(valores).sum())
        if nan:
            print(f"  aviso: {nan} de {N_BOOT} reamostras sem valor em {chave}")

    vereditos: dict[str, list[str]] = {h: [] for h in ENUNCIADOS}
    for hipotese, enunciado in ENUNCIADOS.items():
        print(f"\n{hipotese}: {enunciado}")
        for lim in (l for l in LIMITES if l.hipotese == hipotese):
            estimativa = estimado[lim.chave]
            ic = intervalo(reamostras[lim.chave])
            v = veredito_de(lim, estimativa, ic)
            vereditos[hipotese].append(v)
            print(f"  {lim.condicao}")
            print(f"    2025: {com_unidade(estimativa, lim.unidade)}"
                  f"   (2024: {referencia(lim, estimativas_2024)})")
            if lim.criterio == "ordem":
                print(f"    {explicar_ordem(lim, ext_2025)}")
                print(f"    ordem prevista repetida? p combinatório "
                      f"{texto_combinatorio(lim.combinatorio)}   -> {v}")
            else:
                limites = lim.valor if lim.lado == "entre" else (lim.valor,)
                ps = "; ".join(
                    f"H0 = {numero(x)}: p {texto_p(p_valor(reamostras[lim.chave], x))}"
                    for x in limites
                )
                print(f"    IC {CONFIANCA:.0%} "
                      f"[{com_unidade(ic[0], lim.unidade)}; "
                      f"{com_unidade(ic[1], lim.unidade)}]"
                      f"   {ps}   -> {v}")
        print(f"  VEREDITO {hipotese}: {juntar(vereditos[hipotese]).upper()}")

    print()
    print("=" * 78)
    print(f"RESUMO (parte guardada = {ANO_GUARDADO})")
    print("=" * 78)
    for hipotese, lista in vereditos.items():
        print(f"  {hipotese}: {juntar(lista)}")
    print("\n  p combinatório das posições previstas (aula 10):")
    for hipotese, p in COMBINATORIOS.items():
        print(f"    {hipotese}: {texto_combinatorio(p)}")
    print("  Uma previsão de posição isolada nunca dá p < 0,05: o que confirma é")
    print("  a ordem se repetir. As condições de intervalo seguem no IC de 95%.")


if __name__ == "__main__":
    main()
