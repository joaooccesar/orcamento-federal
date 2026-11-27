"""
ETL do Orçamento da Despesa do Governo Federal (Portal da Transparência).

Lê os arquivos AAAA_OrcamentoDespesa.zip (ou .csv) de data/raw/, limpa e
padroniza os dados e gera um modelo estrela pronto para o Power BI em
data/processed/:

    fato_orcamento.csv   -> valores por ano x unidade x função x subfunção x programa x ação x grupo
    dim_ano.csv          -> ano e status (fechado / em andamento)
    dim_orgao.csv        -> unidade orçamentária -> órgão subordinado -> órgão superior
    dim_funcao.csv, dim_subfuncao.csv, dim_programa.csv, dim_acao.csv
    dim_grupo.csv        -> grupo de despesa, categoria econômica e tipo (primária / dívida / reserva)

Uso:
    python src/etl.py
"""

from __future__ import annotations

import io
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
PROCESSED = RAIZ / "data" / "processed"

# Nome original da coluna -> nome padronizado
COLUNAS = {
    "EXERCÍCIO": "ano",
    "CÓDIGO ÓRGÃO SUPERIOR": "cod_orgao_superior",
    "NOME ÓRGÃO SUPERIOR": "orgao_superior",
    "CÓDIGO ÓRGÃO SUBORDINADO": "cod_orgao_subordinado",
    "NOME ÓRGÃO SUBORDINADO": "orgao_subordinado",
    "CÓDIGO UNIDADE ORÇAMENTÁRIA": "cod_unidade",
    "NOME UNIDADE ORÇAMENTÁRIA": "unidade",
    "CÓDIGO FUNÇÃO": "cod_funcao",
    "NOME FUNÇÃO": "funcao",
    "CÓDIGO SUBFUNÇÃO": "cod_subfuncao",
    "NOME SUBFUNÇÃO": "subfuncao",
    "CÓDIGO PROGRAMA ORÇAMENTÁRIO": "cod_programa",
    "NOME PROGRAMA ORÇAMENTÁRIO": "programa",
    "CÓDIGO AÇÃO": "cod_acao",
    "NOME AÇÃO": "acao",
    "CÓDIGO CATEGORIA ECONÔMICA": "cod_categoria",
    "NOME CATEGORIA ECONÔMICA": "categoria",
    "CÓDIGO GRUPO DE DESPESA": "cod_grupo",
    "NOME GRUPO DE DESPESA": "grupo",
    "CÓDIGO ELEMENTO DE DESPESA": "cod_elemento",
    "NOME ELEMENTO DE DESPESA": "elemento",
    "ORÇAMENTO INICIAL (R$)": "inicial",
    "ORÇAMENTO ATUALIZADO (R$)": "atualizado",
    "ORÇAMENTO EMPENHADO (R$)": "empenhado",
    "ORÇAMENTO REALIZADO (R$)": "realizado",
}
VALORES = ["inicial", "atualizado", "empenhado", "realizado"]

# Grão da tabela fato. O elemento de despesa fica de fora de propósito:
# o orçamento é lançado no elemento genérico "00 - Não informado", enquanto a
# execução cai nos elementos específicos (39, 30, 11...). Comparar orçado vs.
# realizado por elemento gera "orçamento negativo" e execução acima de 100%.
GRAO = ["ano", "cod_unidade", "cod_funcao", "cod_subfuncao",
        "cod_programa", "cod_acao", "cod_grupo"]

# Grupos de despesa (GND) ligados à dívida pública
GRUPOS_DIVIDA = {"2", "6"}      # 2 = Juros e Encargos, 6 = Amortização/Refinanciamento
GRUPO_RESERVA = "9"             # Reserva de Contingência


def ler_arquivo(caminho: Path) -> pd.DataFrame:
    """Lê um CSV do Portal (latin-1, ';', números em formato brasileiro)."""
    if caminho.suffix.lower() == ".zip":
        with zipfile.ZipFile(caminho) as z:
            nome_csv = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            conteudo = io.BytesIO(z.read(nome_csv))
    else:
        conteudo = caminho

    df = pd.read_csv(conteudo, sep=";", encoding="latin-1", dtype=str)
    df = df.rename(columns=COLUNAS)[list(COLUNAS.values())]

    for col in VALORES:
        df[col] = (df[col].str.replace(".", "", regex=False)
                          .str.replace(",", ".", regex=False)
                          .astype(float))
    for col in [c for c in df.columns if c not in VALORES]:
        df[col] = df[col].str.strip()
    df["ano"] = df["ano"].astype(int)
    return df


