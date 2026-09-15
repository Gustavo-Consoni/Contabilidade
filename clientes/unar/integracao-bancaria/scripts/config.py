"""Constantes da Unar para a integracao bancaria."""

from pathlib import Path

NOME_ABREVIADO = "UNAR"
SISTEMA = "CB"

# Acento no .txt de importacao: nao vai.
#
# Historico, em 13/08/2026: gravando em UTF-8, DEVOLUÇÃO chegava ao sistema como
# DEVOLUÃ‡ÃƒO. Regravamos em Windows-1252 (byte unico) e o sistema continuou
# lendo errado — ou seja, ele nao le nem UTF-8 nem cp1252/latin-1, e nao
# sabemos o que ele le.
#
# Em vez de continuar adivinhando, a saida deixou de ter acento. Sem acento o
# arquivo e ASCII puro, e ASCII e identico em toda codificacao de byte unico —
# o problema deixa de existir em vez de ser contornado.
#
# O proprio contador ja escrevia sem acento em varias linhas do gabarito de
# julho ("PERIODO AQUISITIVO"), entao isso nao destoa do que ele fazia.
REMOVER_ACENTOS_DA_SAIDA = True

# Mantido em byte unico por seguranca. Com REMOVER_ACENTOS_DA_SAIDA ligado o
# conteudo e ASCII e a codificacao nem chega a importar.
ENCODING_SAIDA = "cp1252"

# Plano de contas dos bancos. A conta credito de cada lancamento sai daqui —
# ver bancos.py.
CAMINHO_BANCOS = Path(__file__).parent.parent.parent / "referencia" / "BANCOS.xlsx"
ABA_BANCOS = "Planilha1"

# Identificacoes que nao servem de chave: e a propria empresa aparecendo como
# pagadora (folha de pagamento), entao a contraparte real esta no Documento ou
# na Descricao. Precisa de decisao, nunca resolve sozinho.
IDENTIFICACOES_NEUTRAS = {
    "ASSOCIACAO EDUCACIONAL DE ARARAS",
}

# Complemento de historico (campo 34): duas montagens, escolhidas pela conta
# debito. Ver layout.complemento_historico.
PREFIXO_COM_DOCUMENTO = "2.1.1.001"

# Contas "guarda-chuva": nao dizem o que o lancamento e, so onde ele coube.
# Quando o de-para leva a uma delas e a descricao nomeia uma categoria
# especifica, o processo marca a linha para conferencia — sem mudar nada.
# Ver de_para.cruzar e o item do erro silencioso no SKILL.md.
CONTAS_GENERICAS = {
    "5.1.1.002.00038",  # OUTRAS DESPESAS
}
