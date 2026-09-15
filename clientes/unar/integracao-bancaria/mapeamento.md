# Mapeamento do processo — Unar / integração bancária

Levantado a partir do `referencia/processo-manual.xlsx` (as fórmulas do Excel que
o contador usa hoje), conferido contra o extrato de 07/2026 e o
`referencia/modelo-saida.txt`.

Números desta análise: extrato de julho/2026, 194 lançamentos, 104 a lançar.

## O fluxo

```
N-800 (.xlsx)          aba "Page1 (2)", já limpa           194 linhas
   ↓ descarta Débito vazio ou 0
                                                            104 linhas
   ↓ VLOOKUP Identificação → de-para.xlsx / BASE FORN
   ↓ monta as 43 colunas
saida.txt              43 campos por linha, separador |     104 linhas
```

**A aba `Page1` é o relatório paginado cru** (771 × 37, cabeçalho repetido a cada
página, 10 páginas). **A aba `Page1 (2)` é a mesma coisa já limpa**, com as
colunas `seq | Data | Documento | Identificação | Descrição | Crédito | Débito`.

> **Respondido:** a `Page1 (2)` não vem no arquivo exportado — o contador montava
> na mão. A limpeza está implementada em `scripts/extrato.py` e reproduz as 194
> linhas dela exatamente.

## As 43 colunas da saída

`x1` e `X1` na planilha são marcadores de "vazio" — saem como campo em branco.

| # | Col | Campo | De onde vem |
|---|---|---|---|
| 1 | A | Nome Abreviado | constante `UNAR` |
| 2 | B | Código Sequencial | 1, 2, 3… renumerado após o filtro |
| 3 | C | Dt Lançamento contábil | extrato `Data`, formato `dd/mm/aaaa` |
| 4 | D | Conta Debito | de-para `Cta Contábil` |
| 5 | E | Conta Credito | a conta contábil do banco de onde saiu o dinheiro — ver `../referencia/BANCOS.xlsx` |
| 6 | F | Num Lote | vazio |
| 7 | G | Valor | extrato `Débito`, decimal com **vírgula**, 2 casas |
| 8–10 | H–J | Histor1–3 | vazio |
| 11 | K | zera | constante `N` |
| 12–13 | L–M | ccusto débito / crédito | vazio |
| 14 | N | cod hist | de-para `Cod Historico` |
| 15 | O | nr docto | vazio |
| 16 | P | Atualizado | constante `n` (minúsculo) |
| 17 | Q | Sistema | constante `CB` |
| 18–19 | R–S | AbrevEmpOrig / Histor4 | vazio |
| 20 | T | Mês | competência, 2 dígitos (`07`) |
| 21–26 | U–Z | Histor5–10 | vazio |
| 27 | AA | GrupoLanc | igual à coluna B |
| 28 | AB | Concilia | constante `N` |
| 29 | AC | Ajuste | constante `N` |
| 30–31 | AD–AE | TipoAjuste / CodMoedaEst | vazio |
| 32 | AF | ValMoedaEst | constante `0` |
| 33 | AG | campo nulo | vazio |
| 34 | AH | campo novo1 | **complemento de histórico** (ver abaixo) |
| 35–41 | AI–AO | campo novo2–8 | vazio |
| 42 | AP | campo novo9 | constante `N` |
| 43 | AQ | campo novo10 | vazio |

Arquivo: **ASCII puro, sem acento**, quebra de linha CRLF, **sem cabeçalho**.

### Por que sem acento

Em 13/08/2026, testando a importação de verdade:

1. Gravando em **UTF-8**, `DEVOLUÇÃO` chegava ao sistema como `DEVOLUÃ‡ÃƒO` —
   assinatura clássica de UTF-8 lido como codificação de byte único.
2. Regravamos em **Windows-1252**, byte único. O sistema **continuou lendo
   errado**. Ou seja: ele não lê UTF-8 nem cp1252/latin-1, e não sabemos o que lê.
3. Em vez de continuar adivinhando, a saída deixou de ter acento.

Sem acento o arquivo é ASCII puro, e **ASCII é idêntico em toda codificação de
byte único** — o problema deixa de existir em vez de ser contornado.

O próprio contador já escrevia sem acento em várias linhas do gabarito de julho
(`PERIODO AQUISITIVO`), então isso não destoa do que ele fazia à mão.

Controlado por `config.REMOVER_ACENTOS_DA_SAIDA`. A remoção acontece em
`layout._texto`, que é por onde passam todos os campos de texto — nenhum acento
escapa por outro caminho.

