# Unar

Contexto que vale para **todos** os processos da Unar. O que é específico de um
processo fica no `SKILL.md` dele.

## A empresa

- Razão social: Associação Educacional de Araras — Unar
- CNPJ: _a preencher_
- Regime tributário: _a preencher_
- Sistema contábil de destino (onde os arquivos são importados): _a preencher_
- Contador responsável: _a preencher_

## Bancos

Contas que aparecem nos processos:

Fonte: `referencia/BANCOS.xlsx` (nível da empresa — os dois processos usam),
aba `Planilha1`. A conta contábil de cada uma é a **conta
crédito** dos lançamentos daquele extrato.

| Conta contábil | Banco | Testado |
|---|---|---|
| 1.1.1.002.00004 | ITAU C/C 08068-4 | sim, 07/2026 |
| 1.1.1.002.00001 | SANTANDER C/C 13.000718-2 | não |
| 1.1.1.002.00002 | SANTANDER C/C 13.000363-8 | não |
| 1.1.1.002.00006 | CAIXA ECONOMICA CC 672001-8 | não |
| 1.1.1.002.00015 | CAIXA ECONOMICA C/C 203-2 | não |
| 1.1.1.002.00021 | ITAU CC 99860-4 REFUTURIZA | não |

Bradesco não é mais usado.

## Processos

- `integracao-bancaria` → `/unar-integracao-bancaria`

## Particularidades

_Exceções, apelidos de conta, coisas que o contador sabe de cabeça e que o
agente precisa saber. Preencher conforme forem aparecendo._
