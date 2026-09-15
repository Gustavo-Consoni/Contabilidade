---
name: unar-integracao-bancaria
description: Processa os extratos bancários da Unar (Itaú, Caixa Econômica, Santander) e gera o arquivo .txt de importação para o sistema contábil. Use quando o contador pedir a integração bancária, a importação de lançamentos ou o arquivo de importação da Unar. Para conferir saldo do banco contra o razão, a skill é unar-conciliacao-bancaria.
---

# Unar — Integração bancária

Transforma os extratos bancários da Unar no `.txt` de importação do sistema
contábil.

Pasta do processo: `clientes/unar/integracao-bancaria/`

- `mapeamento.md` — de onde vem cada um dos 43 campos da saída, e o que ainda
  está em aberto. **Leia antes de mexer nos scripts.**
- `referencia/processo-manual.xlsx` — como o contador fazia na mão, em 4 abas.
  Documentação, não entrada nem saída.
- `referencia/modelo-saida.txt` — a saída real de 07/2026, usada como gabarito.

> **Status.** O ciclo fecha: processar → perguntar → decidir → gravar no de-para
> → saída final. O que falta é o agente **sugerir** a conta lendo a `Descrição`;
> hoje ele mostra o contexto e pergunta. Ver "O que falta" no fim.

## Regras que não se quebram

1. **Nunca preencher um de-para no chute.** Já existe caso comprovado de match
   automático que encontra a conta errada e não reclama: `WAGNER ROGÉRIO DE
   ALMEIDA MARCHI` está no de-para como fornecedor, mas aquele pagamento era
   salário. Linha duvidosa vira pendência, sempre.
2. **Nunca editar planilha célula a célula.** Toda transformação passa por
   script. Se o script não existe para o que foi pedido, escreva o script.
3. **Nunca escreva em `entrada/`.** O extrato é a origem, e tem de continuar
   reproduzindo o resultado.
4. **No `referencia/de-para.xlsx`, só escreva pelos caminhos do passo 2 e do
   passo 3** — nunca reescrevendo a planilha inteira.
5. **Não entregue o `.txt` como pronto se houver pendência.** As linhas
   pendentes saem com a conta em branco e quebram a importação.

## Passos

### 0. Garantir que o ambiente existe

`.venv/` não vem no git. Numa máquina recém-clonada os scripts não rodam.
Antes do primeiro comando, verifique e, se faltar, prepare — sem incomodar o
contador com isso:

```bash
.venv/bin/python -c "import pandas, openpyxl, pdfplumber" 2>/dev/null || ./instalar.sh
```

Verifica as **bibliotecas**, não só a pasta: quando o `requirements.txt` ganha
uma dependência nova, uma `.venv` antiga continua existindo mas fica incompleta.
Foi o que aconteceu com o `pdfplumber`, que entrou junto com a conciliação.

### 1. Rodar o pipeline

Liste o que há em `entrada/`. **Costuma ter mais de um extrato** — a Unar tem
seis contas bancárias, e o contador baixa várias na mesma competência.

- Um só arquivo: siga com ele.
- Vários: **pergunte qual processar**, e trate um por vez do começo ao fim. Cada
  extrato é uma execução separada, com sua pasta e suas pendências.

Rode:

```bash
.venv/bin/python clientes/unar/integracao-bancaria/scripts/processar.py \
    "clientes/unar/integracao-bancaria/entrada/<arquivo>.XLSX"
```

Ele lê o extrato, deduz a competência do período do relatório, descarta as
linhas com débito vazio ou zero, cruza com o de-para e grava em
`saida/<dia>/<hora>/`:

```
saida/2026-08-05/16-52-04/
├── N-800 BCO ITAU CC 08068-4 - 07 2026.txt                 o que sobe no sistema
├── N-800 BCO ITAU CC 08068-4 - 07 2026.xlsx                o mesmo, em Excel
├── N-800 BCO ITAU CC 08068-4 - 07 2026 - conferencia.xlsx  para o cliente revisar
└── N-800 BCO ITAU CC 08068-4 - 07 2026 - pendencias.csv    o que precisa de decisão
```

Os arquivos herdam o nome do extrato de origem, e **cada execução tem sua
pasta** — o contador roda mais de uma vez no mesmo dia (outro banco, ou de novo
depois de resolver pendências) e nada se sobrescreve. A competência que cada
saída atende está no nome do arquivo, não no caminho.

As pastas se acumulam. Quando o contador confirmar que uma competência está
fechada, as execuções daquele período podem ser apagadas — é tudo regenerável a
partir do extrato em `entrada/`.

