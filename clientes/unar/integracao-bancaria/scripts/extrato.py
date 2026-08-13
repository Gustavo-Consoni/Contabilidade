"""Leitura do extrato N-800 (relatorio paginado do sistema da Unar).

A aba "Page1" e o relatorio cru: cabecalho repetido a cada pagina, linhas em
branco entre os lancamentos e colunas em posicoes que nao coincidem com as do
titulo (celulas mescladas). Este modulo devolve so a tabela.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass

import pandas as pd

COLUNAS = ["Data", "Documento", "Identificação", "Descrição", "Crédito", "Débito"]


@dataclass
class Extrato:
    lancamentos: pd.DataFrame
    periodo_inicio: pd.Timestamp | None
    periodo_fim: pd.Timestamp | None
    conta: str | None

    @property
    def competencia(self) -> str | None:
        """AAAA-MM deduzido do periodo do relatorio."""
        if self.periodo_inicio is None:
            return None
        return self.periodo_inicio.strftime("%Y-%m")


def _linha_de_cabecalho(bruto: pd.DataFrame) -> int:
    for i in bruto.index:
        valores = {str(v).strip() for v in bruto.loc[i] if pd.notna(v)}
        if "Data" in valores and "Débito" in valores:
            return i
    raise ValueError("cabecalho nao encontrado: nenhuma linha tem 'Data' e 'Débito'")


def _posicoes_dos_titulos(bruto: pd.DataFrame, linha: int) -> dict[str, int]:
    achados = {}
    for col, valor in bruto.loc[linha].items():
        rotulo = str(valor).strip()
        if rotulo in COLUNAS:
            achados[rotulo] = col
    faltando = set(COLUNAS) - set(achados)
    if faltando:
        raise ValueError(f"colunas ausentes no cabecalho: {sorted(faltando)}")
    return achados


def _colunas_de_dados(
    bruto: pd.DataFrame, titulos: dict[str, int], linhas_dados: list[int]
) -> dict[str, int]:
    """O titulo pode estar numa coluna e o dado em outra (celula mesclada).

    Para cada titulo, procura entre a coluna dele e a do titulo seguinte a que
    de fato tem conteudo nas linhas de dados.
    """
    ordenados = sorted(titulos.items(), key=lambda kv: kv[1])
    dados = bruto.loc[linhas_dados]
    resultado = {}
    for pos, (nome, col_titulo) in enumerate(ordenados):
        limite = ordenados[pos + 1][1] if pos + 1 < len(ordenados) else bruto.shape[1]
        candidatas = [c for c in bruto.columns if col_titulo <= c < limite]
        preenchimento = {c: dados[c].notna().sum() for c in candidatas}
        melhor = max(preenchimento, key=preenchimento.get)
        if preenchimento[melhor] == 0:
            raise ValueError(f"coluna '{nome}': nenhuma coluna com dados")
        resultado[nome] = melhor
    return resultado


def _metadados(bruto: pd.DataFrame, ate: int) -> tuple:
    inicio = fim = conta = None
    for i in bruto.index[:ate]:
        for valor in bruto.loc[i]:
            if not isinstance(valor, str):
                continue
            if m := re.search(r"Período:\s*(\S+)\s*à\s*(\S+)", valor):
                inicio = pd.to_datetime(m.group(1), dayfirst=True, errors="coerce")
                fim = pd.to_datetime(m.group(2), dayfirst=True, errors="coerce")
            elif m := re.match(r"\s*Conta:\s*(.+)", valor):
                conta = m.group(1).strip()
    return inicio, fim, conta


def ler(caminho: str, aba: str = "Page1") -> Extrato:
    bruto = pd.read_excel(caminho, sheet_name=aba, header=None)

    linha_cab = _linha_de_cabecalho(bruto)
    titulos = _posicoes_dos_titulos(bruto, linha_cab)

    # linhas de dados: tem data de verdade em alguma coluna, e nao sao cabecalho
    cabecalhos = {
        i
        for i in bruto.index
        if {str(v).strip() for v in bruto.loc[i] if pd.notna(v)} >= {"Data", "Débito"}
    }
    tem_data = bruto.map(lambda v: isinstance(v, (datetime.datetime, pd.Timestamp))).any(
        axis=1
    )
    linhas_dados = [i for i in bruto.index[tem_data] if i not in cabecalhos]
    if not linhas_dados:
        raise ValueError("nenhuma linha de lancamento encontrada")

    colunas = _colunas_de_dados(bruto, titulos, linhas_dados)
    tabela = bruto.loc[linhas_dados, [colunas[c] for c in COLUNAS]].copy()
    tabela.columns = COLUNAS
    tabela = tabela.reset_index(drop=True)

    tabela["Data"] = pd.to_datetime(tabela["Data"], errors="coerce")
    for col in ("Crédito", "Débito"):
        tabela[col] = pd.to_numeric(tabela[col], errors="coerce").fillna(0)

    inicio, fim, conta = _metadados(bruto, linha_cab)
    return Extrato(tabela, inicio, fim, conta)
