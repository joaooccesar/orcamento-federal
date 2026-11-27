"""
Baixa os arquivos de Orçamento da Despesa do Portal da Transparência para data/raw/.

Por padrão baixa o ano atual e os dois anteriores. Anos já baixados e fechados
são pulados; o ano corrente é sempre baixado de novo, porque ainda muda.

Uso:
    python src/download.py              # ano atual e os 2 anteriores
    python src/download.py 2022 2023    # anos específicos

Se o Portal bloquear o download automático, baixe manualmente em
https://portaldatransparencia.gov.br/download-de-dados/orcamento-despesa
e salve como data/raw/AAAA_OrcamentoDespesa.zip.
"""

from __future__ import annotations

import sys
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
URL = "https://portaldatransparencia.gov.br/download-de-dados/orcamento-despesa/{ano}"


def baixar(ano: int, forcar: bool) -> None:
    destino = RAW / f"{ano}_OrcamentoDespesa.zip"
    if destino.exists() and not forcar:
        print(f"{ano}: já existe, pulando")
        return

    print(f"{ano}: baixando...")
    req = urllib.request.Request(URL.format(ano=ano), headers={"User-Agent": "Mozilla/5.0"})
    temporario = destino.with_suffix(".tmp")
    with urllib.request.urlopen(req, timeout=120) as resp, open(temporario, "wb") as f:
        f.write(resp.read())

    if not zipfile.is_zipfile(temporario):
        temporario.unlink()
        raise RuntimeError(f"{ano}: o Portal não devolveu um ZIP (download bloqueado?)")
    temporario.replace(destino)
    print(f"{ano}: ok ({destino.stat().st_size / 1e6:.1f} MB)")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    ano_atual = date.today().year
    anos = [int(a) for a in sys.argv[1:]] or [ano_atual - 2, ano_atual - 1, ano_atual]
    for ano in anos:
        baixar(ano, forcar=(ano >= ano_atual))


if __name__ == "__main__":
    main()
