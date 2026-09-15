# Automação contábil

Agentes que automatizam processos de um escritório de contabilidade.
Quem usa é o contador do escritório, pelo Claude Code.

## Como está organizado

```
.claude/skills/<empresa>-<processo>/SKILL.md   # o comando: /unar-integracao-bancaria
clientes/<empresa>/
├── CLAUDE.md                                  # contexto da empresa
└── <processo>/
    ├── referencia/   # ativos duradouros (de-para, modelos de importação)
    ├── scripts/      # transformação determinística
    ├── entrada/      # o contador larga os arquivos aqui
    └── saida/<dia>/<hora>/   # uma pasta por execução
```

A skill fica na raiz porque skills aninhadas em subpastas **não carregam no
início da sessão** — só depois que o Claude toca em algum arquivo daquela pasta.
O contador precisa do comando disponível assim que abre o Claude Code.

Por isso o `SKILL.md` é fino: só o roteiro do processo, apontando para a pasta
da empresa, onde mora o conteúdo de verdade.

## Princípios

**Duplicar prompt é barato. Duplicar regra é caro.**
Processos entre empresas são parecidos mas nunca idênticos, então cada empresa
tem o seu, e eles divergem à vontade. O que *não* pode divergir — cálculo de
imposto, layout de arquivo do governo, validação de CNPJ/NF-e — vira script
compartilhado em `comum/` (criar só quando entrar a segunda empresa).

**Transformação de planilha é script, não LLM.**
Limpar, filtrar, cruzar e montar arquivo roda igual toda vez. LLM fazendo isso
célula a célula é lento, caro e erra em silêncio — e erro silencioso em
lançamento contábil só aparece no fechamento.

**O LLM entra onde há decisão de verdade.**
No único ponto ambíguo do processo (o que não bateu no de-para), ele propõe,
o contador aprova. Nunca preenche sozinho.

**O que o contador aprova volta pro de-para.**
A experiência dele vira arquivo. Mês 1 são 40 aprovações, mês 6 são 2.
É isso que faz o projeto valer a pena.

**Dado de cliente não é versionado — com uma exceção deliberada.**
`entrada/` e `saida/` estão no `.gitignore`: a estrutura fica, o conteúdo não.
`referencia/` **é** versionado, mesmo contendo dado real, porque o de-para é o
ativo que cresce e o histórico dele vale mais que o risco.

> ## ESTE REPOSITÓRIO PRECISA SER PRIVADO
>
> `clientes/*/*/referencia/` vai versionado e contém dado real de cliente:
>
> - `de-para.xlsx` — 422 nomes de fornecedores e **pessoas físicas**
> - `BANCOS.xlsx` — plano de contas com 1.725 contas e saldos mensais
> - `processo-manual.xlsx` e `modelo-saida.txt` — 104 lançamentos reais com
>   valores, incluindo salários e acordos judiciais nominais
>
> Isso é sigilo profissional contábil e dado pessoal sob a LGPD.
>
> **Apagar depois não resolve:** uma vez commitado, o arquivo continua no
> histórico do git mesmo que seja removido em outro commit. Tornar o repositório
> público expõe todo o histórico.
>
> Se um dia precisar ser público, os arquivos de `referencia/` têm de sair
> **antes do primeiro commit** — ou o histórico precisa ser reescrito.

## Preparar a máquina

`.venv/` não é versionado. Depois de clonar, uma vez:

```bash
./instalar.sh
```

Cria o ambiente Python e instala o `requirements.txt`. É seguro rodar de novo.
A skill checa isso sozinha antes de qualquer comando.

## Estado atual

Dois processos da Unar, ambos em teste com o contador:

- `/unar-integracao-bancaria` — extrato N-800 (Excel) → `.txt` de importação.
  Testado de ponta a ponta no Itaú 08068-4, 07/2026.
- `/unar-conciliacao-bancaria` — extrato do banco × razão contábil (ambos PDF),
  saldo final de cada dia. Validado no par Santander 363-8 + 718-2, 06/2026:
  20 de 21 dias fecham.

Os dois partem sempre dos arquivos que estiverem na `entrada/` de cada processo.
O `BANCOS.xlsx` (contas bancárias) é da empresa e fica em
`clientes/unar/referencia/`, compartilhado pelos dois.
