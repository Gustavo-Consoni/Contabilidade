"""Montagem das 43 colunas e gravacao do .txt de importacao.

O mapa de cada coluna esta em ../mapeamento.md. Os campos marcados "x1"/"X1" na
planilha do contador sao marcadores de vazio e saem em branco.
"""

from __future__ import annotations

import unicodedata

import pandas as pd

import config

TOTAL_CAMPOS = 43

# Complemento de historico: a montagem depende da conta debito.
COMPLEMENTO_COM_DOCUMENTO = (
    "Descrição Historico",
    "Documento",
    "Identificação",
    "Descrição",
)
COMPLEMENTO_SEM_DOCUMENTO = ("Descrição Historico", "Identificação", "Descrição")


def _sem_acento(texto: str) -> str:
    """CAFÉ -> CAFE, mantendo o resto igual.

    O 'ç' vira 'c', 'ã' vira 'a'. Nao mexe em pontuacao nem em numero.
    """
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def _texto(valor) -> str:
    if pd.isna(valor):
        return ""
    texto = str(valor).strip()
    return _sem_acento(texto) if config.REMOVER_ACENTOS_DA_SAIDA else texto


def _valor(numero) -> str:
    """Decimal com virgula, 2 casas, sem separador de milhar."""
    return f"{float(numero):.2f}".replace(".", ",")


def _codigo_historico(valor) -> str:
    """Sempre 3 digitos, com zero a esquerda: 56 -> '056'.

    Nao da para confiar no que vem do de-para. O Excel guarda '056' como o
    numero 56, e o pandas le como 56.0 — os dois quebram a importacao. Normaliza
    aqui, na saida, que e onde o formato importa.
    """
    if pd.isna(valor):
        return ""
    try:
        return str(int(float(valor))).zfill(3)
    except (TypeError, ValueError):
        return _texto(valor)


def complemento_historico(lanc: pd.Series) -> str:
    """Monta o campo 34, escolhendo a montagem pela conta debito.

    Conta comecando com 2.1.1.001 leva o Documento; as demais, nao.

    Junta com um espaco entre cada parte, como o CONCATENATE do Excel — parte
    vazia produz espaco duplo, que e o que o sistema sempre recebeu.
    """
    conta = _texto(lanc.get("Cta Contábil"))
    partes = (
        COMPLEMENTO_COM_DOCUMENTO
        if conta.startswith(config.PREFIXO_COM_DOCUMENTO)
        else COMPLEMENTO_SEM_DOCUMENTO
    )
    return " ".join(_texto(lanc.get(p)) for p in partes)


def montar(
    lancamentos: pd.DataFrame, competencia: str, conta_credito: str
) -> pd.DataFrame:
    """conta_credito: a conta contabil do banco de onde saiu o dinheiro."""
    if not conta_credito:
        raise ValueError("conta credito nao informada")
    mes = competencia.split("-")[1]

    linhas = []
    for posicao, (_, lanc) in enumerate(lancamentos.iterrows(), start=1):
        campos = [""] * TOTAL_CAMPOS
        campos[0] = config.NOME_ABREVIADO
        campos[1] = str(posicao)
        campos[2] = pd.to_datetime(lanc["Data"]).strftime("%d/%m/%Y")
        campos[3] = _texto(lanc["Cta Contábil"])
        campos[4] = conta_credito
        campos[6] = _valor(lanc["Débito"])
        campos[10] = "N"
        campos[13] = _codigo_historico(lanc["Cod Historico"])
        campos[15] = "n"
        campos[16] = config.SISTEMA
        campos[19] = mes
        campos[26] = str(posicao)
        campos[27] = "N"
        campos[28] = "N"
        campos[31] = "0"
        campos[33] = complemento_historico(lanc)
        campos[41] = "N"
        linhas.append(campos)

    return pd.DataFrame(linhas)


def gravar(campos: pd.DataFrame, caminho: str) -> None:
    if campos.shape[1] != TOTAL_CAMPOS:
        raise ValueError(f"esperado {TOTAL_CAMPOS} campos, veio {campos.shape[1]}")
    conteudo = "".join("|".join(linha) + "\r\n" for linha in campos.astype(str).values)

    # Windows-1252, nao UTF-8: ver config.ENCODING_SAIDA. Se algum caractere nao
    # couber, avisa qual — melhor parar do que gravar '?' no meio do historico.
    try:
        dados = conteudo.encode(config.ENCODING_SAIDA)
    except UnicodeEncodeError as erro:
        ruim = conteudo[erro.start : erro.end]
        linha = conteudo[: erro.start].count("\n") + 1
        raise ValueError(
            f"linha {linha}: o caractere {ruim!r} não existe em "
            f"{config.ENCODING_SAIDA}. Corrija o texto na origem ou troque "
            f"config.ENCODING_SAIDA."
        ) from erro

    with open(caminho, "wb") as arquivo:
        arquivo.write(dados)
