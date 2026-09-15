"""Leitura do extrato bancario em PDF, baixado direto do banco.

Nao confundir com o extrato da integracao-bancaria: aquele e o relatorio N-800
em Excel, exportado do sistema da Unar. Este e o PDF do proprio banco, e tem
outro formato.

Estrutura (Santander Empresas):

    ASSOCIACAO EDUCACIONAL DE ARARAS   Agência: 3540  Conta: 130007182
    Períodos: 01/06/2026 a 30/06/2026
    Data Histórico Documento Valor (R$) Saldo (R$)
    16/06/2026 0,01 0,90
    16/06/2026 -4.000,00 0,89

O PDF vem em ordem cronologica INVERTIDA — o dia mais recente primeiro, e
dentro do dia o ultimo lancamento primeiro. Em vez de confiar nisso, a ordem e
detectada comparando a primeira e a ultima data do arquivo.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

LINHA = re.compile(
    r"^(?P<data>\d{2}/\d{2}/\d{4})\s+"
    r".*?"
    r"(?P<valor>-?[\d.]+,\d{2})\s+"
    r"(?P<saldo>-?[\d.]+,\d{2})\s*$"
)
CABECALHO = re.compile(r"Agência:\s*(?P<agencia>[\d-]+)\s+Conta:\s*(?P<conta>[\d-]+)")
PERIODO = re.compile(r"Períodos?:\s*(\d{2}/\d{2}/\d{4})\s*a\s*(\d{2}/\d{2}/\d{4})")


def _numero(texto: str) -> float:
    return float(texto.replace(".", "").replace(",", "."))


def _data(texto: str) -> datetime.date:
    return datetime.datetime.strptime(texto, "%d/%m/%Y").date()


@dataclass
class Extrato:
    arquivo: str
    agencia: str = ""
    conta: str = ""
    periodo_inicio: datetime.date | None = None
    periodo_fim: datetime.date | None = None
    saldos: dict = field(default_factory=dict)  # data -> saldo final do dia
    invertido: bool = False


def ler(caminho: str | Path) -> Extrato:
    extrato = Extrato(arquivo=Path(caminho).name)
    encontrados: list[tuple[datetime.date, float]] = []

    with pdfplumber.open(caminho) as pdf:
        for pagina in pdf.pages:
            for linha in (pagina.extract_text() or "").splitlines():
                if not extrato.conta and (m := CABECALHO.search(linha)):
                    extrato.agencia = m.group("agencia")
                    extrato.conta = m.group("conta")
                if extrato.periodo_inicio is None and (m := PERIODO.search(linha)):
                    extrato.periodo_inicio = _data(m.group(1))
                    extrato.periodo_fim = _data(m.group(2))
                if m := LINHA.match(linha):
                    encontrados.append((_data(m.group("data")), _numero(m.group("saldo"))))

    if not encontrados:
        raise ValueError(f"{extrato.arquivo}: nenhum lançamento encontrado")

    # descobre a ordem em vez de assumir
    extrato.invertido = encontrados[0][0] > encontrados[-1][0]
    sequencia = reversed(encontrados) if extrato.invertido else encontrados
    for data, saldo in sequencia:
        extrato.saldos[data] = saldo  # o ultimo do dia sobrescreve: e o saldo final

    return extrato
