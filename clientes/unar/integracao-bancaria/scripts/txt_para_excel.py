"""Converte o .txt de importacao em .xlsx, campo a campo.

    python scripts/txt_para_excel.py saida/2026-07/importacao-itau-08068-4-2026-07.txt

Mesmo conteudo, mesma ordem, um campo por coluna. Tudo gravado como texto para
o Excel nao comer zero a esquerda nem transformar data em numero.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

import config

# Nomes vindos da aba BASE IMPORTAÇÃO do processo-manual.xlsx.
CAMPOS = [
    "Nome Abreviado", "Código Sequencial", "Dt Lançamento contábil", "Conta Debito",
    "Conta Credito", "Num Lote", "Valor", "Histor1", "Histor2", "Histor3", "zera",
    "ccusto debito", "ccusto credito", "cod hist", "nr docto", "Atualizado",
    "Sistema", "AbrevEmpOrig", "Histor4", "Mês", "Histor5", "Histor6", "Histor7",
    "Histor8", "Histor9", "Histor10", "GrupoLanc", "Concilia", "Ajuste",
    "TipoAjuste", "CodMoedaEst", "ValMoedaEst", "campo nulo", "campo novo1",
    "campo novo2", "campo novo3", "campo novo4", "campo novo5", "campo novo6",
    "campo novo7", "campo novo8", "campo novo9", "campo novo10",
]


def converter(origem: Path, destino: Path | None = None, cabecalho: bool = True) -> Path:
    destino = destino or origem.with_suffix(".xlsx")
    linhas = [
        linha.split("|")
        for linha in origem.read_text(encoding=config.ENCODING_SAIDA).splitlines()
        if linha
    ]
    larguras = {len(linha) for linha in linhas}
    if larguras != {len(CAMPOS)}:
        raise ValueError(f"esperado {len(CAMPOS)} campos por linha, veio {sorted(larguras)}")

    tabela = pd.DataFrame(linhas, columns=CAMPOS if cabecalho else None, dtype=str)

    with pd.ExcelWriter(destino, engine="openpyxl") as writer:
        tabela.to_excel(writer, sheet_name="IMPORTAÇÃO", index=False, header=cabecalho)
        aba = writer.sheets["IMPORTAÇÃO"]
        for linha in aba.iter_rows():
            for celula in linha:
                celula.number_format = "@"  # texto: preserva 056 e 01/07/2026
        if cabecalho:
            from openpyxl.styles import Font

            for celula in aba[1]:
                celula.font = Font(bold=True)
            aba.freeze_panes = "A2"

    return destino


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("txt", type=Path, help="arquivo de importação gerado")
    ap.add_argument("--sem-cabecalho", action="store_true", help="igual ao .txt, sem nomes")
    args = ap.parse_args()

    destino = converter(args.txt, cabecalho=not args.sem_cabecalho)
    linhas = len(destino.read_bytes()) and sum(
        1 for _ in args.txt.read_text(encoding="utf-8").splitlines() if _
    )
    print(f"gerado: {destino}  ({linhas} linhas, {len(CAMPOS)} colunas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
