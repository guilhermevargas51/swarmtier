<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.png">
    <img alt="swarmtier" src="assets/banner-light.png" width="100%">
  </picture>
</p>

**O Opus planeja. O Haiku faz o volume. A sua cota dura a semana inteira.**

Um plugin do Claude Code que manda cada subagente para o modelo mais barato que acerta, e mostra isso com números.

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757.svg)](https://docs.claude.com/en/docs/claude-code/plugins)
[![tests](https://github.com/guilhermevargas51/swarmtier/actions/workflows/ci.yml/badge.svg)](https://github.com/guilhermevargas51/swarmtier/actions/workflows/ci.yml)
[![GitHub stars](https://img.shields.io/github/stars/guilhermevargas51/swarmtier?style=flat)](https://github.com/guilhermevargas51/swarmtier/stargazers)
[![HOL Guard](https://img.shields.io/endpoint?url=https%3A%2F%2Fhol.org%2Fapi%2Fregistry%2Fbadges%2Fplugin%3Fslug%3Dguilhermevargas51%252Fswarmtier%26metric%3Dtrust)](https://hol.org/registry/plugins/guilhermevargas51%2Fswarmtier)

![demo](assets/demo.gif)

## O problema

Nos dados de uso abaixo, quase nada da conta é o modelo pensando. Medido em uma conta de uso pesado ao longo de 30 dias ([método](docs/cost-map.md#4-measured-shares-of-spend)):

- **Resultado de ferramenta é cerca de 69% de todo o gasto** (leitura de arquivo cerca de 27%, saída de shell cerca de 26%). Raciocínio é cerca de 0,1%, respostas cerca de 2,6%.
- **Intervalos ociosos são a maior linha isolada** do painel de uso. Se você volta depois que o cache expirou, a conversa inteira é reescrita.
- **Haiku abaixo de 100k de contexto rende cerca de 27x o trabalho do Opus por unidade de cota** (cerca de 14x o Sonnet). Medido com os modelos 5.5.

São proporções de uma conta só. O seu resultado vai variar; [meça o seu](docs/cost-map.md#5-how-to-measure-your-own).

Na palestra [How We Build Effective Agents](https://ai.engineer/talks/effective-ai-agents), Barry Zhang (Anthropic) deixa a noção de orçamento como questão em aberto: como explicar e impor a um agente um limite de tempo, dinheiro ou tokens? O swarmtier é uma resposta prática para o Claude Code. Todo despacho declara o effort, a leitura da cota traz a idade, e o enxame é dimensionado para ficar abaixo do teto do modelo pequeno.

## Início rápido

```
/plugin marketplace add guilhermevargas51/swarmtier
/plugin install swarmtier@swarmtier
```

Precisa de Python 3.10+ no PATH como `python`. Windows, macOS e Linux.

Segundo passo, opcional: dar as regras ao orquestrador. Copie [`templates/CLAUDE.md`](templates/CLAUDE.md) para o `CLAUDE.md` do seu projeto e [`templates/config.example.toml`](templates/config.example.toml) para `swarmtier.toml` na raiz (todas as chaves são opcionais).

**O que você vai ver.** Despache um subagente sem `effort` e o hook `require-effort` barra a chamada e explica ao modelo como corrigir:

```
DISPATCH WITHOUT EFFORT. Choose model + effort for THIS task and repeat the call:
  extract / count / list / summarize        -> model haiku,  effort low
  classify / check against a ready criterion -> sonnet,      effort low
  code / script / edit / analysis           -> sonnet,       effort medium
  ...
Write the dispatch line first: scenario - quota - agent/model + effort - why - who reviews.
```

Errou uma vez, registrou, e o próximo prompt parecido chega com a lição anexada:

```
LESSONS LEARNED - we already got this wrong before. Read before acting:
  - [inline python in heredoc] heredoc python breaks on Windows quoting; write a temp .py file instead
```

(As mensagens dos hooks ficam em inglês, porque é o que o modelo lê.)

## Painel

Um quadro ao vivo de cada despacho, lido do ledger. Roda só na sua máquina (127.0.0.1) e não altera nada.

```
python -m dashboard                 # porta em swarmtier.toml (dashboard_port), padrão 8790
python -m dashboard --port 9000
python -m dashboard --ledger caminho/para/ledger.jsonl
```

![painel do swarmtier](assets/dashboard.png)

## O que vem dentro

| Componente | O que faz | Custo que evita |
|---|---|---|
| `hooks/require-effort.py` | Barra qualquer chamada `Agent` sem `effort`; recusa `max` no Sonnet (configurável) | Subagente herdando em silêncio o effort da sessão |
| `hooks/delegation-ledger.py` | Registra cada despacho, espera e falha | Delegação que ninguém consegue auditar |
| `dashboard/` | Quadro ao vivo de cada despacho, lido do ledger | Delegação que ninguém consegue ver |
| `hooks/cold-cache.py` | No primeiro prompt depois de uma pausa maior que o TTL do cache, avisa e conta as voltas a frio do dia | Pagar duas vezes a reescrita do contexto inteiro |
| `hooks/cold-cache-watch.py` | No fim de um turno grande, lembra de salvar o estado e rodar `/compact` antes de sair | A reescrita na volta |
| `hooks/lesson-inject.py` | Anexa ao prompt até 3 lições passadas relevantes, antes de o modelo agir | Repetir um erro já pago |
| `hooks/lesson-capture.py` | Junta comandos de shell que falharam como candidatas a lição e lembra de registrar | Falha que não ensina nada |
| `hooks/user-correction.py` | Percebe linguagem de correção ("está errado", "já te disse") e injeta um protocolo de conferir na fonte | Corrigir o sintoma e deixar passar a família do erro |
| `core.quota` | Guarda os percentuais que você copia do `/usage`, com a idade | Despachar com base em leitura velha |
| `core.budget` | Calcula o gasto a partir dos registros locais, a preço de API | Cortar onde o dinheiro não está |
| `core.swarm_split` | Fatia o material em lotes abaixo do teto do Haiku | Lote de Haiku acima de 100k, onde o rendimento por cota cai cerca de 5x |
| `core.learning`, `core.ledger` | Banco de lições e registro de delegações por trás dos hooks | Lição que só existe no chat |
| `agents/triage` (Haiku) | Classifica, extrai e conta contra um critério que você entrega pronto | Usar Sonnet ou Opus para volume |
| `agents/executor` (Sonnet) | Scripts e edições com checagem; para e escala quando a mesma checagem falha duas vezes | Retentativa cara em tarefa difícil |
| `agents/vision-reader` (Sonnet) | Transcreve imagem literalmente e marca o que não conseguiu ler | Interpretação misturada com transcrição |
| `agents/reviewer` (Sonnet) | Confere contra a fonte aberta o trabalho que não escreveu, com `arquivo:linha` | Autor aprovando a própria entrega |
| `skills/dispatch-by-cost` | A linha de despacho, o mapa de custo, os pontos de controle | Escolher modelo por hábito |
| `skills/swarm-split` | Quando e como abrir um enxame de Haiku em paralelo | Enxame que não se divide ou não se confere |
| `skills/improve-skills` | Devolve a lição ao passo da skill que a causou | Lição esquecida no rodapé |

## Como funciona

```mermaid
flowchart LR
    O["Orquestrador<br/>(Opus: planeja, decide, fecha)"] --> D["Linha de despacho<br/>cenário · cota · modelo + effort · porquê · revisor"]
    D -->|volume, conferível| H["Haiku low, enxame<br/>(triage)"]
    D -->|código, scripts| S["Sonnet medium<br/>(executor)"]
    D -->|imagens| V["Vision reader"]
    S -.->|quando o Sonnet trava| P["Opus low<br/>(subagente)"]
    H --> R["Sonnet low<br/>(reviewer)"]
    S --> R
    V --> R
    P --> R
    R -->|achados| O
    R --> L["Ledger"]
    L --> E["Motor de lições"]
    E -->|injetada no próximo prompt| O
```

![Gráfico: índice de inteligência por custo por tarefa em 15 pares de modelo e effort. No mapa: Haiku low (17,2, US$ 0,18), Sonnet low (45,9, US$ 0,55), Sonnet medium (49,1, US$ 0,73), Opus low (58,7, US$ 1,42) e Opus medium (58,9, US$ 1,58).](assets/cost-chart.svg)

Cada ponto é um modelo em um effort, com dados públicos de benchmark (gráfico em inglês). Mais alto é nota melhor, mais à esquerda é mais barato, e o eixo de custo está em escala logarítmica. Os cinco pontos grandes são os que usamos. Os mesmos números estão na tabela do mapa de custo, mais abaixo.

A versão longa, com a parte de governança, está em [docs/architecture.md](docs/architecture.md) (em inglês).

## A linha de despacho

Uma linha que o orquestrador escreve antes de toda delegação. Ela força três decisões que costumam ser puladas: quem faz, em que effort, e quem revisa.

```
Scenario X · 5h N% / week N% (Nx pace) · -> agent/model + effort · why · who reviews
```

```
Scenario A · 5h 32% / week 58% (1.4x pace) · -> executor/Sonnet + medium · code with a test, week is over pace so no Opus subagent · reviewed against the test and one run of the real input
```

Campos e mais exemplos: [docs/dispatch-line.md](docs/dispatch-line.md). O que a ferramenta impõe é o `effort`.

## O mapa de custo

Dados públicos de benchmark (Artificial Analysis, Intelligence Index v5.1, lidos em 2026-12-21). A escala do índice mudou, então estes números não se comparam com a tabela antiga.

- Haiku só em low, para trabalho mecânico em lotes de até cerca de 60k tokens.
- Sonnet low para classificar e conferir. Ele pontua mais que o Haiku high ou xhigh e custa menos.
- Sonnet medium para código e análise.
- Opus low quando o Sonnet trava. Ele pontua mais que o Sonnet high por um custo parecido.
- Opus medium na sessão principal. High ou xhigh só para o que é muito crítico.
- Sonnet high ou mais, e max em qualquer modelo, ficam fora.

| Modelo - effort | Índice | Custo por tarefa | Alucinação | Tokens de saída por tarefa |
|---|---:|---:|---:|---:|
| Haiku 5.5 low | 17,2 | US$ 0,18 | 40% | 40k |
| Haiku 5.5 medium | 22,1 | US$ 0,46 | 40% | 70k |
| Haiku 5.5 high | 26,3 | US$ 0,84 | 39% | 109k |
| Haiku 5.5 xhigh | 31,2 | US$ 1,33 | 39% | 164k |
| Haiku 5.5 max | 34,1 | US$ 2,28 | 34% | 281k |
| Sonnet 5.6 low | 45,9 | US$ 0,55 | 42% | 25k |
| Sonnet 5.6 medium | 49,1 | US$ 0,73 | 43% | 32k |
| Sonnet 5.6 high | 54,2 | US$ 1,40 | 39% | 57k |
| Sonnet 5.6 xhigh | 57,4 | US$ 2,80 | 39% | 100k |
| Sonnet 5.6 max | 59,1 | US$ 7,82 | 35% | 221k |
| Opus 5.6 low | 58,7 | US$ 1,42 | 36% | 31k |
| Opus 5.6 medium | 58,9 | US$ 1,58 | 35% | 34k |
| Opus 5.6 high | 61,2 | US$ 2,12 | 35% | 45k |
| Opus 5.6 xhigh | 62,0 | US$ 3,35 | 36% | 68k |
| Opus 5.6 max | 64,8 | US$ 11,37 | 31% | 199k |

Fontes e detalhes: [docs/cost-map.md](docs/cost-map.md) (em inglês).

## Medidor de gasto

```
python -m core.budget                          # últimos 7 dias
python -m core.budget --since 2026-12-18 --top 10
python -m core.budget --reset-weekday fri --reset-hour 2 --weekly-percent 40
```

Ele lê os registros do Claude Code na sua máquina e calcula o gasto a preço de API: por modelo, conversa contra subagentes, quanto foi contexto relido, contexto escrito e resposta, e os despachos mais caros. Com o dia da renovação semanal e o percentual do `/usage`, estima quanto vale 1% da sua semana. Só leitura, sem rede, sem credencial. A tabela de preços tem data e fica no topo de [`core/budget.py`](core/budget.py).

O que aprendemos com ele (um usuário, 4 dias): a conversa principal foi cerca de 80% do gasto, e 88% dela era contexto relido e escrito. Só cerca de 12% era a resposta. O contexto da conversa principal costuma pesar mais que os subagentes, então `/compact` economiza mais que baixar o effort.

## Cota

O swarmtier não lê a sua cota; você informa. Copie os dois percentuais do `/usage`:

```
python -m core.quota set --5h 42 --week 64
python -m core.quota show
```

```
5h window: 42.0%   weekly: 64.0%   (age 0s)   weekly pace: unknown
```

O swarmtier nunca lê o seu token nem as suas credenciais, e o código não faz nenhuma chamada de rede. A leitura é um número que você digitou, guardado localmente com data e hora, para que uma leitura velha seja reconhecida como velha. Veja [SECURITY.md](SECURITY.md).

## FAQ

<details>
<summary>Isto é oficial da Anthropic?</summary>

Não. O swarmtier é um projeto independente da comunidade que funciona com o Claude Code. Não é feito, endossado nem suportado pela Anthropic.
</details>

<details>
<summary>Funciona sem o Haiku?</summary>

Funciona. O Haiku é onde mais se economiza, mas as peças são independentes: o hook de effort, o aviso de cache frio, o ledger e o motor de lições não dependem dele. Sem Haiku, aponte o `triage` para o Sonnet low e espere que o enxame custe mais.
</details>

<details>
<summary>Onde ficam os meus dados?</summary>

Localmente, em `data_dir` da sua configuração, ou em `~/.swarmtier` (dá para trocar com `SWARMTIER_HOME`). Ali ficam o ledger, as lições e os horários das sessões. O swarmtier não envia nada para lugar nenhum.
</details>

<details>
<summary>Posso confiar nos números de custo?</summary>

A tabela de modelo e effort vem das páginas públicas da Artificial Analysis, com data e fonte. As proporções de gasto foram medidas em uma conta só e aparecem apenas como proporção. As suas serão diferentes; [docs/cost-map.md](docs/cost-map.md) mostra como medir.
</details>

<details>
<summary>Como desligo um hook?</summary>

Remova ou comente a entrada dele em `hooks/hooks.json`, ou desative o plugin. Para dispensar só alguns agentes da checagem de effort, liste-os em `exempt_agents`.
</details>

Mais em [docs/faq.md](docs/faq.md) (inglês). Exemplos passo a passo com comandos: [examples/README.md](examples/README.md).

## Contribuindo

Um pull request, uma mudança. Rode os testes e a varredura de privacidade antes. Detalhes em [CONTRIBUTING.md](CONTRIBUTING.md).


## Licença

[MIT](LICENSE)

[🇺🇸 Read in English](README.md)
