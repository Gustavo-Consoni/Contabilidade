"""Contas contabeis dos bancos da Unar.

Fonte: clientes/unar/referencia/BANCOS.xlsx, aba Planilha1 — duas colunas, sem cabecalho:
conta contabil e descricao da conta bancaria.

A conta credito de todo lancamento e a conta do banco de onde saiu o dinheiro.
A Unar tem mais de uma conta no mesmo banco, entao "itau" nao identifica nada:
o que identifica e o numero da conta.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd

import config


def carregar(caminho: Path | None = None) -> dict[str, str]:
    """conta contabil -> descricao."""
    caminho = Path(caminho or config.CAMINHO_BANCOS)
    if not caminho.exists():
        raise FileNotFoundError(f"lista de bancos nao encontrada: {caminho}")
    tabela = pd.read_excel(caminho, sheet_name=config.ABA_BANCOS, header=None)
    return {
        str(conta).strip(): str(descricao).strip()
        for conta, descricao in tabela.itertuples(index=False)
        if pd.notna(conta)
    }


def apelido(conta: str, contas: dict[str, str] | None = None) -> str:
    """Nome curto e legivel para usar em nome de arquivo.

    'BANCO ITAU C/C 08068-4' -> 'itau-08068-4'
    """
    contas = contas if contas is not None else carregar()
    descricao = contas.get(conta, conta)
    limpo = unicodedata.normalize("NFKD", descricao)
    limpo = "".join(c for c in limpo if not unicodedata.combining(c)).lower()
    limpo = re.sub(r"\b(banco|bco|economica|federal|c/c|cc)\b", " ", limpo)
    limpo = re.sub(r"\(.*?\)", " ", limpo)
    limpo = re.sub(r"[^a-z0-9]+", "-", limpo).strip("-")
    return limpo or conta.replace(".", "")


def _numeros(texto: str) -> set[str]:
    """Grupos de digitos com 4+ caracteres, sem pontuacao — numeros de conta."""
    return {
        re.sub(r"\D", "", pedaco)
        for pedaco in re.findall(r"[\d][\d.\-]{3,}", texto)
        if len(re.sub(r"\D", "", pedaco)) >= 4
    }


def _mesmo_numero(citado: str, cadastrado: str) -> bool:
    """A conta costuma ser citada pelo final: '363-8' e '13.000363-8'.

    Por isso um numero identifica o outro quando e sufixo dele. Exige 4 digitos
    (garantido por _numeros) para nao casar por acaso.
    """
    return citado == cadastrado or cadastrado.endswith(citado) or citado.endswith(cadastrado)


def identificar(texto: str, contas: dict[str, str] | None = None) -> list[str]:
    """Contas cujo numero aparece no texto, inteiro ou pelo final.

    Serve para deduzir a conta credito do nome do arquivo e da metadata do
    extrato. Devolve lista: zero ou varios resultados significam que precisa de
    decisao humana — nunca escolhe sozinho no empate.
    """
    contas = contas if contas is not None else carregar()
    do_texto = _numeros(texto)
    if not do_texto:
        return []
    return [
        conta
        for conta, descricao in contas.items()
        if any(
            _mesmo_numero(citado, cadastrado)
            for citado in do_texto
            for cadastrado in _numeros(descricao)
        )
    ]
