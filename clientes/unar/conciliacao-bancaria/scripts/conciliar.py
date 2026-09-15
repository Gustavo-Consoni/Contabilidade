"""Concilia o saldo diario do extrato bancario contra o razao contabil.

    python scripts/conciliar.py entrada/*.pdf

## O modelo, e por que ele nao e obvio

O banco aplica o saldo automaticamente (ContaMax) e mostra tudo junto no
extrato. A contabilidade separa a aplicacao numa conta propria. Entao o saldo
do razao da conta corrente **nao** e comparavel ao saldo do extrato.

Pior: a conta de aplicacao **consolida duas contas correntes**. Nao da para
atribuir a parcela de cada uma. Conciliar conta a conta acusaria divergencia
em quase todo dia — foi o que o contador previu, e o teste confirmou.

A identidade que fecha e a do grupo inteiro:

    soma dos extratos  ==  soma dos razoes CC  +  saldo da aplicacao

O saldo da aplicacao e reconstruido: os movimentos entre corrente e aplicacao
aparecem no razao da conta corrente, como contrapartida. Falta so o saldo
inicial dela — que o proprio calculo revela, porque tem de ser o mesmo numero
todo dia. Em 06/2026 deu R$ 136,86 em 20 dos 21 dias, confirmado pelo contador.

Por isso o saldo inicial nao e configurado: ele e **deduzido e conferido**. Se
os dias discordarem entre si, o relatorio avisa em vez de fingir que fechou.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import config  # noqa: E402
import extrato_pdf  # noqa: E402
import razao  # noqa: E402

PROCESSO = Path(__file__).parent.parent


def identificar(caminho: Path):
    """Diz se o PDF é razão ou extrato — pelo conteúdo, não pelo nome.

    Depender do nome não funciona: o macOS guarda o acento de "RAZÃO"
    decomposto, e a comparação com o texto do código falha em silêncio.
    O contador também pode renomear o arquivo.
    """
    import pdfplumber

    with pdfplumber.open(caminho) as pdf:
        inicio = (pdf.pages[0].extract_text() or "")[:1200]
    if "Saldo anterior:" in inicio or "azão analítico" in inicio:
        return "razao", razao.ler(caminho)
    if "Agência:" in inicio or "Períodos:" in inicio:
        return "extrato", extrato_pdf.ler(caminho)
    raise ValueError(
        f"{caminho.name}: não reconheci como razão nem como extrato bancário"
    )


@dataclass
class Dia:
    data: datetime.date
    extrato: float
    razao: float
    movimento_aplicacao: float
    aplicacao_acumulada: float
    inicial_implicito: float
    divergencia: float = 0.0

    @property
    def bate(self) -> bool:
        return abs(self.divergencia) < config.TOLERANCIA


def _so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def parear(razoes: list, extratos: list) -> list[tuple]:
    """Casa cada razao com o extrato da mesma conta bancaria.

    O razao traz a conta no texto da descricao ('BANCO SANTANDER C/C
    13.000718-2'); o extrato traz so digitos ('130007182').
    """
    pares, sobrando = [], list(extratos)
    for r in razoes:
        numeros = {_so_digitos(p) for p in re.findall(r"[\d.]+-?\d*", r.descricao)}
        numeros = {n for n in numeros if len(n) >= 6}
        achado = next(
            (e for e in sobrando if _so_digitos(e.conta) in numeros), None
        )
        if achado is None:
            raise ValueError(
                f"não achei o extrato da conta {r.conta} ({r.descricao}).\n"
                f"       Cada razão precisa do extrato correspondente."
            )
        sobrando.remove(achado)
        pares.append((r, achado))
    if sobrando:
        nomes = ", ".join(e.arquivo for e in sobrando)
        raise ValueError(f"extrato sem razão correspondente: {nomes}")
    return pares


def _saldo_em(saldos: dict, data: datetime.date, inicial: float) -> float:
    """Saldo do dia, arrastando o último conhecido nos dias sem movimento."""
    anteriores = [d for d in saldos if d <= data]
    return saldos[max(anteriores)] if anteriores else inicial


def conciliar(pares: list[tuple]) -> tuple[list[Dia], float, int]:
    dias = sorted({d for r, e in pares for d in list(r.saldos) + list(e.saldos)})
    movimentos = collections.defaultdict(float)
    for r, _ in pares:
        for data, valor in r.movimento_contra(config.PREFIXO_APLICACAO).items():
            movimentos[data] += valor

    linhas, acumulado = [], 0.0
    for data in dias:
        soma_extrato = sum(_saldo_em(e.saldos, data, 0.0) for _, e in pares)
        soma_razao = sum(_saldo_em(r.saldos, data, r.saldo_anterior) for r, _ in pares)
        acumulado += movimentos.get(data, 0.0)
        linhas.append(
            Dia(
                data=data,
                extrato=soma_extrato,
                razao=soma_razao,
                movimento_aplicacao=movimentos.get(data, 0.0),
                aplicacao_acumulada=acumulado,
                inicial_implicito=soma_extrato - soma_razao - acumulado,
            )
        )

    # O saldo inicial da aplicacao e o valor em que a maioria dos dias concorda,
    # dentro da tolerancia — nao o valor exato mais repetido. Rendimento de
    # aplicacao faz o implicito variar centavos entre um dia e outro, e comparar
    # por igualdade exata contaria dias iguais como discordantes.
    candidatos = [l.inicial_implicito for l in linhas]
    inicial, concordam = max(
        (
            (c, sum(1 for x in candidatos if abs(x - c) < config.TOLERANCIA))
            for c in candidatos
        ),
        key=lambda par: par[1],
    )
    inicial = round(inicial, 2)
    for linha in linhas:
        linha.divergencia = linha.inicial_implicito - inicial
    return linhas, inicial, concordam


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "pdfs", nargs="*", type=Path,
        help="razões e extratos do grupo; por padrão, tudo que houver em entrada/",
    )
    args = ap.parse_args()

    caminhos = args.pdfs or sorted((PROCESSO / "entrada").glob("*.pdf"))
    if not caminhos:
        print("erro: nenhum PDF em entrada/")
        return 1

    razoes, extratos = [], []
    for caminho in caminhos:
        tipo, objeto = identificar(caminho)
        (razoes if tipo == "razao" else extratos).append(objeto)
        print(f"{tipo:8} {caminho.name}")

    try:
        pares = parear(razoes, extratos)
    except ValueError as erro:
        print(f"\nerro: {erro}")
        return 1

    print()
    for r, e in pares:
        print(f"conta .......... {r.conta}  {r.descricao}")
    competencia = pares[0][0].periodo_inicio.strftime("%Y-%m")
    print(f"competência .... {competencia}")

    linhas, inicial, concordam = conciliar(pares)
    divergentes = [l for l in linhas if not l.bate]
    print(f"dias ........... {len(linhas)} analisados, {len(divergentes)} divergem")
    print(f"aplicação ...... saldo inicial deduzido R$ {inicial:,.2f} "
          f"({concordam} de {len(linhas)} dias concordam)")

    if concordam < len(linhas) * 0.7:
        print("\nATENÇÃO: os dias discordam demais sobre o saldo inicial da")
        print("aplicação. Ou falta um documento do grupo, ou o modelo não se")
        print("aplica a estas contas. Não confie no resultado sem investigar.")

    agora = datetime.datetime.now()
    destino = PROCESSO / "saida" / agora.strftime("%Y-%m-%d") / agora.strftime("%H-%M-%S")
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / f"conciliacao-{competencia}.xlsx"

    import relatorio

    relatorio.gravar(
        str(arquivo),
        relatorio.tabela(linhas),
        {
            "empresa": "UNAR",
            "competencia": competencia,
            "contas": " + ".join(f"{r.conta} ({r.descricao})" for r, _ in pares),
            "inicial": inicial,
            "concordam": concordam,
            "tolerancia": config.TOLERANCIA,
        },
    )
    print(f"\ngerado ......... {arquivo.relative_to(PROCESSO)}")

    if divergentes:
        print(f"\n{len(divergentes)} dia(s) para o contador investigar:")
        for l in divergentes:
            print(f"   {l.data:%d/%m/%Y}   extrato {l.extrato:>12,.2f}   "
                  f"razão+aplicação {l.razao + l.aplicacao_acumulada + inicial:>12,.2f}   "
                  f"diferença {l.divergencia:>10,.2f}")
    else:
        print("\nTodos os dias fecham dentro da tolerância.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
