# Modelo e medidas para o Power BI

## 1. Importar as tabelas

**Obter dados → Texto/CSV** e importe os arquivos de `data/processed/`. Eles estão em
formato brasileiro (separador `;`, vírgula decimal, UTF-8). Se o Power Query não
detectar sozinho:

- **Delimitador:** ponto e vírgula
- **Origem do arquivo:** 65001: Unicode (UTF-8)
- Colunas `cod_*` como **Texto**, para manter os zeros à esquerda (`03000`, `0032`)
- Colunas de valor (`inicial`, `atualizado`, `empenhado`, `realizado`) como **Número decimal**,
  com a localidade **Português (Brasil)**

> Se você tiver o `pyarrow` instalado, o ETL também gera arquivos `.parquet`, que
> evitam qualquer problema de tipo ou localidade (**Obter dados → Parquet**).

## 2. Relacionamentos (modelo estrela)

Todos de **muitos para um** (fato → dimensão), com filtro em direção única:

| fato_orcamento | → | Dimensão |
|---|---|---|
| `ano` | → | `dim_ano[ano]` |
| `cod_unidade` | → | `dim_orgao[cod_unidade]` |
| `cod_funcao` | → | `dim_funcao[cod_funcao]` |
| `cod_subfuncao` | → | `dim_subfuncao[cod_subfuncao]` |
| `cod_programa` | → | `dim_programa[cod_programa]` |
| `cod_acao` | → | `dim_acao[cod_acao]` |
| `cod_grupo` | → | `dim_grupo[cod_grupo]` |

Na `dim_orgao`, crie a hierarquia **Órgão superior → Órgão subordinado → Unidade**.

## 3. Medidas

Crie uma tabela vazia chamada `_Medidas` para organizar.

```dax
Orçamento Inicial = SUM ( fato_orcamento[inicial] )

Orçamento Atualizado = SUM ( fato_orcamento[atualizado] )

Empenhado = SUM ( fato_orcamento[empenhado] )

Realizado = SUM ( fato_orcamento[realizado] )

% Execução = DIVIDE ( [Realizado], [Orçamento Atualizado] )

% Empenho = DIVIDE ( [Empenhado], [Orçamento Atualizado] )

Saldo Não Executado = [Orçamento Atualizado] - [Realizado]

-- Quanto o orçamento mudou entre a lei aprovada e o valor atualizado
Variação Orçamentária = [Orçamento Atualizado] - [Orçamento Inicial]

% Variação Orçamentária = DIVIDE ( [Variação Orçamentária], [Orçamento Inicial] )

-- Só despesa primária (sem dívida e sem reserva de contingência)
Realizado Primário =
CALCULATE ( [Realizado], dim_grupo[tipo_despesa] = "Primária" )

Atualizado Primário =
CALCULATE ( [Orçamento Atualizado], dim_grupo[tipo_despesa] = "Primária" )

% Execução Primária = DIVIDE ( [Realizado Primário], [Atualizado Primário] )

-- Comparação com o ano anterior
Realizado Ano Anterior =
VAR AnoAtual = SELECTEDVALUE ( dim_ano[ano] )
RETURN CALCULATE ( [Realizado], dim_ano[ano] = AnoAtual - 1 )

% Crescimento Realizado = DIVIDE ( [Realizado] - [Realizado Ano Anterior], [Realizado Ano Anterior] )

-- Participação no total (respeita os filtros de ano e tipo)
% do Total Realizado =
DIVIDE ( [Realizado], CALCULATE ( [Realizado], ALL ( dim_orgao ), ALL ( dim_funcao ) ) )

-- Rótulo para avisar que o ano ainda não fechou
Aviso Ano =
IF ( SELECTEDVALUE ( dim_ano[status] ) = "Em andamento",
     "⚠ Ano em andamento: execução parcial" )
```

## 4. Sugestão de páginas

1. **Visão geral:** cartões (Atualizado, Realizado, % Execução, Saldo Não Executado),
   colunas agrupadas de Atualizado × Realizado por ano e segmentação por `tipo_despesa`.
2. **Onde o dinheiro não chega:** barras de `% Execução Primária` por órgão superior
   (filtro: Atualizado ≥ R$ 5 bi), com drill-down até a unidade e a ação.
3. **Tipo de gasto:** `% Execução` por grupo de despesa e por ano. Aqui aparece que
   Investimentos executam só cerca de metade do planejado.
4. **Planejamento vs. lei:** `Variação Orçamentária` por função, mostrando quanto o
   orçamento foi remanejado ao longo do ano.

Dica de formatação: `% Execução` com formatação condicional (abaixo de 60% em
destaque) e as medidas em R$ com unidade **Bilhões**.
