"""Gera o arquivo de importacao a partir de um extrato N-800.

    python scripts/processar.py entrada/<arquivo>.xlsx --banco itau

Faz so a parte deterministica. As linhas que dependem de decisao saem no
relatorio de pendencias, com o motivo, e ficam com a conta em branco no .txt —
nunca preenchidas no chute.
"""

from __future__ import annotations

import argparse
import datetime
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bancos  # noqa: E402
import conferencia  # noqa: E402
import config  # noqa: E402
import de_para  # noqa: E402
import decisoes as mod_decisoes  # noqa: E402
import extrato  # noqa: E402
import layout  # noqa: E402
import txt_para_excel  # noqa: E402

PROCESSO = Path(__file__).parent.parent


def _resolver_conta(args, ext) -> str | None:
    """Descobre a conta credito, ou explica por que nao deu."""
    contas = bancos.carregar()
    if args.conta:
        if args.conta not in contas:
            print(f"erro: conta {args.conta!r} nao esta na lista de bancos")
            for conta, descricao in contas.items():
                print(f"       {conta}  {descricao}")
            return None
        return args.conta

    # sem --conta: tenta pelo numero da conta no nome do arquivo e no extrato
    pistas = f"{args.extrato.name} {ext.conta or ''}"
    candidatas = bancos.identificar(pistas, contas)
    if len(candidatas) == 1:
        conta = candidatas[0]
        print(f"conta crédito .. {conta}  {contas[conta]}  (deduzida do nome do arquivo)")
        return conta

    print("erro: nao consegui deduzir a conta credito; passe --conta")
    if candidatas:
        print("       mais de uma conta bate:")
        for conta in candidatas:
            print(f"       {conta}  {contas[conta]}")
    else:
        for conta, descricao in contas.items():
            print(f"       {conta}  {descricao}")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("extrato", type=Path, help="planilha N-800 baixada do sistema")
    ap.add_argument("--conta", help="conta contábil do banco; por padrão deduz")
    ap.add_argument("--competencia", help="AAAA-MM; por padrao deduz do extrato")
    ap.add_argument(
        "--decisoes",
        type=Path,
        help="JSON com as respostas do contador às pendências; ver decisoes.py",
    )
    args = ap.parse_args()

    ext = extrato.ler(str(args.extrato))
    competencia = args.competencia or ext.competencia
    if competencia is None:
        print("erro: nao consegui deduzir a competencia; passe --competencia AAAA-MM")
        return 1

    print(f"extrato ........ {args.extrato.name}")
    print(f"conta .......... {ext.conta}")
    print(f"competência .... {competencia}  (período {ext.periodo_inicio:%d/%m/%Y} a {ext.periodo_fim:%d/%m/%Y})")
    print(f"lançamentos .... {len(ext.lancamentos)}")

    conta_credito = _resolver_conta(args, ext)
    if conta_credito is None:
        return 1

    a_lancar = ext.lancamentos[ext.lancamentos["Débito"] != 0].reset_index(drop=True)
    descartados = len(ext.lancamentos) - len(a_lancar)
    print(f"a lançar ....... {len(a_lancar)}  ({descartados} descartados: débito vazio ou zero)")

    caminho_de_para = PROCESSO / "referencia" / "de-para.xlsx"
    base = de_para.carregar(str(caminho_de_para))
    cruzado = de_para.cruzar(a_lancar, base)
    resolvidas = len(a_lancar) - len(cruzado.pendencias)
    print(f"de-para ........ {resolvidas} resolvidas, {len(cruzado.pendencias)} pendentes")
    for motivo, quantas in Counter(cruzado.pendencias["_motivo"]).most_common():
        print(f"                 {quantas:3}  {motivo}")

    if len(cruzado.a_conferir):
        print(f"a conferir ..... {len(cruzado.a_conferir)} resolvidas, mas a descrição sugere outra conta")
        print("                 (não travam o arquivo — confirme com o contador)")

    if args.decisoes:
        decididas = mod_decisoes.carregar(args.decisoes)
        cruzado, a_gravar = mod_decisoes.aplicar(cruzado, decididas, base)
        print(f"decisões ....... {len(decididas)} aplicadas, {len(cruzado.pendencias)} ainda pendentes")
        gravadas = mod_decisoes.gravar_no_de_para(caminho_de_para, a_gravar)
        if gravadas:
            print(f"de-para ........ {gravadas} identificação(ões) nova(s) gravada(s) em BASE FORN")
        nao_gravadas = len(decididas) - gravadas
        if nao_gravadas:
            print(f"                 {nao_gravadas} valem só para esta execução (não viraram linha)")

    # Uma pasta por execucao do contador — nao por chamada de script. Rodar com
    # --decisoes e a segunda metade da mesma execucao, entao continua na pasta
    # onde o decisoes.json foi gravado, sobrescrevendo a saida provisoria.
    if args.decisoes:
        destino = args.decisoes.resolve().parent
    else:
        agora = datetime.datetime.now()
        destino = PROCESSO / "saida" / agora.strftime("%Y-%m-%d") / agora.strftime("%H-%M-%S")
    destino.mkdir(parents=True, exist_ok=True)

    # Os arquivos herdam o nome do extrato de origem, para dar para saber de
    # onde cada saida veio sem abrir nada.
    base = args.extrato.stem

    campos = layout.montar(cruzado.lancamentos, competencia, conta_credito)
    arquivo = destino / f"{base}.txt"
    layout.gravar(campos, str(arquivo))
    print(f"\ngerado ......... {arquivo.relative_to(PROCESSO)}  ({len(campos)} linhas)")

    excel = txt_para_excel.converter(arquivo, destino / f"{base}.xlsx")
    print(f"               . {excel.name}  (o mesmo, em Excel)")

    tabela = conferencia.montar(cruzado.lancamentos, campos, cruzado.motivos, cruzado.origens)
    planilha = destino / f"{base} - conferencia.xlsx"
    conferencia.gravar(
        tabela,
        str(planilha),
        {
            "empresa": config.NOME_ABREVIADO,
            "banco": bancos.carregar().get(conta_credito, conta_credito),
            "competencia": competencia,
            "origem": args.extrato.name,
            "total_extrato": len(ext.lancamentos),
            "descartados": descartados,
        },
    )
    print(f"conferência .... {planilha.relative_to(PROCESSO)}  (para o cliente revisar)")

    # A segunda passada reaproveita a pasta: apaga as listas da primeira antes de
    # regravar, senao sobra um CSV velho dizendo que ha pendencia quando nao ha.
    for antigo in (f"{base} - conferir.csv", f"{base} - pendencias.csv"):
        (destino / antigo).unlink(missing_ok=True)

    if len(cruzado.a_conferir):
        arquivo_conf = destino / f"{base} - conferir.csv"
        colunas = ["Data", "Documento", "Identificação", "Descrição", "Débito",
                   "Cta Contábil", "_alerta"]
        tabela_conf = cruzado.a_conferir[colunas].copy()
        tabela_conf.insert(0, "Seq", cruzado.a_conferir.index + 1)
        tabela_conf.to_csv(arquivo_conf, index=False)
        print(f"a conferir ..... {arquivo_conf.name}")

    if len(cruzado.pendencias):
        pend = destino / f"{base} - pendencias.csv"
        colunas = ["Data", "Documento", "Identificação", "Descrição", "Débito", "_motivo"]
        tabela_pend = cruzado.pendencias[colunas].copy()
        # Seq = a posicao da linha na saida. E por ele que o contador se refere
        # a cada pendencia no chat.
        tabela_pend.insert(0, "Seq", cruzado.pendencias.index + 1)
        tabela_pend.to_csv(pend, index=False)
        print(f"pendências ..... {pend.relative_to(PROCESSO)}")
        print(f"\nO .txt NÃO está pronto para importar: {len(cruzado.pendencias)} linha(s) com a")
        print("conta em branco. Resolva as pendências e rode de novo com --decisoes.")
    else:
        em_branco = int((campos[3].astype(str).str.strip() == "").sum())
        if em_branco:
            print(f"\nATENÇÃO: {em_branco} linha(s) sem conta débito. NÃO importe assim.")
        else:
            print(f"\nPronto para importar: {len(campos)} linhas, nenhuma conta em branco.")
            print(f"                      {arquivo.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
