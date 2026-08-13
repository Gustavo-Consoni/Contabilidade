"""Aplica ao processamento as decisoes que o contador tomou sobre as pendencias.

O ciclo e este:

    processar.py                    -> gera as pendencias
    o Claude pergunta no chat        -> uma linha por vez
    o contador responde              -> o Claude grava decisoes.json
    processar.py --decisoes ...      -> aplica, grava no de-para e refaz a saida

Formato do decisoes.json — uma lista, um item por pendencia:

    [
      {"seq": 13, "usar": "SALARIO", "gravar": false},
      {"seq": 66, "usar": "BRA SERVICOS DE COMUNICACAO LTDA", "gravar": true},
      {"seq": 90, "conta": "5.1.1.002.00099", "cod_historico": "056",
       "descricao_historico": "N/PAGTO. NF", "gravar": true}
    ]

- `usar`: aponta para uma identificacao que ja existe no de-para. E o caso comum:
  o contador diz "isso e SALARIO", "isso e DAYCOVAL".
- `conta` + `cod_historico` + `descricao_historico`: para quando nada no de-para
  serve e ele dita os valores.
- `gravar`: se a identificacao do extrato deve virar linha nova no de-para.

## Sobre o `gravar`

**Nem toda decisao pode ser gravada.** Gravar significa "toda vez que esta
identificacao aparecer, use esta conta". Isso so vale quando a identificacao
identifica mesmo alguem — um fornecedor.

Nao vale quando o nome e ambiguo por natureza:

- `ASSOCIACAO EDUCACIONAL DE ARARAS` e a propria empresa na folha de pagamento.
  Gravar apontando para SALARIO faria toda transferencia dela virar salario.
- Identificacao vazia num emprestimo: o destino varia entre alunos, empresa e
  clinica, e nada na linha diz qual.

Por isso, quando `gravar` e omitido, o padrao vem do motivo da pendencia:
so "nao encontrada no de-para" grava por padrao. Os outros tres motivos valem
apenas para a execucao do momento.
"""

from __future__ import annotations

import datetime
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

import de_para

# Motivos cuja decisao pode virar linha no de-para sem criar ambiguidade.
MOTIVOS_QUE_GRAVAM = {"não encontrada no de-para"}

COLUNA_DATA = "Data de inclusão"


@dataclass
class Decisao:
    seq: int
    usar: str | None = None
    conta: str | None = None
    cod_historico: str | None = None
    descricao_historico: str | None = None
    gravar: bool | None = None

    def valores(self, mapa: dict) -> dict:
        """Os tres campos do de-para que esta decisao produz."""
        if self.usar:
            chave = de_para.normalizar(self.usar)
            if chave not in mapa:
                raise ValueError(
                    f"seq {self.seq}: {self.usar!r} não existe no de-para"
                )
            return dict(mapa[chave])
        if not self.conta:
            raise ValueError(f"seq {self.seq}: informe 'usar' ou 'conta'")
        return {
            "Cta Contábil": self.conta,
            "Cod Historico": self.cod_historico or "",
            "Descrição Historico": self.descricao_historico or "",
        }


def carregar(caminho: str | Path) -> dict[int, Decisao]:
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    if not isinstance(dados, list):
        raise ValueError("decisoes.json deve ser uma lista")
    decisoes = {}
    for item in dados:
        decisao = Decisao(**item)
        if decisao.seq in decisoes:
            raise ValueError(f"seq {decisao.seq} aparece duas vezes")
        decisoes[decisao.seq] = decisao
    return decisoes


