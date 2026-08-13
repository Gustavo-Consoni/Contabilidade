"""Constantes da Unar para a integracao bancaria."""

from pathlib import Path

NOME_ABREVIADO = "UNAR"
SISTEMA = "CB"

# Plano de contas dos bancos. A conta credito de cada lancamento sai daqui —
# ver bancos.py.
CAMINHO_BANCOS = Path(__file__).parent.parent / "referencia" / "BANCOS.xlsx"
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