def carregar_brutos() -> pd.DataFrame:
    arquivos = sorted(RAW.glob("*_OrcamentoDespesa.zip")) or sorted(RAW.glob("*_OrcamentoDespesa.csv"))
    if not arquivos:
        raise SystemExit(f"Nenhum arquivo *_OrcamentoDespesa encontrado em {RAW}")
    print("Lendo:", ", ".join(a.name for a in arquivos))
    return pd.concat([ler_arquivo(a) for a in arquivos], ignore_index=True)


def tipo_despesa(cod_grupo: str) -> str:
    if cod_grupo in GRUPOS_DIVIDA:
        return "Dívida"
    if cod_grupo == GRUPO_RESERVA:
        return "Reserva de contingência"
    return "Primária"


def dimensao(df: pd.DataFrame, chave: str, atributos: list[str]) -> pd.DataFrame:
    """Uma linha por chave, usando o nome do ano mais recente (nomes mudam entre anos)."""
    return (df.sort_values("ano")
              .drop_duplicates(chave, keep="last")[[chave] + atributos]
              .sort_values(chave)
              .reset_index(drop=True))


def salvar(df: pd.DataFrame, nome: str) -> None:
    # Formato brasileiro (';' e vírgula decimal): o Power BI em pt-BR lê sem ajuste.
    df.to_csv(PROCESSED / f"{nome}.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")
    try:  # Parquet é opcional (precisa do pyarrow)
        df.to_parquet(PROCESSED / f"{nome}.parquet", index=False)
    except ImportError:
        pass


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    bruto = carregar_brutos()

    # ---- Diagnóstico de qualidade -------------------------------------------
    negativos = (bruto["inicial"] < 0).sum()
    print(f"Linhas brutas: {len(bruto):,}".replace(",", "."))
    print(f"Linhas com orçamento inicial negativo (nível elemento): {negativos:,}".replace(",", "."))

    # ---- Tabela fato ---------------------------------------------------------
    fato = bruto.groupby(GRAO, as_index=False)[VALORES].sum()
    fato = fato[(fato[VALORES] != 0).any(axis=1)]

    # Garantia: a agregação não pode perder nem criar dinheiro
    totais_bruto = bruto.groupby("ano")[VALORES].sum()
    totais_fato = fato.groupby("ano")[VALORES].sum()
    pd.testing.assert_frame_equal(totais_bruto, totais_fato, check_exact=False, rtol=1e-9)

    # ---- Dimensões -----------------------------------------------------------
    ano_atual = date.today().year
    dim_ano = pd.DataFrame({"ano": sorted(fato["ano"].unique())})
    dim_ano["status"] = dim_ano["ano"].map(lambda a: "Em andamento" if a >= ano_atual else "Fechado")

    dim_grupo = dimensao(bruto, "cod_grupo", ["grupo", "cod_categoria", "categoria"])
    dim_grupo["tipo_despesa"] = dim_grupo["cod_grupo"].map(tipo_despesa)

    tabelas = {
        "fato_orcamento": fato,
        "dim_ano": dim_ano,
        "dim_orgao": dimensao(bruto, "cod_unidade", ["unidade", "cod_orgao_subordinado",
                                                      "orgao_subordinado", "cod_orgao_superior",
                                                      "orgao_superior"]),
        "dim_funcao": dimensao(bruto, "cod_funcao", ["funcao"]),
        "dim_subfuncao": dimensao(bruto, "cod_subfuncao", ["subfuncao"]),
        "dim_programa": dimensao(bruto, "cod_programa", ["programa"]),
        "dim_acao": dimensao(bruto, "cod_acao", ["acao"]),
        "dim_grupo": dim_grupo,
    }
    for nome, tabela in tabelas.items():
        salvar(tabela, nome)
        print(f"  {nome:<16} {len(tabela):>7,} linhas".replace(",", "."))

    resumo = totais_fato / 1e9
    resumo["execucao_%"] = resumo["realizado"] / resumo["atualizado"] * 100
    print("\nTotais por ano (R$ bilhões):")
    print(resumo.round(1).to_string())
    print(f"\nArquivos salvos em {PROCESSED}")


if __name__ == "__main__":
    main()