def aplicar(
    cruzado: de_para.Resultado, decisoes: dict[int, Decisao], base: pd.DataFrame
) -> tuple[de_para.Resultado, list[dict]]:
    """Preenche as pendencias decididas. Devolve o resultado e o que gravar."""
    mapa, _ = de_para._indice(base)
    lancamentos = cruzado.lancamentos.copy()
    # O de-para pode trazer Cod Historico como inteiro; a decisao traz texto.
    # Sem isso, a atribuicao quebra por tipo.
    for campo in de_para.CAMPOS:
        lancamentos[campo] = lancamentos[campo].astype(object)
    motivos = cruzado.motivos.copy()
    origens = cruzado.origens.copy()
    a_gravar = []

    # Aceita decisao tanto sobre pendencia quanto sobre linha marcada CONFERIR:
    # a segunda ja tem conta preenchida, mas o contador pode trocar.
    decidiveis = set(cruzado.pendencias.index + 1) | set(cruzado.a_conferir.index + 1)
    desconhecidas = set(decisoes) - decidiveis
    if desconhecidas:
        raise ValueError(
            f"decisões para linhas que não são pendência nem estão marcadas "
            f"para conferir: {sorted(desconhecidas)}"
        )

    for seq, decisao in decisoes.items():
        posicao = seq - 1
        valores = decisao.valores(mapa)
        motivo = motivos.iloc[posicao]

        for campo, valor in valores.items():
            lancamentos.loc[lancamentos.index[posicao], campo] = valor
        motivos.iloc[posicao] = None
        origens.iloc[posicao] = f"decisão do contador → {decisao.usar or decisao.conta}"

        grava = decisao.gravar
        if grava is None:
            grava = motivo in MOTIVOS_QUE_GRAVAM
        if grava:
            identificacao = lancamentos.iloc[posicao]["Identificação"]
            if pd.isna(identificacao) or not str(identificacao).strip():
                raise ValueError(
                    f"seq {seq}: não dá para gravar no de-para uma identificação vazia"
                )
            a_gravar.append({"Identificacao": str(identificacao).strip(), **valores})

    # Chegar aqui significa que a conversa com o contador aconteceu. As linhas
    # que estavam marcadas CONFERIR e ele nao trocou foram confirmadas — nao
    # devem reaparecer na saida final como se ainda estivessem em aberto.
    ainda_marcadas = origens.fillna("").str.startswith(de_para.MARCA_CONFERIR)
    origens[ainda_marcadas] = "de-para, confirmado pelo contador"

    pendentes_agora = motivos.notna()
    resultado = de_para.Resultado(
        lancamentos=lancamentos,
        pendencias=lancamentos[pendentes_agora].assign(_motivo=motivos[pendentes_agora]),
        motivos=motivos,
        origens=origens,
    )
    return resultado, a_gravar


def gravar_no_de_para(caminho: str | Path, linhas: list[dict]) -> int:
    """Acrescenta linhas novas a aba BASE FORN, com a data na 5a coluna.

    Usa openpyxl e nao pandas: reescrever a planilha inteira perderia a
    formatacao que o contador usa para trabalhar nela.
    """
    if not linhas:
        return 0

    import openpyxl

    livro = openpyxl.load_workbook(caminho)
    aba = livro["BASE FORN"]

    titulos = [aba.cell(row=1, column=c).value for c in range(1, aba.max_column + 1)]
    if COLUNA_DATA not in titulos:
        aba.cell(row=1, column=len(titulos) + 1, value=COLUNA_DATA)
        titulos.append(COLUNA_DATA)
    coluna_data = titulos.index(COLUNA_DATA) + 1

    existentes = {
        de_para.normalizar(aba.cell(row=r, column=1).value)
        for r in range(2, aba.max_row + 1)
    }
    hoje = datetime.date.today().strftime("%d/%m/%Y")

    gravadas = 0
    for linha in linhas:
        if de_para.normalizar(linha["Identificacao"]) in existentes:
            continue  # ja existe: nao duplica
        destino = aba.max_row + 1
        aba.cell(row=destino, column=1, value=linha["Identificacao"])
        aba.cell(row=destino, column=2, value=linha["Cta Contábil"])
        aba.cell(row=destino, column=3, value=linha["Cod Historico"])
        aba.cell(row=destino, column=4, value=linha["Descrição Historico"])
        aba.cell(row=destino, column=coluna_data, value=hoje)
        existentes.add(de_para.normalizar(linha["Identificacao"]))
        gravadas += 1

    livro.save(caminho)
    return gravadas
