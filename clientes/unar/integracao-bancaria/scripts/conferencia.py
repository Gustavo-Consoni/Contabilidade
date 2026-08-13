"""Planilha de conferencia: o mesmo resultado do .txt, em formato legivel.

O .txt tem 43 campos, quase todos vazios ou constantes — ninguem confere aquilo.
Esta planilha mostra so o que uma pessoa precisa olhar para dizer "esta certo":
o lancamento como veio do banco, ao lado do que o processo decidiu.

Gerada junto com o .txt por processar.py.
"""

from __future__ import annotations

import pandas as pd

COLUNAS = {
    "Seq": "seq",
    "Data": "data",
    "Documento": "texto",
    "Identificação": "texto",
    "Descrição": "texto",
    "Valor": "valor",
    "Conta Débito": "texto",
    "Conta Crédito": "texto",
    "Cód. Hist.": "texto",
    "Histórico (vai para o razão)": "texto",
    "Situação": "texto",
}

VERMELHO = "FFF4CCCC"
AMARELO = "FFFFF2CC"
CINZA = "FFEFEFEF"


def _situacao(motivo, origem) -> str:
    if pd.notna(motivo):
        return str(motivo)
    if origem and origem.startswith("de-para — conferir"):
        return origem[len("de-para — ") :].upper()
    if origem and origem != "de-para":
        return f"OK — {origem}"
    return "OK"


def montar(
    lancamentos: pd.DataFrame,
    campos: pd.DataFrame,
    motivos: pd.Series,
    origens: pd.Series,
) -> pd.DataFrame:
    """Junta o lancamento original com o que saiu no arquivo."""
    situacao = [_situacao(m, o) for m, o in zip(motivos, origens)]
    return pd.DataFrame(
        {
            "Seq": range(1, len(lancamentos) + 1),
            "Data": pd.to_datetime(lancamentos["Data"]).values,
            "Documento": lancamentos["Documento"].values,
            "Identificação": lancamentos["Identificação"].values,
            "Descrição": lancamentos["Descrição"].values,
            "Valor": lancamentos["Débito"].astype(float).values,
            "Conta Débito": campos[3].values,
            "Conta Crédito": campos[4].values,
            "Cód. Hist.": campos[13].values,
            "Histórico (vai para o razão)": campos[33].values,
            "Situação": situacao,
        }
    )


def _reais(numero: float) -> str:
    """1234.5 -> 'R$ 1.234,50'"""
    return "R$ " + f"{numero:,.2f}".translate(str.maketrans(",.", ".,"))


def _resumo(tabela: pd.DataFrame, contexto: dict) -> pd.DataFrame:
    conferir = tabela["Situação"].str.startswith("CONFERIR")
    pendentes = ~tabela["Situação"].str.startswith("OK") & ~conferir
    por_regra = tabela["Situação"].str.startswith("OK —")
    linhas = [
        ("Empresa", contexto["empresa"]),
        ("Banco", contexto["banco"]),
        ("Competência", contexto["competencia"]),
        ("Arquivo de origem", contexto["origem"]),
        ("", ""),
        ("Lançamentos no extrato", contexto["total_extrato"]),
        ("Descartados (sem débito)", contexto["descartados"]),
        ("A lançar", len(tabela)),
        ("", ""),
        ("Resolvidos pelo de-para", int((~pendentes & ~por_regra).sum())),
        ("Resolvidos por regra", int(por_regra.sum())),
        ("Pendentes de decisão", int(pendentes.sum())),
        ("Marcadas para conferir", int(conferir.sum())),
        ("", ""),
        ("Valor total a lançar", _reais(tabela["Valor"].sum())),
        ("Valor das linhas pendentes", _reais(tabela.loc[pendentes, "Valor"].sum())),
    ]
    return pd.DataFrame(linhas, columns=["Resumo", ""])


def gravar(tabela: pd.DataFrame, caminho: str, contexto: dict) -> None:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    with pd.ExcelWriter(caminho, engine="openpyxl") as writer:
        _resumo(tabela, contexto).to_excel(writer, sheet_name="RESUMO", index=False)
        tabela.to_excel(writer, sheet_name="LANÇAMENTOS", index=False)

        resumo = writer.sheets["RESUMO"]
        resumo.column_dimensions["A"].width = 30
        resumo.column_dimensions["B"].width = 46
        for linha in resumo.iter_rows(min_row=1, max_row=1):
            for celula in linha:
                celula.font = Font(bold=True)

        aba = writer.sheets["LANÇAMENTOS"]
        larguras = {
            "Seq": 6, "Data": 12, "Documento": 18, "Identificação": 34,
            "Descrição": 60, "Valor": 14, "Conta Débito": 17,
            "Conta Crédito": 17, "Cód. Hist.": 11,
            "Histórico (vai para o razão)": 70, "Situação": 46,
        }
        for posicao, nome in enumerate(tabela.columns, start=1):
            letra = get_column_letter(posicao)
            aba.column_dimensions[letra].width = larguras.get(nome, 18)

        cabecalho = PatternFill("solid", fgColor=CINZA)
        for celula in aba[1]:
            celula.font = Font(bold=True)
            celula.fill = cabecalho
            celula.alignment = Alignment(vertical="center", wrap_text=True)
        aba.freeze_panes = "A2"
        aba.auto_filter.ref = aba.dimensions

        col_data = list(tabela.columns).index("Data") + 1
        col_valor = list(tabela.columns).index("Valor") + 1
        col_situacao = list(tabela.columns).index("Situação") + 1

        # texto explicito: se ficar em General, o Excel "conserta" 056 para 56
        colunas_texto = [
            list(tabela.columns).index(nome) + 1
            for nome in ("Conta Débito", "Conta Crédito", "Cód. Hist.")
        ]

        destaque = PatternFill("solid", fgColor=VERMELHO)
        atencao = PatternFill("solid", fgColor=AMARELO)
        for linha in range(2, len(tabela) + 2):
            aba.cell(row=linha, column=col_data).number_format = "DD/MM/YYYY"
            aba.cell(row=linha, column=col_valor).number_format = "#,##0.00"
            for coluna in colunas_texto:
                aba.cell(row=linha, column=coluna).number_format = "@"
            situacao = str(aba.cell(row=linha, column=col_situacao).value)
            cor = None
            if situacao.startswith("CONFERIR"):
                cor = atencao
            elif not situacao.startswith("OK"):
                cor = destaque
            if cor:
                for coluna in range(1, len(tabela.columns) + 1):
                    aba.cell(row=linha, column=coluna).fill = cor