**A conta crédito** é deduzida do número da conta no nome do arquivo, conferido
contra a lista de `clientes/unar/referencia/BANCOS.xlsx`. Se der ambiguidade ou não achar, ele para e
pede `--conta 1.1.1.002.00004`. A Unar tem duas contas no Itaú, duas no
Santander e duas na Caixa, então o banco sozinho não identifica nada — só o
número da conta identifica.

Confirme a competência com o contador antes de seguir:

> "Identifiquei a competência 07/2026, confere?"

### 2. Perguntar as pendências, uma por uma

Abra o `- pendencias.csv`. Ele traz a coluna `Seq`, que é como você e o contador
se referem a cada linha.

**Pergunte uma de cada vez**, com todo o contexto e uma sugestão fundamentada.
Espere a resposta antes de ir para a próxima:

```
Pendência 1 de 2 — linha 37

  08/07/2026 · R$ 2.216,00
  Documento:  EMPRESTIMO
  Descrição:  EMPRESTIMO PARA PAGAMENTO DE CONTAS
  Identificação: (vazia no extrato)

  Não tenho sugestão segura: o destino de empréstimo varia entre alunos,
  empresa e clínica, e nada na linha diz qual.

  Qual conta?
```

Quando houver base para sugerir, sugira — e diga por quê:

```
  → sugiro CLINICA VETERINARIA UNAR (1.1.2.005.00005), porque foi o que
    você lançou nesta mesma descrição em julho
```

Ao final, grave o `decisoes.json` **dentro da pasta daquela execução** e rode de
novo apontando para ele:

```bash
.venv/bin/python clientes/unar/integracao-bancaria/scripts/processar.py \
    "<mesmo extrato>" \
    --decisoes "clientes/unar/integracao-bancaria/saida/<dia>/<hora>/decisoes.json"
```

A segunda passada **continua na mesma pasta** e sobrescreve a saída provisória —
é a mesma execução, não uma nova. Por isso o `decisoes.json` tem de ficar lá:
é ele que diz qual execução está sendo concluída.

O formato está documentado em `scripts/decisoes.py`. Em resumo:

```json
[
  {"seq": 37, "usar": "CLINICA VETERINARIA UNAR", "gravar": false},
  {"seq": 66, "usar": "BRA SERVICOS DE COMUNICACAO LTDA", "gravar": true},
  {"seq": 90, "conta": "5.1.3.002.00001", "cod_historico": "269",
   "descricao_historico": "VR.DEB.REF.TARIFA BANCARIA", "gravar": true}
]
```

Isso aplica as decisões, grava no de-para o que for gravável e gera a saída
final numa execução nova — tudo de uma vez.

### O `gravar` é a decisão mais delicada

`gravar: true` significa "toda vez que esta identificação aparecer, use esta
conta". Só vale quando a identificação identifica mesmo alguém — um fornecedor
com nome estável.

**Nunca grave** quando o nome é ambíguo por natureza:

- `ASSOCIAÇÃO EDUCACIONAL DE ARARAS` é a própria empresa na folha. Gravar
  apontando para SALARIO faria toda transferência dela virar salário.
- Identificação vazia num empréstimo: o destino varia, e o script recusa gravar
  identificação vazia de qualquer forma.

Omitindo o campo, o padrão vem do motivo: só "não encontrada no de-para" grava.
Na dúvida, pergunte ao contador se aquilo vale para sempre ou só para este mês.

Antes de virar pendência, o pipeline tenta duas regras (`regras.py`):

- **Transferência entre contas** — em `TRANSFERENCIA DA CC <origem> P/ CC
  <destino>`, pega o destino. Só olha o trecho depois do `P/`, e só aceita
  identificações que o de-para marca como transferência entre contas.
- **Folha** — se o `Documento` ou a `Descrição` cita `SALARIO`, `FERIAS`,
  `RESCISAO` ou 13º, usa essa categoria do de-para.

Juntas resolvem 12 das 15 de julho, e batem com o que o contador decidiu em
todas.

> **A ordem é essencial.** As regras só rodam **depois** do cruzamento direto.
> Rodando a de folha antes, ela trocaria a conta de 26 das 104 linhas de julho —
> quando o extrato traz o nome da pessoa e ela está no de-para, vale a entrada
> dela, não a categoria genérica.

> **Não generalize as regras para "procurar qualquer chave do de-para dentro da
> descrição".** Testado: acerta a transferência e erra dois empréstimos, que
> iriam para OUTRAS DESPESAS em vez da conta da clínica. Erro silencioso, e
> troca ativo por despesa. As regras são estreitas de propósito.

### Empréstimo sem identificação: sempre pendência

`EMPRESTIMO PARA PAGAMENTO DE CONTAS` com identificação vazia **não tem regra**.
O destino varia — alunos, empresa, clínica — e nada na linha diz qual. Decisão
do contador, todo mês. São ~2 linhas.

