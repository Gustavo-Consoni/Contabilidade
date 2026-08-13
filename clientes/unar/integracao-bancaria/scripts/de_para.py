"""Cruzamento dos lancamentos com o de-para (aba BASE FORN).

O Excel do contador usa VLOOKUP exato. Aqui o match e o mesmo, com duas
diferencas deliberadas:

1. Tambem tenta sem acento e sem diferenca de maiuscula, porque boa parte das
   correcoes manuais era so isso.
2. Nunca resolve no chute. Se a identificacao e a propria empresa, esta vazia,
   ou o de-para tem entradas conflitantes para ela, vira pendencia — porque foi
   exatamente ai que o match automatico levaria a conta errada.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

import pandas as pd

import config
import regras

CAMPOS = ["Cta Contábil", "Cod Historico", "Descrição Historico"]
CONFLITO = "de-para tem contas divergentes para esta identificação"


def normalizar(valor) -> str:
    if pd.isna(valor):
        return ""
    texto = unicodedata.normalize("NFKD", str(valor))
    sem_acento = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(sem_acento.split()).upper()


MARCA_CONFERIR = "de-para — conferir"


@dataclass
class Resultado:
    lancamentos: pd.DataFrame  # com as colunas do de-para preenchidas
    pendencias: pd.DataFrame  # o que nao resolveu, com o motivo
    motivos: pd.Series  # um por lancamento; vazio onde resolveu
    origens: pd.Series  # como cada linha foi resolvida

    @property
    def a_conferir(self) -> pd.DataFrame:
        """Resolvidas, mas com a descricao sugerindo outra conta.

        Nao travam o arquivo — mas o contador precisa ser perguntado, senao o
        unico aviso e uma linha amarela numa planilha que ele pode nem abrir.
        """
        marcadas = self.origens.fillna("").str.startswith(MARCA_CONFERIR)
        return self.lancamentos[marcadas].assign(_alerta=self.origens[marcadas])


def carregar(caminho: str, aba: str = "BASE FORN") -> pd.DataFrame:
    base = pd.read_excel(caminho, sheet_name=aba)
    faltando = [c for c in ["Identificacao", *CAMPOS] if c not in base.columns]
    if faltando:
        raise ValueError(f"colunas ausentes no de-para: {faltando}")
    base["_chave"] = base["Identificacao"].map(normalizar)
    return base[base["_chave"] != ""]


def _indice(base: pd.DataFrame) -> tuple[dict, set]:
    """Mapa chave -> valores. Chaves com valores conflitantes ficam de fora."""
    mapa, conflitantes = {}, set()
    for chave, grupo in base.groupby("_chave"):
        unicos = grupo[CAMPOS].drop_duplicates()
        if len(unicos) == 1:
            mapa[chave] = unicos.iloc[0].to_dict()
        else:
            conflitantes.add(chave)
    return mapa, conflitantes


def _conferir(lanc: pd.Series, conta: str, mapa: dict) -> str | None:
    """Aponta quando a descricao sugere outra conta que a encontrada pelo nome.

    So dispara quando o de-para leva a uma conta guarda-chuva (OUTRAS DESPESAS),
    porque essas nao dizem o que o lancamento e. Nao muda nada: a linha sai
    resolvida, apenas marcada para o contador olhar.

    Nao da para ir alem disso. Em 07/2026, tres linhas tinham exatamente este
    formato — de-para em OUTRAS DESPESAS, descricao falando de folha. O contador
    manteve duas e trocou uma. O que decide (a pessoa ser funcionaria ou
    prestadora) nao esta no extrato nem no de-para.
    """
    if str(conta).strip() not in config.CONTAS_GENERICAS:
        return None
    texto = normalizar(f"{lanc.get('Documento')} {lanc.get('Descrição')}")
    sugeridas = {
        chave
        for chave, valores in mapa.items()
        if len(chave) >= 6
        and chave in texto
        and str(valores["Cta Contábil"]).strip() != str(conta).strip()
    }
    if not sugeridas:
        return None
    return "conferir: descrição menciona " + ", ".join(sorted(sugeridas))


def cruzar(lancamentos: pd.DataFrame, base: pd.DataFrame) -> Resultado:
    mapa, conflitantes = _indice(base)
    neutras = {normalizar(v) for v in config.IDENTIFICACOES_NEUTRAS}
    # identificacoes que o de-para marca como transferencia entre contas
    ehtransf = base["Descrição Historico"].astype(str).str.upper().str.contains("TRANSF")
    transferencias = set(base.loc[ehtransf, "_chave"])

    linhas, motivos, origens = [], [], []
    for _, lanc in lancamentos.iterrows():
        chave = normalizar(lanc["Identificação"])
        achado, motivo, origem = None, None, None

        if chave == "":
            motivo = "identificação vazia no extrato"
        elif chave in neutras:
            motivo = "identificação é a própria empresa — a contraparte está no documento/descrição"
        elif chave in conflitantes:
            motivo = CONFLITO
        elif chave in mapa:
            achado, origem = mapa[chave], "de-para"
            alerta = _conferir(lanc, achado["Cta Contábil"], mapa)
            if alerta:
                origem = f"{MARCA_CONFERIR}{alerta[len('conferir'):]}"
        else:
            motivo = "não encontrada no de-para"

        # Regras: so entram se o cruzamento direto falhou, e nunca em cima de um
        # conflito do de-para.
        if achado is None and motivo != CONFLITO:
            descricao = normalizar(lanc.get("Descrição"))
            texto = normalizar(f"{lanc.get('Documento')} {lanc.get('Descrição')}")
            for nome, categoria in (
                ("transferência", regras.chave_de_transferencia(descricao, transferencias)),
                ("folha", regras.chave_de_folha(texto)),
            ):
                if categoria and normalizar(categoria) in mapa:
                    achado = mapa[normalizar(categoria)]
                    motivo, origem = None, f"regra de {nome} → {categoria}"
                    break

        linha = lanc.to_dict()
        linha.update(achado or dict.fromkeys(CAMPOS))
        linhas.append(linha)
        motivos.append(motivo)
        origens.append(origem)

    resultado = pd.DataFrame(linhas)
    resultado["_motivo"] = motivos
    pendentes = resultado["_motivo"].notna()
    return Resultado(
        lancamentos=resultado.drop(columns="_motivo"),
        pendencias=resultado[pendentes].copy(),
        motivos=resultado["_motivo"],
        origens=pd.Series(origens, index=resultado.index),
    )
