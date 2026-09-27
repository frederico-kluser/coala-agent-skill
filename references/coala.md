# O modelo CoALA — resumo

**Referência primária:** Sumers, T. R.; Yao, S.; Narasimhan, K.; Griffiths, T. L.
*Cognitive Architectures for Language Agents* (CoALA). arXiv:2309.02427 (v3, versão *camera-ready*
da TMLR, 2024). <https://arxiv.org/abs/2309.02427> — repositório associado:
<https://github.com/ysymyth/awesome-language-agents>

Base técnica completa (material do operador, com a origem declarada): `base-tecnica.md` e
`fundamentacao-coala-sqlite.md`.

CoALA propõe uma arquitetura cognitiva para agentes de linguagem com três pilares: **memória
modular**, **espaço de ações estruturado** (interno/externo) e um **ciclo de decisão generalizado**.
É a ponte entre a tradição da ciência cognitiva/arquiteturas simbólicas (Soar, ACT-R) e os agentes
LLM atuais — daí a sua adoção como esqueleto deste motor de memória.

## As quatro memórias

| Memória | Conteúdo | Natureza | Materialização aqui (por projeto) |
|---|---|---|---|
| **Working Memory** | o que o agente está a "pensar" agora | transitória, contexto ativo | `recall` → excertos orçamentados colados no prompt |
| **Memória Episódica** | experiências passadas, eventos, resultados | temporalmente ancorada | `memory_entries` (`episodic`) com `recorded_at`/`source` |
| **Memória Semântica** | factos sobre o mundo, abstraídos das experiências | atemporal | `memory_entries` (`semantic`) + supersessão/bitemporalidade + material ingerido |
| **Memória Procedimental** | *como* fazer coisas: regras, skills, código, contratos | executável | `memory_entries` (`procedural`) + a própria skill local (`SKILL.md`, `scripts/`) |

Duas consequências práticas desta separação:

1. **Nunca se injeta tudo no prompt.** A working memory é *materializada sob demanda*
   (retrieval orçamentado), não um dump do arquivo — é exatamente o mecanismo "paged memory"
   que impede o contexto de rebentar (e mitiga o *context cliff* da compactação).
2. **Contradições resolvem-se por supersessão, não por apagar.** Factos semânticos mudam; o
   CoALA trata conhecimento como versionado (o nosso `supersession_key` + `superseded_by` +
   bitemporalidade `valid_from`/`valid_until` é a materialização disso).

## Espaço de ações: interno e externo

No CoALA, o agente escolhe ações num espaço estruturado:

- **Ações internas** (sobre a própria memória):
  - **Reasoning** — gerar pensamentos/decisões a partir da working memory (o LLM);
  - **Retrieval** — consultar memória de longo prazo e popular a working memory (`recall`, `search`, `graph`);
  - **Learning** — consolidar informação nova na memória de longo prazo (`add`, `supersede`, `ingest`).
- **Ações externas** (grounding): digitais (terminal, APIs, bases de dados), dialógicas (humanos,
  outros agentes) e físicas (robótica).

**Ciclo de decisão generalizado:** planeamento (*proposal* → *evaluation* → *selection*) e
execução, com as observações a voltar à working memory. Na skill local isto vira o ciclo
**orientar → recuperar → agir → aprender** que o agente segue em cada tarefa de desenvolvimento.

## Porque a memória é LOCAL por projeto (e não global)

- **Soberania e perímetro**: cada projeto guarda só o seu conhecimento (decisões, infra, material);
  nada de um projeto contamina a recuperação de outro nem viaja para repositórios alheios.
- **Relevância do recall**: uma base global mistura domínios — ex.: 96% dos registos da antiga base
  global eram PDFs de um único projeto e dominavam qualquer consulta sem `--tags`.
- **Ciclo de vida alinhado**: a memória nasce, é migrada, copiada e arquivada com o projeto; a
  frescura compara o material do próprio repositório (`ingest.json` × `ingest_sources`, sha256 + commit).
- **Segurança**: a base fica em `.agents/<projeto>-coala-memory-agent-skill/memory/` (0700/0600),
  ignorada pelo git por predefinição — detalhes de infraestrutura não vão para remotos.

## Padrões que materializamos (Letta/MemGPT, OpenClaw, LANTERN)

- **Letta (antes MemGPT)** — gestão de contexto que *pagina* memória entre "main context" e
  armazenamento externo, com memória editável pelo próprio agente (core / archival / recall memory)
  e persistência em SQLite/Postgres. Adotamos: persistência local em SQLite, memória que o agente
  edita por comando (`add`/`supersede`) e *recall sob demanda* em vez de contexto infinito.
- **OpenClaw** — memória local transparente (*no hidden state*), índice SQLite com FTS5 + sqlite-vec
  e contingência quando a extensão vetorial falha; proveniência `owner/agent/untrusted/system` com
  **barreira determinística**: `untrusted` nunca é promovido a diretiva sem validação humana.
  Adotamos: o formato **Agent Skill** (`SKILL.md` + `references/` + `scripts/`), a taxonomia de
  proveniência, a supersessão por chave e o fallback vetorial sem falhas.
- **LANTERN** — escrita determinística sem chamadas ao LLM e fusão ordinal RRF em SQLite. Adotamos:
  a ingestão do material do projeto é extrativa e determinística (zero LLM), e a busca funde BM25 +
  vetor por RRF (k = 60).

## Por que SQLite (e por que este esquema)

- **Local, durável, zero-dependências**: um ficheiro WAL, transações ACID, Python stdlib.
- **FTS5 + extensões**: ranking BM25 nativo e (se existir) `sqlite-vec` para kNN — híbrido real
  sem servidor de vetores.
- **SQL é bastante "cognitivo"**: CTEs recursivas fazem travessia de grafo (entidades/relações);
  funções de janela fazem fusão RRF; CHECK constraints guardam a ontologia de tipos de memória.
- Padrão da indústria de agentes persistentes (Letta/MemGPT, OpenClaw) — transferível e auditável.

## Leitura crítica (limites)

- CoALA é um *framework descritivo*, não uma receita de implementação: as escolhas de ranking,
  orçamento, supersessão e expiração são nossas e estão documentadas em `schema.md`.
- O fallback vetorial (hashing de unigramas+bigramas) aproxima semelhança léxico-semântica;
  para semantização real, ligar `sqlite-vec` com embeddings externos mantém o contrato.
- Memória persistente amplifica erros: daí `origin_class` + proveniência + supersessão obrigatória
  para atualizações, e redação de segredos em toda a saída.
