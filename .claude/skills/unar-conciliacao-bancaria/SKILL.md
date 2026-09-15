---
name: unar-conciliacao-bancaria
description: Concilia o saldo diário do extrato bancário da Unar contra o razão contábil, e aponta os dias que não fecham. Use quando o contador pedir a conciliação bancária, a conferência de saldos ou o fechamento de uma conta bancária da Unar.
---

# Unar — Conciliação bancária

Compara, dia a dia, o saldo do extrato bancário com o saldo do razão contábil, e
aponta os dias que não fecham.

Não confundir com `/unar-integracao-bancaria`, que **gera** os lançamentos. Esta
**confere** se o que está na contabilidade bate com o banco. São redes de
segurança diferentes: a conciliação pega lançamento faltando, duplicado ou com
valor errado — **não** pega conta mal classificada, porque isso não muda o saldo
do banco.

Pasta do processo: `clientes/unar/conciliacao-bancaria/`

## O modelo, e por que ele não é óbvio

O banco aplica o saldo automaticamente (ContaMax) e mostra tudo junto no
extrato. A contabilidade separa a aplicação numa conta própria (`1.1.1.003.*`).
Então **o saldo do razão da conta corrente não é comparável ao do extrato**.

Pior: a conta de aplicação **consolida duas contas correntes**. Não dá para
atribuir a parcela de cada uma.

> Conciliar conta a conta acusaria divergência em quase todo dia. O contador
> previu isso, e o teste confirmou. A conciliação é sempre **do grupo**.

A identidade que fecha:

```
soma dos extratos  ==  soma dos razões CC  +  saldo da aplicação
```

O saldo da aplicação é reconstruído dos movimentos que aparecem como
contrapartida no razão da conta corrente. O saldo **inicial** dela é deduzido:
ele tem de ser o mesmo número todos os dias, então o cálculo o revela. Em
06/2026 deu R$ 136,85 em 20 dos 21 dias — confirmado pelo contador.

## Passos

### 0. Ambiente

```bash
.venv/bin/python -c "import pandas, openpyxl, pdfplumber" 2>/dev/null || ./instalar.sh
```

Verifica as **bibliotecas**, não só a pasta: quando o `requirements.txt` ganha
uma dependência nova, uma `.venv` antiga continua existindo mas fica incompleta.
Foi o que aconteceu com o `pdfplumber`, que entrou junto com a conciliação.

### 1. Conferir o grupo de arquivos

Cada conta corrente precisa de **dois PDFs**: o razão e o extrato do banco. E o
grupo inteiro que compartilha a aplicação precisa estar junto — hoje, as duas
contas Santander.

Liste `entrada/` e confirme com o contador que está completo. Faltando um par, o
resultado fica errado sem parecer errado.

### 2. Rodar

```bash
.venv/bin/python clientes/unar/conciliacao-bancaria/scripts/conciliar.py
```

Sem argumento ele usa tudo que houver em `entrada/`. Os PDFs são reconhecidos
**pelo conteúdo**, não pelo nome — o macOS guarda o acento de "RAZÃO" de um jeito
que quebra comparação por nome.

Gera `saida/<dia>/<hora>/conciliacao-<competência>.xlsx`, com o resumo e a tabela
diária, dias divergentes em vermelho.

### 3. Apresentar as divergências

Liste os dias que não fecharam, com o valor da diferença. Não tente explicar a
causa: os lançamentos de cada lado ainda não são cruzados por este processo.

Se o aviso de **"os dias discordam demais"** aparecer, pare. Significa que falta
um documento do grupo, ou que o modelo não vale para aquelas contas. Nesse caso o
resultado não é confiável, e insistir produz uma lista de divergências falsas.

## O que falta

1. **Cruzar os lançamentos** dos dias divergentes, lado a lado, em vez de só
   apontar o valor. É o próximo salto de utilidade — e o contador ainda não
   disse se quer.
2. **Só o par Santander foi testado**, em 06/2026. Falta saber se as outras
   quatro contas têm aplicação automática e como se agrupam.
3. **O razão da aplicação não é lido.** Ele existe, mas o saldo inicial deduzido
   torna a leitura dispensável. Com ele, os centavos de rendimento entrariam no
   cálculo em vez de virarem resíduo dentro da tolerância.
