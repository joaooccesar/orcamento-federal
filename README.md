# 📊 Orçado vs. Realizado: o Orçamento Federal analisado como uma empresa

> Quanto do que o Governo Federal planeja gastar vira gasto de verdade?
> Um pipeline em Python que transforma os dados abertos do Portal da Transparência
> em um modelo estrela pronto para o Power BI, com atualização automática mensal.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-ETL-150458?logo=pandas&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-atualização%20mensal-2088FF?logo=githubactions&logoColor=white)

---

## 💡 Por que este projeto

No meu trabalho com **IBM Planning Analytics (TM1)**, a pergunta central é sempre
a mesma: *o que foi orçado está sendo realizado?* Este projeto aplica a mesma lógica
de **FP&A (orçado × realizado, análise de desvios)** ao maior orçamento do país:
o da União, com mais de R$ 5 trilhões por ano.

## 🔎 Principais achados

![Orçado vs. realizado por ano](docs/img/orcado_vs_realizado_ano.png)

- **O governo executa cerca de 86% do orçamento primário.** De 2024 para 2025, a taxa
  ficou entre 86% e 87%. Em 2026 (ano ainda em andamento), está em 77%.
- **Investimento é o que menos sai do papel.** Só **51%** do orçamento de
  Investimentos foi realizado em 2025 (46% em 2024). Já despesas com pessoal e
  custeio passam de 88%.
- **Quase metade do orçamento é dívida.** Em 2025, 44% do orçamento atualizado foi
  para juros e amortização/refinanciamento da dívida pública. Por isso a análise
  separa a **despesa primária**: misturar as duas distorce qualquer comparação.
- **Infraestrutura e ciência concentram a baixa execução.** Entre os órgãos com
  orçamento acima de R$ 5 bi, Portos e Aeroportos executou 29%, Ciência e Tecnologia
  54% e Meio Ambiente 62% em 2025.

![Execução por grupo de despesa](docs/img/execucao_por_grupo.png)

![Órgãos com menor execução](docs/img/menor_execucao_orgaos.png)

Tabelas completas em [`docs/achados.md`](docs/achados.md), regeneradas a cada atualização.

## ⚠️ A pegadinha dos dados (e como resolvi)

O arquivo bruto tem **7.352 linhas com orçamento inicial negativo** e muitas linhas
com execução "infinita" (realizado sem orçamento). O motivo:

- o **orçamento** é lançado num elemento de despesa genérico (`00 – Não informado`);
- a **execução** cai nos elementos específicos (`39 – Serviços PJ`, `30 – Material de consumo`...).

Comparar orçado × realizado por **elemento** dá resultado errado. A solução foi
definir o grão da tabela fato em **ano × unidade × função × subfunção × programa ×
ação × grupo de despesa**. Com isso, as linhas negativas caem de 7.352 para 18
(ajustes legítimos de crédito), e os totais batem 100% com o arquivo original.
O ETL tem um `assert` que garante isso a cada execução.

## 🏗️ Arquitetura

```
Portal da Transparência ──► src/download.py ──► data/raw/*.zip
                                                     │
                                                     ▼
                                               src/etl.py
                              (encoding, números BR, grão, validação)
                                                     │
                                                     ▼
                       data/processed/  fato_orcamento + 7 dimensões
                              │                              │
                              ▼                              ▼
                     src/analise.py                    Power BI
                (achados.md + gráficos)        (powerbi/medidas_dax.md)

         GitHub Actions roda tudo no dia 3 de cada mês e faz commit dos dados novos
```

### Modelo estrela

| Tabela | Linhas | Conteúdo |
|---|---|---|
| `fato_orcamento` | ~16,5 mil | inicial, atualizado, empenhado e realizado |
| `dim_orgao` | 351 | unidade → órgão subordinado → órgão superior |
| `dim_funcao` / `dim_subfuncao` | 29 / 100 | área de governo (Saúde, Educação...) |
| `dim_programa` / `dim_acao` | 106 / 1.504 | programas e ações orçamentárias |
| `dim_grupo` | 7 | grupo de despesa + **tipo** (Primária / Dívida / Reserva) |
| `dim_ano` | 3 | ano + status (Fechado / Em andamento) |

## ▶️ Como rodar

```bash
git clone https://github.com/joaooccesar/orcamento-federal.git
cd orcamento-federal
pip install -r requirements.txt

python src/download.py   # baixa os dados (ou coloque os ZIPs em data/raw/)
python src/etl.py        # gera o modelo em data/processed/
python src/analise.py    # gera docs/achados.md e os gráficos
```

Para o Power BI, siga o passo a passo em [`powerbi/medidas_dax.md`](powerbi/medidas_dax.md)
(importação, relacionamentos e medidas DAX).

## 📁 Estrutura

```
├── .github/workflows/atualizar-dados.yml   # automação mensal
├── data/
│   ├── raw/          # ZIPs originais do Portal da Transparência
│   └── processed/    # modelo estrela (CSV e Parquet)
├── docs/
│   ├── achados.md    # tabelas com os resultados
│   └── img/          # gráficos
├── powerbi/
│   └── medidas_dax.md
└── src/
    ├── download.py
    ├── etl.py
    └── analise.py
```

## 📚 Fonte e conceitos

- **Fonte:** [Portal da Transparência – Orçamento da Despesa](https://portaldatransparencia.gov.br/download-de-dados/orcamento-despesa) (CGU), dados do SIAFI. Valores em reais correntes, sem correção pela inflação.
- **Orçamento inicial:** valor aprovado na Lei Orçamentária Anual (LOA).
- **Orçamento atualizado:** valor após créditos adicionais e remanejamentos. É a base do % de execução.
- **Empenhado:** valor reservado para um gasto específico.
- **Realizado:** valor efetivamente executado.
- **Despesa primária:** aproximação que exclui os grupos 2 (juros), 6 (amortização/refinanciamento) e 9 (reserva de contingência).

## 👤 Autor

**João César**, Analista de Dados (TM1 / Planning Analytics) · São Paulo
[LinkedIn](https://www.linkedin.com/in/jo%C3%A3o-c%C3%A9sar-0745b82a5/)