> **O `referencia/modelo-saida.txt` está em UTF-8 e com acento.** Ele é gabarito
> do **conteúdo**, não do formato do arquivo. Foi o que me levou ao erro
> original: tratei os dois como a mesma coisa.

### A conta crédito

Sai de `clientes/unar/referencia/BANCOS.xlsx`, aba `Planilha1` — seis contas, e o banco sozinho não
identifica nenhuma:

| Conta contábil | Banco |
|---|---|
| 1.1.1.002.00001 | SANTANDER C/C 13.000718-2 |
| 1.1.1.002.00002 | SANTANDER C/C 13.000363-8 |
| 1.1.1.002.00004 | ITAU C/C 08068-4 |
| 1.1.1.002.00006 | CAIXA ECONOMICA CC 672001-8 |
| 1.1.1.002.00015 | CAIXA ECONOMICA C/C 203-2 |
| 1.1.1.002.00021 | ITAU CC 99860-4 REFUTURIZA |

Duas no Itaú, duas no Santander, duas na Caixa. Bradesco não é mais usado.
`bancos.py` deduz a conta pelo número que aparece no nome do arquivo do extrato.

## O match com o de-para

O Excel usa `VLOOKUP(Identificação, 'BASE FORN'!A:D, n, 0)` — **match exato**,
não parcial. A `BASE FORN` devolve `Cta Contábil`, `Cod Historico` e
`Descrição Historico`.

Das 104 linhas de julho, **18 o contador teve que corrigir na mão**. Elas se
dividem em três casos bem diferentes:

**a) Acento e caixa** — mecânico, o script resolve.
`SUPERMERCADO TRÊS ESTRELAS LTDA` → `SUPERMERCADO TRES ESTRELAS LTDA`

**b) Identificação vazia** — o contador deduziu pela `Descrição`.
`(vazio)` → `DAYCOVAL`, `(vazio)` → `CLINICA VETERINARIA UNAR`

**c) Reclassificação por julgamento** — é aqui que mora o valor.
`ASSOCIAÇÃO EDUCACIONAL DE ARARAS` → `SALARIO` ou `FERIAS`, dependendo da
descrição da linha. Nomes de pessoa física → `SALARIO`.

### O caso (c) é perigoso, e a razão é específica

Normalizar acento resolve 8 das 18 linhas. Mas em **3 delas o match normalizado
encontra uma conta — e é a conta errada**:

| Identificação no extrato | Match automático levaria a | O correto era |
|---|---|---|
| `ASSOCIAÇÃO EDUCACIONAL DE ARARAS` | `2.1.2.001.00001` | `FERIAS` → `2.1.2.001.00002` |
| `WAGNER ROGÉRIO DE ALMEIDA MARCHI` | `5.1.1.002.00038` | `SALARIO` → `2.1.2.001.00001` |

Ou seja: **o script acha, não reclama, e lança errado.** É o erro silencioso.
Por isso a chave do cruzamento não pode ser só a `Identificação` — a `Descrição`
precisa entrar na decisão.

> Em aberto: qual a regra? Parece ser "se a descrição indica folha, a
> identificação vira `SALARIO`/`FERIAS`, ignorando o nome". Precisa vir do
> contador.

### Ainda sobre o de-para

- **23 identificações duplicadas** na `BASE FORN`. O `VLOOKUP` pega a primeira e
  ignora o resto, em silêncio. Vale conferir se são duplicatas de verdade ou
  divergências reais.
- **5 entradas com espaço sobrando** no início ou fim (ex.: `' G C THIM ME'`).
  Como o `VLOOKUP` não ignora espaço, essas provavelmente nunca casam.

## O complemento de histórico (coluna AH)

**Regra definida em 05/08/2026**, e é ela que vale daqui para frente:

| Conta débito | Montagem |
|---|---|
| começa com `2.1.1.001` | `Descrição Historico` + `Documento` + `Identificação` + `Descrição` |
| qualquer outra | `Descrição Historico` + `Identificação` + `Descrição` |

As partes são unidas por um espaço cada, como o `CONCATENATE` do Excel — parte
vazia produz espaço duplo, que é o que o sistema sempre recebeu.

> **O gabarito não serve para conferir este campo.** Julho foi montado à mão,
> antes da regra. Aplicando a regra, 23 das 104 linhas coincidem com julho; as
> outras 81 divergem porque julho estava improvisado, não porque a regra esteja
> errada. `conferir.py` marca o campo 34 como divergência esperada.

### Como julho estava antes da regra

Nas 104 linhas apareciam **7 fórmulas diferentes**, todas montadas à mão:

