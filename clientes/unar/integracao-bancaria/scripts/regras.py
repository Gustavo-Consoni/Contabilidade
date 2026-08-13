"""Regras que resolvem lancamentos que o cruzamento direto nao resolve.

Cada regra so roda **depois** que a busca pela Identificacao falhou. A ordem
importa: quando o extrato traz o nome da pessoa e ela esta no de-para, vale a
entrada dela — nao a categoria generica. Rodar estas regras antes do cruzamento
direto trocaria a conta de 26 das 104 linhas de julho.
"""

from __future__ import annotations

import re

# Folha de pagamento. Quando a identificacao do extrato nao serve (e a propria
# empresa, esta vazia, ou o nome nao esta no de-para), a categoria aparece no
# Documento ou na Descricao. As chaves existem na BASE FORN.
#
# Ordem = prioridade: "13 SALARIO" tem de ganhar de "SALARIO".
FOLHA = [
    (r"13\s*SAL|DECIMO\s+TERCEIRO", "DECIMO TERCEIRO SALARIO"),
    (r"RESCISAO", "RESCISAO"),
    (r"FERIAS", "FERIAS"),
    (r"SALARIO", "SALARIO"),
]


def chave_de_folha(texto_normalizado: str) -> str | None:
    """Categoria de folha citada no texto, ou None se nenhuma aparece."""
    for padrao, chave in FOLHA:
        if re.search(padrao, texto_normalizado):
            return chave
    return None


def chave_de_transferencia(
    descricao_normalizada: str, contas_de_transferencia: set[str]
) -> str | None:
    """Banco de destino de uma transferencia entre contas da propria empresa.

    O extrato descreve assim: 'TRANSFERENCIA DA CC <origem> P/ CC <destino>'.
    So olha o trecho depois do 'P/' — no trecho inteiro o banco de origem
    tambem aparece, e a conta lancada seria a errada.

    Restrita as identificacoes que o de-para marca como transferencia entre
    contas. Procurar qualquer chave dentro da descricao acha coisa demais: em
    'EMPRESTIMO PARA PAGAMENTO DE CONTAS' acharia 'EMPRESTIMO' e lancaria em
    OUTRAS DESPESAS.
    """
    if "TRANSFERENCIA" not in descricao_normalizada:
        return None
    partes = re.split(r"\bP/", descricao_normalizada, maxsplit=1)
    if len(partes) < 2:
        return None
    destino = partes[1]
    achadas = {chave for chave in contas_de_transferencia if chave in destino}
    return achadas.pop() if len(achadas) == 1 else None
