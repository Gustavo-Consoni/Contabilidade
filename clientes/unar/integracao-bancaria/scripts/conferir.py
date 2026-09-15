"""Roda o pipeline contra o gabarito e diz, campo a campo, o que nao bate.

Gabarito: referencia/modelo-saida.txt, gerado pelo contador a partir do extrato
de 07/2026 que esta em entrada/.

    python scripts/conferir.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

import de_para  # noqa: E402
import extrato  # noqa: E402
import layout  # noqa: E402

PROCESSO = Path(__file__).parent.parent
# O gabarito e de 07/2026 no Itau 08068-4: aponta para o extrato daquele mes,
# qualquer que seja o nome do arquivo em entrada/.
ENTRADA = next(
    (
        arquivo
        for arquivo in sorted((PROCESSO / "entrada").glob("*.XLSX"))
        if "ITAU" in arquivo.name.upper() and "08068" in arquivo.name
    ),
    None,
)
GABARITO = PROCESSO / "referencia" / "modelo-saida.txt"
DEPARA = PROCESSO / "referencia" / "de-para.xlsx"
CONTA_ITAU = "1.1.1.002.00004"  # BANCO ITAU C/C 08068-4, o extrato do gabarito

# O campo 34 diverge do gabarito de proposito, por dois motivos — nao e regressao:
# - o gabarito e de 07/2026, montado a mao antes da regra do complemento existir;
# - o gabarito tem acento (DEVOLUÇÃO) e a saida nao tem mais (DEVOLUCAO), porque
#   o sistema contabil nao le acento de jeito nenhum. Ver config.REMOVER_ACENTOS_DA_SAIDA.
CAMPOS_ESPERADOS_DIVERGENTES = {33}

NOMES = {
    0: "Nome Abreviado", 1: "Código Sequencial", 2: "Dt Lançamento", 3: "Conta Debito",
    4: "Conta Credito", 6: "Valor", 10: "zera", 13: "cod hist", 15: "Atualizado",
    16: "Sistema", 19: "Mês", 26: "GrupoLanc", 27: "Concilia", 28: "Ajuste",
    31: "ValMoedaEst", 33: "complemento histórico", 41: "campo novo9",
}


def main() -> int:
    if ENTRADA is None:
        print("erro: nenhum extrato do Itaú 08068-4 em entrada/ para conferir")
        return 1
    ext = extrato.ler(str(ENTRADA))
    print(f"extrato ........ {len(ext.lancamentos)} lançamentos, competência {ext.competencia}")

    a_lancar = ext.lancamentos[ext.lancamentos["Débito"] != 0].reset_index(drop=True)
    print(f"a lançar ....... {len(a_lancar)} (débito diferente de zero)")

    base = de_para.carregar(str(DEPARA))
    cruzado = de_para.cruzar(a_lancar, base)
    print(f"pendências ..... {len(cruzado.pendencias)}")
    for motivo, quantas in Counter(cruzado.pendencias["_motivo"]).most_common():
        print(f"                 {quantas:3}  {motivo}")

    campos = layout.montar(cruzado.lancamentos, ext.competencia, CONTA_ITAU)

    esperado = GABARITO.read_text(encoding="utf-8").splitlines()
    esperado = pd.DataFrame([linha.split("|") for linha in esperado])

    print(f"\nlinhas: geradas {len(campos)}, gabarito {len(esperado)}")

    # O extrato foi reexportado depois do gabarito e ganhou linhas, entao a
    # comparacao e por lancamento (data + valor), nao por posicao. Chaves
    # repetidas ficam de fora: sem posicao, nao da para saber qual e qual.
    def indexar(tabela):
        chave = tabela[2].astype(str) + "|" + tabela[6].astype(str)
        unicas = chave.value_counts()
        so_unicas = chave.isin(unicas[unicas == 1].index)
        return tabela[so_unicas].set_index(chave[so_unicas])

    meus, seus = indexar(campos), indexar(esperado)
    comuns = meus.index.intersection(seus.index)
    meus, seus = meus.loc[comuns], seus.loc[comuns]
    print(f"comparáveis: {len(comuns)} lançamentos (casados por data e valor)")

    print("\ncampo                     iguais    divergentes")
    total_divergentes = 0
    for coluna in range(layout.TOTAL_CAMPOS):
        meu = meus[coluna].fillna("").astype(str)
        seu = seus[coluna].fillna("").astype(str)
        iguais = int((meu == seu).sum())
        divergentes = len(meu) - iguais
        total_divergentes += divergentes
        if divergentes:
            nome = NOMES.get(coluna, f"campo {coluna + 1}")
            nota = " (esperado)" if coluna in CAMPOS_ESPERADOS_DIVERGENTES else ""
            print(f"  {coluna + 1:2} {nome:22} {iguais:4}      {divergentes:4}{nota}")

    if total_divergentes == 0:
        print("  (nenhum) — saída idêntica ao gabarito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
