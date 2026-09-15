"""Constantes da Unar para a conciliacao bancaria."""

# Conta contabil da aplicacao automatica. O banco aplica o saldo sozinho e
# mostra tudo junto no extrato; a contabilidade separa nesta conta.
PREFIXO_APLICACAO = "1.1.1.003"

# Diferenca abaixo disso nao e divergencia. Rendimento de aplicacao gera
# arredondamento de centavos todo mes; sem tolerancia, viraria ruido.
TOLERANCIA = 0.05
