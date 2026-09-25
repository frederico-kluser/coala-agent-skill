# O modelo CoALA — resumo

**Referência primária:** Sumers, T. R.; Yao, S.; Narasimhan, K.; Griffiths, T. L.
*Cognitive Architectures for Language Agents* (CoALA). arXiv:2309.02427 (v3, versão *camera-ready*
da TMLR, 2024). <https://arxiv.org/abs/2309.02427> — repositório associado:
<https://github.com/ysymyth/awesome-language-agents>

CoALA propõe uma arquitetura cognitiva para agentes de linguagem com três pilares: **memória
modular**, **espaço de ações estruturado** (interno/externo) e um **ciclo de decisão generalizado**.
É a ponte entre a tradição da ciência cognitiva/arquiteturas simbólicas (SOAR, ACT-R) e os agentes
LLM atuais — daí a sua adoção como esqueleto deste motor de memória.

## As quatro memórias

| Memória | Conteúdo | Natureza | Materialização aqui |
|---|---|---|---|
| **Working Memory** | o que o agente está a "pensar" agora | transitória, contexto ativo | `recall` → excertos orçamentados colados no prompt |
| **Memória Episódica** | experiências passadas, eventos, resultados | temporalmente ancorada | `memory_entries` (`episodic`) com `recorded_at`/`source` |
| **Memória Semântica** | factos sobre o mundo, abstraídos das experiências | atemporal | `memory_entries` (`semantic`) + supersessão/bitemporalidade |
| **Memória Procedimental** | *como* fazer coisas: regras, skills, código, contratos | executável | `memory_entries` (`procedural`) + `scripts/`, skills |

Duas consequências práticas desta separação:

1. **Nunca se injecta tudo no prompt.** A working memory é *materializada sob demanda*
   (retrieval orçamentado), não um dump do arquivo — é exatamente o mecanismo "paged memory"
   que impede o contexto de rebentar.
2. **Contradições resolvem-se por supersessão, não por apagar.** Factos semânticos mudam; o
   CoALA trata conhecimento como versionado (o nosso `supersession_key` + `superseded_by` +
   bitemporalidade `valid_from`/`valid_until` é a materialização disso).

## Espaço de ações: interno e externo

No CoALA, o agente escolhe ações num espaço estruturado:

- **Ações internas** (sobre a própria memória):
  - **Reasoning** — gerar pensamentos/decisões a partir da working memory (o LLM);
  - **Retrieval** — consultar memória de longo prazo e popular a working memory (`search`, `recall`);
  - **Learning** — consolidar informação nova na memória de longo prazo (`add`, `supersede`).
- **Ações externas** (sobre o mundo):
  - **Execution** — atuar num ambiente (ferramentas, código, APIs, shell);
  - **Querying** — comunicar com o utilizador ou com outros agentes.

**Ciclo de decisão generalizado:** *orient* (reunir estado) → *decide* (reasoning + retrieval) →
*act* (executar/consultar) → *update memory* (learning). Este motor cobre exatamente os pontos
`Retrieval`, `Learning` e a ponte para `Execution`: o agente decide o que recordar, o que guardar e
o que colocar na janela de contexto.

## Padrões que materializamos (Letta/MemGPT e OpenClaw)

- **Letta (antes MemGPT)** — gestão de contexto *pagina* memória entre "main context" e armazenamento
  externo, com memória editável pelo próprio agente (core memory / archival memory / recall memory)
  e persistência em SQLite/Postgres. Adotamos: persistência local em SQLite, memória que o agente
  edita por comando (`add`/`supersede`) e *recall sob demanda* em vez de contexto infinito.
- **OpenClaw** — assistente pessoal open-source com memória persistente local e skills de agente
  reutilizáveis. Adotamos: o formato **Agent Skill** (`SKILL.md` + `references/` + `scripts/`),
  conteúdo em PT-BR, tudo local e auditável, sem dependências externas.

## Por que SQLite (e por que este esquema)

- **Local, durável, zero-dependências**: um ficheiro WAL, transações ACID, Python stdlib.
- **FTS5 + extensões**: ranking BM25 nativo e (se existir) `sqlite-vec` para kNN — híbrido real
  sem servidor de vetores.
- **SQL é bastante "cognitivo"**: CTEs recursivas fazem travessia de grafo (entidades/relações);
  funções de janela fazem fusão RRF; CHECK constraints guardam a ontologia de tipos de memória.
- Padrão da indústria de agentes persistentes (Letta/MemGPT, OpenClaw) — transferível e auditável.

## Leitura crítica (limites)

- CoALA é um *framework descritivo*, não uma receita de implementação: as escolhas de ranking,
  orçamento e supersessão são nossas e estão documentadas em `schema.md`.
- O fallback vetorial (hashing de unigramas+bigramas) aproxima semelhança léxico-semântica;
  para semantização real, ligar `sqlite-vec` com embeddings externos mantém o contrato.
- Memória persistente amplifica erros: daí `origin_class` + proveniência + supersessão obrigatória
  para atualizações, e redação de segredos em toda a saída.