Os quatro motivos possíveis e o que significam:

| Motivo | O que fazer |
|---|---|
| identificação é a própria empresa | a contraparte está no `Documento`/`Descrição` |
| identificação vazia no extrato | deduzir pela `Descrição` |
| não encontrada no de-para | fornecedor novo, ou grafia diferente |
| de-para tem contas divergentes | a mesma identificação aparece com contas diferentes |

### 2b. Confirmar as linhas marcadas `CONFERIR`

Depois das pendências, **pergunte também sobre o `- conferir.csv`**. São linhas
que o de-para resolveu, mas em que a descrição sugere outra conta. Elas não
travam o arquivo — e é justamente por isso que precisam ser perguntadas: sem a
pergunta, o único aviso é uma linha amarela numa planilha que ele pode não abrir.

A pergunta é de confirmação, não de preenchimento:

```
Confirmação 1 de 3 — linha 79

  22/07/2026 · R$ 3.780,00
  WAGNER ROGÉRIO DE ALMEIDA MARCHI · "SALÁRIO DOCENTE REF 06-2026"

  O de-para leva para 5.1.1.002.00038 (OUTRAS DESPESAS), mas a descrição
  fala de salário. Mantenho OUTRAS DESPESAS ou é SALARIO (2.1.2.001.00001)?
```

Se ele trocar, entra no `decisoes.json` como qualquer outra decisão — o
`--decisoes` aceita `seq` de pendência **e** de linha marcada para conferir.

O critério da marcação é estreito: o de-para levou a uma **conta guarda-chuva**
(hoje só `5.1.1.002.00038` OUTRAS DESPESAS, em `config.CONTAS_GENERICAS`) e a
descrição nomeia uma categoria específica. Em 07/2026 foram 3 linhas.

**Não tente transformar isso em regra automática.** Naquelas 3 linhas o contador
manteve duas e trocou uma — o que decide (a pessoa ser funcionária ou
prestadora) não está no extrato nem no de-para. Regra genérica de "descrição
contradiz de-para" foi medida: 25 marcações, 3 certas, 22 perguntas inúteis.

### 3. Corrigir linha existente do de-para

O `--decisoes` só **acrescenta** identificações novas. Para corrigir uma linha
que já existe, edite a célula com `openpyxl` — reescrever a planilha com pandas
perde a formatação que o contador usa para trabalhar nela.

Não guarde cópias datadas do arquivo: o de-para é versionado no git, que já é o
histórico.

### 4. Relatar

Quantas linhas entraram, quantas foram filtradas, quantas o de-para resolveu
sozinho, quantas o contador decidiu, e quantas ficaram pendentes.

## Conferir contra o gabarito

Depois de qualquer mudança nos scripts:

```bash
.venv/bin/python clientes/unar/integracao-bancaria/scripts/conferir.py
```

Roda o pipeline no extrato de 07/2026 e compara campo a campo com
`referencia/modelo-saida.txt`.

> **O campo 34 diverge do gabarito de propósito.** O arquivo de julho foi montado
> à mão, com 7 variantes improvisadas, antes de a regra do complemento existir.
> Divergência ali não é regressão — `conferir.py` marca como "(esperado)".
> Os outros 42 campos continuam valendo como verificação.

## O que falta

1. **O erro silencioso do de-para** — atenuado, não resolvido. As linhas de conta
   guarda-chuva agora saem marcadas `CONFERIR`, o que pega o caso do
   `WAGNER ROGÉRIO DE ALMEIDA MARCHI`. Mas depende do contador olhar, e **não
   pega o caso da `RAQUEL CRISTINA ABDALLA CHIARADIA`** (de-para em CUSTAS
   JUDICIAIS, descrição de acordo judicial — nenhuma das duas é conta genérica).

   O que resolveria de verdade é o de-para saber se a pessoa é **funcionária ou
   prestadora**. Hoje ele não guarda isso, e sem isso nenhuma regra decide.
   **Pergunta para o contador:** o que faz o Wagner ser salário e a Ana Clara
   Zanobio e a Raquel Poiatti continuarem em OUTRAS DESPESAS, se as três linhas
   têm o mesmo formato?
2. **O agente ainda não propõe a conta** nas pendências lendo a `Descrição`.
   Hoje ele mostra o contexto e pergunta.
3. **Duas linhas faltam no de-para para o Santander**: `TARIFA SANTANDER` e o
   Itaú como destino de transferência. Sem elas, 68 das 69 linhas ficam pendentes.
4. **Testado em um mês e duas contas.** Julho/2026, Itaú 08068-4 e Santander
   363-8.
