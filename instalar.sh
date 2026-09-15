#!/bin/bash
# Prepara o projeto para rodar: cria o ambiente Python e instala as bibliotecas.
#
# Rode uma vez, depois de baixar o projeto:
#
#     ./instalar.sh
#
# Pode rodar de novo quando quiser — é seguro, só atualiza o que faltar.

set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
    echo "erro: python3 não encontrado."
    echo
    echo "No macOS, instale abrindo o Terminal e rodando:"
    echo "    xcode-select --install"
    exit 1
fi

echo "Python encontrado: $(python3 --version)"

if [ ! -d .venv ]; then
    echo "Criando o ambiente em .venv/ ..."
    python3 -m venv .venv
else
    echo "Ambiente .venv/ já existe."
fi

echo "Instalando as bibliotecas de requirements.txt ..."
.venv/bin/pip install --quiet --upgrade pip
if ! .venv/bin/pip install --quiet -r requirements.txt; then
    echo
    echo "erro: não consegui instalar as bibliotecas."
    echo "A causa mais provável é o Python ser antigo demais — o pandas 3 pede"
    echo "uma versão recente. A sua é $(python3 --version)."
    echo "Atualize o Python e rode ./instalar.sh de novo."
    exit 1
fi

.venv/bin/python - <<'FIM'
import openpyxl
import pandas
import pdfplumber
print(f"  pandas     {pandas.__version__}")
print(f"  openpyxl   {openpyxl.__version__}")
print(f"  pdfplumber {pdfplumber.__version__}")
FIM

echo
echo "Pronto. O projeto está preparado."
echo "No Claude Code:"
echo "    /unar-integracao-bancaria    extrato -> arquivo de importação"
echo "    /unar-conciliacao-bancaria   extrato x razão, saldo de cada dia"