| Vezes | Fórmula |
|---|---|
| 47 | `DESC.HP + Documento + Identificação + Descrição` |
| 31 | `DESC.HP + Identificação + Descrição` |
| 14 | `DESC.HP + Descrição` |
| 8 | `DESC.HP + "RPA" + Documento + Descrição` |
| 2 | `DESC.HP + "RPA" + Documento + Identificação + Descrição` |
| 1 | `Descrição` (sozinha) |
| 1 | `DESC.HP + "NF" + Documento + Identificação + Descrição` |

Sem regra explícita, não dá para automatizar isso — e é o campo que aparece no
razão, então errar é visível.

> Em aberto: existe regra, ou o contador escolhe caso a caso? Se escolhe, o
> caminho é o agente propor a variante mais provável e ele confirmar.

## Resultado da automação (07/2026, contra o gabarito)

`scripts/conferir.py` roda o pipeline no extrato de julho e compara com
`referencia/modelo-saida.txt`, campo a campo.

- **Leitura da `Page1`**: 194 linhas, idênticas às 194 que o contador montou à
  mão na `Page1 (2)` — nas 6 colunas. A limpeza está automatizada e verificada.
- **Filtro**: 104 linhas a lançar, igual ao gabarito.
- **Saída**: 104 linhas. Data, valor, conta crédito, mês, sequenciais e todas as
  constantes idênticos ao gabarito.

Os campos que divergem, depois da limpeza do de-para em 04-05/08/2026:

| Campo | Iguais | Por quê |
|---|---|---|
| 4 — Conta Debito | 87/104 | 15 viraram pendência (em branco), 1 match errado |
| 14 — cod hist | 0/104 | o Excel converteu `'056'` em `56` ao salvar o de-para |
| 34 — complemento histórico | 23/104 | divergência esperada: julho é anterior à regra |

**O match errado, isolado:** `WAGNER ROGÉRIO DE ALMEIDA MARCHI` está no de-para
como fornecedor (`5.1.1.002.00038`), mas o pagamento era salário
(`2.1.2.001.00001`). O script encontrou, não reclamou, e errou. Nenhuma regra
determinística pega isso — só olhando a `Descrição`.

## Confirmado com o contador (05/08/2026)

- **Os créditos não entram neste processo.** As linhas com débito zero — 94 das
  203 em julho, R$ 535.261,98 — são descartadas de propósito. Não é omissão.
- **A regra do complemento de histórico está correta** como implementada.
- Bradesco saiu de uso.

## O que falta levantar

1. As 3 pendências de identificação vazia — ver abaixo.
2. Testar um extrato de outra conta bancária, e depois de outro mês.
3. Onde `BANCOS.xlsx` deve morar. Hoje está na raiz do projeto, mas é o plano de
   contas da Unar: o lugar natural seria `clientes/unar/`.

## Por que as 3 pendências não viram regra

As três têm a `Identificação` vazia no extrato — e é a única coluna pela qual o
processo cruza. A tentação é procurar chaves do de-para dentro da `Descrição`.
Testado, dá isto:

| Descrição | Chave achada no texto | Conta que daria | Contador usou |
|---|---|---|---|
| `TRANSFERENCIA DA CC ITAU CC P/ CC DAYCOVAL` | `DAYCOVAL` | `1.1.1.002.00022` | `1.1.1.002.00022` ✓ |
| `EMPRESTIMO PARA PAGAMENTO DE CONTAS` | `EMPRESTIMO` | `5.1.1.002.00038` | `1.1.2.005.00005` ✗ |
| `EMPRSTIMO PARA PAGAMENTO DE CONTAS` | `EMPRESTIMO` | `5.1.1.002.00038` | `1.1.2.005.00005` ✗ |

Uma certa, duas erradas — e erradas em silêncio, que é o pior tipo.

As contas envolvidas, do plano de contas:

| Conta | O que é | Natureza |
|---|---|---|
| `1.1.1.002.00022` | BANCO DAYCOVAL CC 611288-0 | ativo |
| `1.1.2.005.00005` | ASSOCIAÇÃO CLINICA VETERINARIA UNAR | ativo — valor a receber |
| `5.1.1.002.00038` | OUTRAS DESPESAS | resultado |

Lançar o empréstimo em OUTRAS DESPESAS não trocaria só a conta: tiraria o valor
do ativo e jogaria no resultado do mês.

**Decisão (05/08/2026):** a busca por substring genérica não entra. Só a versão
estreita, restrita a transferência entre contas, foi implementada. O empréstimo
sem identificação continua pendência todo mês — o destino varia entre alunos,
empresa e clínica, e nada na linha diz qual.
