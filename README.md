# Análise de viagens a serviço dos Institutos Federais do Nordeste

Projeto da disciplina de Introdução à Ciência de Dados para coleta e análise de viagens a serviço dos Institutos Federais de Educação, Ciência e Tecnologia do Nordeste.

Os dados são obtidos da **API de Dados do Portal da Transparência do Governo Federal**, utilizando o endpoint `/viagens`. A coleta considera os anos de **2024 e 2025**, em períodos mensais, para os 11 Institutos Federais selecionados.

## Pré-requisitos

- Python 3.13 ou superior.
- Gerenciador de dependências uv.
- Git.
- Navegador web.
- Conexão com a internet para a coleta e para o carregamento das bibliotecas do painel.

As dependências Python e o Quarto CLI são gerenciados pelo uv.

O relatório é renderizado em PDF utilizando Typst.

## Chave da API

A API utiliza uma chave de acesso. caso ainda não possua uma chave de api do portal da transparência, é necessário se cadastrar em: [Cadastrar E-mail](https://portaldatransparencia.gov.br/api-de-dados/cadastrar-email)

Depois de obter a chave, crie o arquivo `.env` a partir do `.env.example` e informe:

```env
API_KEY=sua_chave_api
```

A chave não deve ser adicionada ao código-fonte nem versionada no Git.

## Dados

Os dados brutos utilizados no projeto correspondem aos registros de viagens a serviço dos Institutos Federais da região Nordeste selecionados para a análise, referentes aos anos de 2024 e 2025.

Como os arquivos brutos possuem tempo elevado para serem carregados, sugere-se usar os dados já baixados. A base completa pode ser obtida no seguinte endereço:

[Baixar dados brutos (2024–2025)](https://drive.google.com/drive/folders/1FOlScIaF38t1rK5bPHRZ3EAngkWjmBl6?usp=sharing)

Após o download, extraia os arquivos para:

data/raw/

## Variáveis de ambiente

As configurações da coleta são armazenadas no arquivo `.env`. O projeto utiliza as seguintes variáveis:

| Variável                | Descrição                                                          |
| ----------------------- | ------------------------------------------------------------------ |
| `API_BASE_URL`          | URL base da API                                                    |
| `API_ENDPOINT`          | Endpoint utilizado na coleta                                       |
| `API_KEY`               | Chave de acesso à API                                              |
| `ORGAOS_FILE`           | Arquivo com os órgãos selecionados                                 |
| `ORGAOS_CODIGO_COL`     | Coluna que contém o código do órgão                                |
| `ORGAOS_NOME_COL`       | Coluna que contém o nome do órgão                                  |
| `DATA_INICIO`           | Data inicial da coleta                                             |
| `DATA_FIM`              | Data final da coleta                                               |
| `MESES_POR_COLETA`      | Quantidade de meses consultados por requisição                     |
| `PAGE_SIZE`             | Quantidade de registros solicitados por página                     |
| `REQUEST_TIMEOUT`       | Tempo limite das requisições                                       |
| `MAX_TENTATIVAS`        | Número máximo de tentativas para erros recuperáveis                |
| `BACKOFF_BASE`          | Base utilizada para o tempo de espera entre tentativas             |
| `INTERVALO_REQUISICOES` | Intervalo mínimo entre o início das requisições à API, em segundos |
| `RAW_DIR`               | Diretório onde os dados brutos serão armazenados                   |

Exemplo de configuração:

```env
API_BASE_URL=https://api.portaldatransparencia.gov.br/api-de-dados
API_ENDPOINT=/viagens
API_KEY=sua_chave_api

ORGAOS_FILE=config/ifs_nordeste.csv
ORGAOS_CODIGO_COL=codigo
ORGAOS_NOME_COL=nome

DATA_INICIO=01/01/2024
DATA_FIM=31/12/2025
MESES_POR_COLETA=1

PAGE_SIZE=100
REQUEST_TIMEOUT=30
MAX_TENTATIVAS=5
BACKOFF_BASE=2
INTERVALO_REQUISICOES=0.7

RAW_DIR=data/raw/portal_transparencia
```

O arquivo `.env` contém informações de configuração e credenciais e, por isso, não deve ser versionado no Git.

## Execução

### 1. Obter o projeto

Clone o repositório:

```bash
git clone <url-do-repositorio>
```

Acesse a pasta do projeto:

```bash
cd ap1-viagens-a-servico
```

### 2. Configurar o ambiente

Crie o arquivo `.env` a partir do modelo disponibilizado:

```bash
cp .env.example .env
```

Abra o arquivo `.env` e informe sua chave de acesso à API na variável `API_KEY`.

Instale as dependências do projeto:

```bash
uv sync
```

### 3. Executar a coleta

```bash
uv run python src/ingest.py
```

A coleta é idempotente: se um órgão e período já tiverem sido coletados, uma nova execução não realiza novamente aquela coleta.

### 4. Gerar o diagnóstico dos dados

```bash
uv run quarto render analises/diagnostico.qmd
```

### 5. Transformar os dados

```bash
uv run python src/transform.py
```

### 6. Gerar a análise exploratória

```bash
uv run quarto render analises/exploracao.qmd
```

### 7. Gerar a documentação do modelo estrela

```bash
uv run quarto render analises/estrela.qmd
```

### 8. Executar a modelagem

```bash
uv run python src/model.py
```

### 9. Conferir as hipóteses

```bash
uv run python src/analise.py
```

Confere, nas viagens de 2025, as três previsões feitas com os dados de 2024 na exploração. Antes de qualquer cálculo, o script registra para cada comparação a menor diferença que mudaria a conclusão e o motivo dela. Depois calcula o valor de 2025, o intervalo de confiança de 95% e o p-valor por bootstrap (10.000 reamostras, semente fixa 20261207). Duas execuções dão os mesmos números.

Regra de veredito: intervalo inteiro do lado previsto do limite → confirmada; inteiro do outro lado → não confirmada; cruzando o limite → os dados não decidem.

### 10. Executar o catálogo de métricas

Após a geração da camada gold, execute:

```bash
uv run python src/catalogo.py
```

O catálogo centraliza as definições e os cálculos das métricas utilizadas no painel e no relatório.

### 11. Gerar o painel de indicadores

Após a geração da camada gold e a conferência do catálogo de métricas, execute:

```bash
uv run python src/painel.py
```

O script consulta as métricas do catálogo e gera o arquivo `painel/visoes.js`, utilizado pelo painel HTML.

Para visualizar os resultados, abra o arquivo `painel/painel.html` em um navegador.

O painel utiliza bibliotecas JavaScript carregadas por CDN, sendo necessária conexão com a internet para carregar essas dependências.

Sempre que os dados ou as métricas forem alterados, execute novamente o script para atualizar o painel.

### 12. Gerar o relatório

```bash
uv run quarto render analises/relatorio.qmd --to typst
```

O comando gera `analises/relatorio.pdf`.

O relatório utiliza as métricas do catálogo e os resultados da análise confirmatória, sendo necessárias as camadas trusted e gold.

## Resultados

Após a execução, os dados brutos ficam em:

```text
data/raw/portal_transparencia/
```

organizados por órgão, ano e mês, com a data da coleta registrada no nome do arquivo:

```text
data/raw/portal_transparencia/
└── <codigo_orgao>/
    └── <ano>/
        └── <mes>/
            └── viagens_<data_da_coleta>.json
```

### data/trusted/

O `transform.py` grava `data/trusted/viagens.parquet`, com os dados limpos e validados por um contrato (Pandera). Na coleta de 30/09/2026 foram 47.357 viagens.

Colunas criadas no tratamento (indicam o que foi preenchido pela equipe, e não medido pela fonte):

| Coluna                                                      | Significado                                                                 |
| ----------------------------------------------------------- | --------------------------------------------------------------------------- |
| `cargo_imputado`                                            | A descrição do cargo estava ausente e foi preenchida com "Não informado".   |
| `sigla_imputada`                                            | A sigla da UGR estava ausente e foi derivada da sigla do órgão solicitante. |
| `descricaoPoder_imputada`, `cnpj_imputada`, `nome_imputada` | Informações ausentes da UGR sinalizadas durante o tratamento.               |

Para usar só os valores originais da fonte, filtre pelas flags (por exemplo, `cargo_imputado == False`). Para saber a que instituto a viagem pertence, use `orgao.sigla`, que é sempre preenchida.

Outras decisões do tratamento: a coluna `beneficiario.nis`, vazia em 100% dos registros, foi descartada. Em 3 viagens da unidade "Sigilosa", `beneficiario.cpfFormatado` e `cargo.codigoSIAPE` estão ausentes, e o contrato aceita isso apenas nessa unidade.

#### Tratamento da Unidade Gestora Responsável

A imputação pela moda foi substituída após a identificação de incompatibilidades em 624 dos 626 registros preenchidos, correspondendo a 99,7%.

Nos registros completos, verificou-se uma correspondência de 100% entre a sigla da Unidade Gestora Responsável e a sigla do órgão solicitante. Por isso, a sigla ausente passou a ser derivada de `orgao.sigla`, enquanto os demais campos ausentes foram identificados como "Não informado".

As flags permitem distinguir as informações preenchidas durante o tratamento daquelas originalmente disponibilizadas pela fonte.

Essa derivação constitui uma suposição fundamentada nos dados observados e não garante a recuperação da informação original.

### data/quarentena/

O `transform.py` grava `data/quarentena/rejeitados.parquet` com as viagens que violam alguma regra do contrato, junto com a coluna `motivo` e a data de detecção (`detectado_em`). As linhas não são descartadas e podem ser reprocessadas. Na coleta de 30/09/2026 foram 2 viagens, ambas pelo motivo `devolucao_maior_que_viagem`.

Ao final da execução, o script imprime a quantidade de linhas em cada pasta e o resumo por motivo.

### data/gold/

O `model.py` grava um arquivo Parquet por tabela do modelo estrela:

| Tabela                     | Linhas | Conteúdo                                              |
| -------------------------- | ------ | ----------------------------------------------------- |
| `dim_data`                 | 730    | um dia por linha, do primeiro ao último dia de viagem |
| `dim_instituto`            | 11     | sigla e nome de cada instituto                        |
| `dim_classificacao_viagem` | 7      | tipo, situação e urgência                             |
| `fato_viagem`              | 47.357 | uma linha por viagem, com as medidas de valor         |
| `fato_viagem_duracao`      | 121    | por ano, instituto, tipo e faixa de duração           |

O script confere o gold contra a trusted (contagem e soma de cada medida) e para sem gravar se algo não bater.

### Conferência das hipóteses

| Hipótese | Previsão para 2025                                                         | Resultado em 2025                                    | Veredito       |
| -------- | -------------------------------------------------------------------------- | ---------------------------------------------------- | -------------- |
| P1       | IFBA com o maior custo médio, IFS com o menor, razão acima de 2            | razão 3,26 (IC 95%: 2,80 a 3,82)                     | Confirmada     |
| P2       | Novembro com o dobro da média dos outros meses                             | razão 1,63 (IC 95%: 1,57 a 1,69); outubro foi o pico | Não confirmada |
| P3       | Mediana do custo cresce com a duração; razão 4–7 dias / 1 dia entre 8 e 16 | razão 12,29 (IC 95%: 11,92 a 12,35)                  | Confirmada     |

### Catálogo de métricas

O arquivo `src/catalogo.py` centraliza as métricas do projeto a partir das tabelas da camada gold, utilizando DuckDB.

O catálogo possui duas views:

| View              | Granularidade                                                    |
| ----------------- | ---------------------------------------------------------------- |
| `viagens`         | Uma linha por viagem, identificada pelo ID.                      |
| `viagens_duracao` | Uma linha por ano, instituto, tipo de viagem e faixa de duração. |

São disponibilizadas 28 métricas, sendo 19 métricas descritivas, quatro comparações relacionadas às hipóteses da exploração e cinco métricas derivadas para comparações anuais (YoY).

O objetivo gerencial é acompanhar os gastos com viagens a serviço e auxiliar no planejamento dos recursos. Para isso, foram definidos três KPIs:

- **Custo total:** acompanhamento dos recursos financeiros utilizados.
- **Quantidade de viagens:** acompanhamento da demanda por viagens a serviço.
- **Custo médio por viagem:** acompanhamento do gasto médio e apoio às estimativas orçamentárias.

A duração média das viagens e a participação das diárias no custo total são métricas complementares da visão geral.

#### Utilização do catálogo

Os indicadores são disponibilizados pela função `consulta()`, que permite selecionar métricas, agrupamentos e recortes.

Exemplo de utilização em um script localizado em `src/`:

```python
from catalogo import consulta

resultado = consulta(
    ["quantidade_viagens", "custo_total", "custo_medio"],
    agrupamento=["instituto"],
    recorte="ano = 2025"
)

print(resultado)
```

As comparações anuais devem ser consultadas com o ano no agrupamento, sem restringir o período no recorte:

```python
resultado = consulta(
    ["custo_total", "custo_total_yoy"],
    agrupamento=["ano"]
)

print(resultado)
```

O painel e o relatório devem utilizar essa função para recuperar os indicadores, evitando a duplicação das fórmulas.

#### Conferência das métricas

O catálogo possui procedimentos de validação estrutural e conferência dos resultados:

- `validar_catalogo()`: verifica a estrutura das definições, os campos obrigatórios e os KPIs.
- `conferir()`: compara os resultados com consultas realizadas diretamente sobre a gold.
- `conferir_trusted()`: recalcula métricas utilizando Pandas sobre a trusted.
- `conferir_relatorio()`: compara indicadores selecionados com os valores documentados na análise da Etapa 3.

As consultas utilizadas pelo painel e pelo relatório dependem apenas da camada gold. A trusted é utilizada exclusivamente como referência adicional de conferência.

### Painel de indicadores

O painel apresenta os resultados do catálogo em quatro abas:

| Aba         | Conteúdo                                                                                   |
| ----------- | ------------------------------------------------------------------------------------------ |
| Visão geral | Custo total, quantidade de viagens, custo médio, duração média e participação das diárias. |
| Institutos  | Comparação do custo médio por viagem entre os institutos.                                  |
| Meses       | Evolução mensal da quantidade de viagens e do custo médio.                                 |
| Duração     | Custo mediano das viagens nacionais por faixa de duração.                                  |

A visão geral compara os indicadores de 2025 com os de 2024. As variações são expressas em percentual, exceto a participação das diárias, cuja diferença é apresentada em pontos percentuais.

Os valores são recuperados por meio da função `consulta()` do catálogo, sem redefinição das fórmulas das métricas no painel.

Arquivos:

- `src/painel.py`: consulta e geração dos dados.
- `painel/visoes.js`: indicadores gerados pelo script.
- `painel/painel.html`: interface de visualização.
