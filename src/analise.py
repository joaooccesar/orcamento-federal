"""
Gera os principais achados e os gráficos usados no README.

Lê as tabelas de data/processed/ (rode src/etl.py antes) e salva:
    docs/achados.md
    docs/img/*.png

Uso:
    python src/analise.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PROCESSED = RAIZ / "data" / "processed"
DOCS = RAIZ / "docs"
IMG = DOCS / "img"

# Paleta
AZUL = "#257de0"
LARANJA = "#f47230"
TEXTO = "#191919"
TEXTO_2 = "#666666"
GRADE = "#e6e6e6"

plt.rcParams.update({
    "font.size": 11, "axes.edgecolor": GRADE, "axes.labelcolor": TEXTO_2,
    "xtick.color": TEXTO_2, "ytick.color": TEXTO, "axes.titleweight": "bold",
    "axes.titlesize": 13, "axes.titlelocation": "left", "figure.dpi": 150,
})


def ler(nome: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / f"{nome}.csv", sep=";", decimal=",",
                       dtype=str, encoding="utf-8-sig")


def carregar() -> pd.DataFrame:
    fato = ler("fato_orcamento")
    for c in ["inicial", "atualizado", "empenhado", "realizado"]:
        fato[c] = fato[c].str.replace(",", ".", regex=False).astype(float)
    fato["ano"] = fato["ano"].astype(int)
    dim_ano = ler("dim_ano").astype({"ano": int})
    return (fato.merge(dim_ano, on="ano")
                .merge(ler("dim_orgao"), on="cod_unidade")
                .merge(ler("dim_funcao"), on="cod_funcao")
                .merge(ler("dim_grupo"), on="cod_grupo"))


def execucao(df: pd.DataFrame, por: list[str] | str) -> pd.DataFrame:
    t = df.groupby(por)[["atualizado", "realizado"]].sum()
    t["execucao"] = t["realizado"] / t["atualizado"] * 100
    return t


def bi(v: float) -> str:
    return f"R$ {v / 1e9:,.0f} bi".replace(",", ".")


def pct(v: float) -> str:
    return f"{v:.1f}%".replace(".", ",")


def estilo(ax) -> None:
    for lado in ["top", "right", "left"]:
        ax.spines[lado].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color=GRADE, linewidth=0.8)
    ax.set_axisbelow(True)


def titulo_figura(fig, titulo: str, subtitulo: str) -> None:
    """Título e subtítulo alinhados à esquerda da figura (não do eixo)."""
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.text(0.015, 0.97, titulo, fontsize=13, fontweight="bold", color=TEXTO, va="top")
    fig.text(0.015, 0.905, subtitulo, fontsize=10, color=TEXTO_2, va="top")


def barras_horizontais(serie: pd.Series, titulo: str, subtitulo: str, arquivo: str,
                       referencia: float | None = None) -> None:
    serie = serie.sort_values()
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(serie) + 1.4))
    ax.barh(serie.index, serie.values, color=AZUL, height=0.6)
    for y, v in enumerate(serie.values):
        ax.text(v + 1, y, pct(v), va="center", fontsize=10, color=TEXTO, zorder=3,
                bbox=dict(facecolor="white", edgecolor="none", pad=1))
    if referencia is not None:
        ax.axvline(referencia, color=TEXTO_2, linestyle="--", linewidth=1, zorder=1)
        ax.text(referencia, -0.75, f"média geral: {pct(referencia)} ",
                color=TEXTO_2, fontsize=9, va="center", ha="right")
    ax.set_xlim(0, 110)
    ax.set_xlabel("% do orçamento atualizado que foi realizado")
    ax.set_ylim(-1.1, len(serie) - 0.5)
    estilo(ax)
    titulo_figura(fig, titulo, subtitulo)
    fig.savefig(IMG / arquivo, facecolor="white")
    plt.close(fig)


def grafico_anos(anos: pd.DataFrame, status: dict[int, str]) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = range(len(anos))
    larg = 0.36
    ax.bar([i - larg / 2 - 0.01 for i in x], anos["atualizado"] / 1e12, larg,
           color=AZUL, label="Orçamento atualizado")
    ax.bar([i + larg / 2 + 0.01 for i in x], anos["realizado"] / 1e12, larg,
           color=LARANJA, label="Realizado")
    for i, (_, r) in enumerate(anos.iterrows()):
        ax.text(i + larg / 2 + 0.01, r["realizado"] / 1e12 + 0.08, pct(r["execucao"]),
                ha="center", fontsize=10, color=TEXTO)
    rotulos = [f"{a}\n(em andamento)" if status[a] == "Em andamento" else str(a) for a in anos.index]
    ax.set_xticks(list(x), rotulos)
    ax.set_ylabel("R$ trilhões")
    ax.legend(frameon=False, loc="upper left", fontsize=10)
    for lado in ["top", "right", "left"]:
        ax.spines[lado].set_visible(False)
    ax.yaxis.grid(True, color=GRADE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", length=0)
    titulo_figura(fig, "Orçamento primário: planejado vs. realizado",
                  "Sem dívida pública e reserva de contingência")
    fig.savefig(IMG / "orcado_vs_realizado_ano.png", facecolor="white")
    plt.close(fig)


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    df = carregar()
    status = df.drop_duplicates("ano").set_index("ano")["status"].to_dict()
    fechados = sorted(a for a, s in status.items() if s == "Fechado")
    ultimo_fechado = fechados[-1] if fechados else max(status)
    primaria = df[df["tipo_despesa"] == "Primária"]

    total = execucao(df, "ano")
    prim = execucao(primaria, "ano")
    por_tipo = execucao(df[df["ano"] == ultimo_fechado], "tipo_despesa")
    grupos = execucao(primaria, ["ano", "grupo"])["execucao"].unstack("ano")

    base = primaria[primaria["ano"] == ultimo_fechado]
    orgaos = execucao(base, "orgao_superior")
    orgaos = orgaos[orgaos["atualizado"] >= 5e9]          # só órgãos com orçamento >= R$ 5 bi
    funcoes = execucao(base, "funcao")
    funcoes = funcoes[funcoes["atualizado"] >= 5e9]

    # ---- Gráficos ------------------------------------------------------------
    grafico_anos(prim, status)
    barras_horizontais(grupos[ultimo_fechado],
                       f"Execução por tipo de gasto ({ultimo_fechado})",
                       "Despesa primária, por grupo de natureza de despesa",
                       "execucao_por_grupo.png")
    media = base["realizado"].sum() / base["atualizado"].sum() * 100
    barras_horizontais(orgaos["execucao"].nsmallest(10),
                       f"Os 10 órgãos que menos executaram em {ultimo_fechado}",
                       "Despesa primária; órgãos com orçamento de pelo menos R$ 5 bi",
                       "menor_execucao_orgaos.png", referencia=media)

    # ---- Achados em Markdown --------------------------------------------------
    linhas = [f"# Principais achados\n",
              "_Gerado automaticamente por `src/analise.py`. Valores em reais correntes._\n",
              "## Visão geral por ano\n",
              "| Ano | Status | Orçamento atualizado | Realizado | Execução | Execução (só primária) |",
              "|---|---|---|---|---|---|"]
    for ano, r in total.iterrows():
        linhas.append(f"| {ano} | {status[ano]} | {bi(r['atualizado'])} | {bi(r['realizado'])} "
                      f"| {pct(r['execucao'])} | {pct(prim.loc[ano, 'execucao'])} |")

    linhas += [f"\n## Composição do orçamento ({ultimo_fechado})\n",
               "| Tipo | Orçamento atualizado | % do total | Execução |", "|---|---|---|---|"]
    soma = por_tipo["atualizado"].sum()
    for tipo, r in por_tipo.sort_values("atualizado", ascending=False).iterrows():
        linhas.append(f"| {tipo} | {bi(r['atualizado'])} | {pct(r['atualizado'] / soma * 100)} "
                      f"| {pct(r['execucao'])} |")

    linhas += ["\n## Execução da despesa primária por grupo\n",
               "| Grupo | " + " | ".join(str(a) for a in grupos.columns) + " |",
               "|---|" + "---|" * len(grupos.columns)]
    for grupo, r in grupos.sort_values(ultimo_fechado).iterrows():
        linhas.append(f"| {grupo} | " + " | ".join(pct(v) for v in r.values) + " |")

    linhas += [f"\n## Órgãos com menor execução ({ultimo_fechado}, orçamento ≥ R$ 5 bi)\n",
               "| Órgão | Orçamento atualizado | Realizado | Execução |", "|---|---|---|---|"]
    for org, r in orgaos.nsmallest(10, "execucao").iterrows():
        linhas.append(f"| {org} | {bi(r['atualizado'])} | {bi(r['realizado'])} | {pct(r['execucao'])} |")

    linhas += [f"\n## Funções com menor execução ({ultimo_fechado}, orçamento ≥ R$ 5 bi)\n",
               "| Função | Orçamento atualizado | Execução |", "|---|---|---|"]
    for fn, r in funcoes.nsmallest(8, "execucao").iterrows():
        linhas.append(f"| {fn} | {bi(r['atualizado'])} | {pct(r['execucao'])} |")

    (DOCS / "achados.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))


if __name__ == "__main__":
    main()
