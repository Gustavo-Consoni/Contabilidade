"""Leitura do razao analitico em PDF, exportado do sistema contabil.

Estrutura do relatorio:

    ASSOCIAÇÃO EDUCACIONAL DE ARARAS
    Razão analítico                                        Folha: 1
    Período: 01/06/2026 até 30/06/2026
    Red. C/ Partida Documento Data Histórico Débito Crédito Saldo
    Cód. Red.: 8 Conta: 1.1.1.002.00001-7 - BANCO SANTANDER ... Saldo anterior: 0,00D
    1 5 8 7 1.1.2.001.000 00000000 02/06/2026REC MOV TIT ... 758,51 0,00 758,51D

Cada lancamento traz o saldo corrente da conta. O saldo final do dia e o do
ultimo lancamento daquele dia. O sufixo D/C diz o sinal: D (devedor) e positivo
para conta de banco, C (credor) e negativo.

O historico quebra em varias linhas; so a primeira tem os valores, e e a unica
que interessa aqui.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

# data colada no historico, e no fim: debito, credito, saldo com sufixo D/C
LINHA = re.compile(
    r"(?P<data>\d{2}/\d{2}/\d{4})"
    r".*?"
    r"(?P<debito>[\d.]+,\d{2})\s+"
    r"(?P<credito>[\d.]+,\d{2})\s+"
    r"(?P<saldo>[\d.]+,\d{2})(?P<dc>[DC])\s*$"
)
CABECALHO_CONTA = re.compile(
    r"Conta:\s*(?P<conta>[\d.]+)-?\d*\s*-\s*(?P<descricao>.+?)\s+Saldo anterior:"
    r"\s*(?P<saldo>[\d.]+,\d{2})(?P<dc>[DC])"
)
PERIODO = re.compile(r"Período:\s*(\d{2}/\d{2}/\d{4})\s*até\s*(\d{2}/\d{2}/\d{4})")
CONTRAPARTIDA = re.compile(r"\b(\d\.\d\.\d\.\d{3}\.\d+)")


def _numero(texto: str) -> float:
    return float(texto.replace(".", "").replace(",", "."))


def _data(texto: str) -> datetime.date:
    return datetime.datetime.strptime(texto, "%d/%m/%Y").date()


@dataclass
class Razao:
    arquivo: str
    conta: str = ""
    descricao: str = ""
    periodo_inicio: datetime.date | None = None
    periodo_fim: datetime.date | None = None
    saldo_anterior: float = 0.0
    saldos: dict = field(default_factory=dict)  # data -> saldo final do dia
    contrapartidas: dict = field(default_factory=dict)  # data -> {conta: valor}

    def movimento_contra(self, prefixo: str) -> dict:
        """Por dia, quanto saiu desta conta para contas que começam com prefixo.

        Positivo = saiu daqui para lá (crédito nesta conta).
        """
        resultado = {}
        for data, contas in self.contrapartidas.items():
            total = sum(v for c, v in contas.items() if c.startswith(prefixo))
            if total:
                resultado[data] = total
        return resultado


def ler(caminho: str | Path) -> Razao:
    razao = Razao(arquivo=Path(caminho).name)
    with pdfplumber.open(caminho) as pdf:
        for pagina in pdf.pages:
            for linha in (pagina.extract_text() or "").splitlines():
                if not razao.conta and (m := CABECALHO_CONTA.search(linha)):
                    razao.conta = m.group("conta").rstrip(".")
                    razao.descricao = m.group("descricao").strip()
                    sinal = 1 if m.group("dc") == "D" else -1
                    razao.saldo_anterior = _numero(m.group("saldo")) * sinal
                if razao.periodo_inicio is None and (m := PERIODO.search(linha)):
                    razao.periodo_inicio = _data(m.group(1))
                    razao.periodo_fim = _data(m.group(2))

                if not (m := LINHA.search(linha)):
                    continue
                data = _data(m.group("data"))
                sinal = 1 if m.group("dc") == "D" else -1
                razao.saldos[data] = _numero(m.group("saldo")) * sinal

                # a contrapartida e a conta citada antes da data
                antes = linha[: m.start("data")]
                if achadas := CONTRAPARTIDA.findall(antes):
                    conta = achadas[-1]
                    valor = _numero(m.group("credito")) - _numero(m.group("debito"))
                    por_dia = razao.contrapartidas.setdefault(data, {})
                    por_dia[conta] = por_dia.get(conta, 0.0) + valor

    if not razao.saldos:
        raise ValueError(f"{razao.arquivo}: nenhum lançamento encontrado")
    return razao
