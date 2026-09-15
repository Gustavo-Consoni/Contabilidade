"""Planilha de conferencia da conciliacao, para o contador revisar."""

from __future__ import annotations

import pandas as pd

VERMELHO = "FFF4CCCC"
CINZA = "FFEFEFEF"


def _reais(n: float) -> str:
    return "R$ " + f"{n:,.2f}".translate(str.maketrans(",.", ".,"))


def tabela(linhas) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Data": [l.data for l in linhas],
            "Saldo extratos": [l.extrato for l in linhas],
            "Saldo razões (CC)": [l.razao for l in linhas],
            "Movimento aplicação": [l.movimento_aplicacao for l in linhas],
            "Saldo aplicação": [l.aplicacao_acumulada for l in linhas],
            "Diferença": [l.divergencia for l in linhas],
            "Situação": ["OK" if l.bate else "DIVERGE" for l in linhas],
        }
    )


def gravar(caminho: str, tab: pd.DataFrame, contexto: dict) -> None:
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    diverge = tab["Situação"] == "DIVERGE"
    resumo = pd.DataFrame(
        [
            ("Empresa", contexto["empresa"]),
            ("Competência", contexto["competencia"]),
            ("", ""),
            ("Contas conciliadas", contexto["contas"]),
            ("", ""),
            ("Dias analisados", len(tab)),
            ("Dias que batem", int((~diverge).sum())),
            ("Dias que divergem", int(diverge.sum())),
            ("", ""),
            ("Saldo inicial da aplicação", _reais(contexto["inicial"])),
            ("  (deduzido, não informado)", f"{contexto['concordam']} de {len(tab)} dias concordam"),
            ("Tolerância", _reais(contexto["tolerancia"])),
        ],
        columns=["Resumo", ""],
    )

    with pd.ExcelWriter(caminho, engine="openpyxl") as w:
        resumo.to_excel(w, sheet_name="RESUMO", index=False)
        tab.to_excel(w, sheet_name="DIÁRIO", index=False)

        aba = w.sheets["RESUMO"]
        aba.column_dimensions["A"].width = 30
        aba.column_dimensions["B"].width = 60
        for c in aba[1]:
            c.font = Font(bold=True)

        aba = w.sheets["DIÁRIO"]
        for i, nome in enumerate(tab.columns, start=1):
            aba.column_dimensions[get_column_letter(i)].width = {
                "Data": 12, "Situação": 12
            }.get(nome, 20)
        for c in aba[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor=CINZA)
        aba.freeze_panes = "A2"
        aba.auto_filter.ref = aba.dimensions

        destaque = PatternFill("solid", fgColor=VERMELHO)
        col_situacao = list(tab.columns).index("Situação") + 1
        for linha in range(2, len(tab) + 2):
            aba.cell(row=linha, column=1).number_format = "DD/MM/YYYY"
            for col in range(2, 7):
                aba.cell(row=linha, column=col).number_format = "#,##0.00"
            if aba.cell(row=linha, column=col_situacao).value == "DIVERGE":
                for col in range(1, len(tab.columns) + 1):
                    aba.cell(row=linha, column=col).fill = destaque
