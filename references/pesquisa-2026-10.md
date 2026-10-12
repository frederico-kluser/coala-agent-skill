# É este o melhor desenho? Pesquisa e medições que deram origem à v3 (2026-10-12)

Pergunta do dono: *uma skill por projeto, com memória + catálogo que o agente puxa aos poucos, é a melhor
forma de dar a um agente de código acesso ao conhecimento do projeto — em vez de partir esse
conhecimento em muitas Agent Skills? E o que está errado na que temos?*

Este documento junta (1) uma pesquisa em artigos e fontes primárias de 2023–2026, (2) medições feitas
nesta máquina sobre cópias só-leitura de memórias reais, e (3) as decisões da v3, cada uma ligada à
evidência. Diz também o que **não** ficou provado.

## 1. Veredito

- **Como desenho, a direção está certa e é a que a evidência apoia**: uma skill de recuperação + um
  índice por trás (em vez de muitas skills de conhecimento), recuperação léxica, ingestão determinística
  sem LLM, contexto pequeno e puxado por níveis.
- **Como implementação, a v2 tinha dois defeitos sérios e uma lacuna**:
  1. o canal vetorial «hashing-256», fundido por RRF com peso igual ao do BM25, **estragava a busca
     predefinida** (medido: secção 3);
  2. o motor global resolvia uma base dentro do próprio repositório da skill, e o nome
     `<projeto>-agent-skill` da v2.1 colidia com skills globais com o mesmo nome;
  3. como **catálogo de código** estava atrás do estado da arte: código só entrava como ficheiro inteiro,
     sem índice de símbolos — a peça que, nos melhores localizadores, mais pesa.
- **«O melhor do mundo» não é uma afirmação que a evidência permita**: nenhum benchmark avaliou este
  sistema nem um desenho só-stdlib. O que se pode dizer é que, depois da v3, cada peça segue a opção
  mais bem apoiada dentro das restrições (local, sem dependências, determinístico), e que as lacunas
  conhecidas estão escritas na secção 6.

## 2. Como a pesquisa foi feita (e o que vale cada afirmação)

Harness de pesquisa profunda: 5 ângulos de busca, 24 fontes primárias lidas, 120 afirmações extraídas,
25 submetidas a verificação adversarial com 3 votos (21 confirmadas, 4 refutadas). A verificação cobriu
sobretudo **localização de código** e **benchmarks de memória**; nos restantes temas as afirmações foram
extraídas das fontes mas não passaram pela verificação. Por isso cada linha abaixo traz o nível:

- **[V]** verificada (3 votos; 2–1 quando indicado);
- **[E]** extraída da fonte primária, sem verificação adversarial — título, autores e números de cabeçalho
  conferidos no resumo da fonte; números do corpo do artigo ficam por conta da fonte;
- **[M]** medição local (secção 3).

## 3. Medições locais [M]

Cópias só-leitura (API de backup do SQLite) de três memórias reais; a maior tem 8 345 registos ativos e
14 816 chunks. Scripts: `scripts/dev/retrieval-bench.py` (consultas de item conhecido, semente fixa).

**Item conhecido, base maior** (alvo = o registo de onde saíram os termos):

| Consulta | v2.1 predefinido (BM25 + hashing, RRF) | v2.1 só BM25 | só hashing | **v3** |
|---|---|---|---|---|
| 4 termos raros (n=105) — hit@1 / hit@5 | 0,23 / 0,83 | 0,79 / 0,95 | 0,02 / 0,05 | **0,77 / 0,94** |
| pergunta em PT com stopwords + 3 termos (n=105) | **0,02 / 0,12** | 0,67 / 0,92 | 0,00 / 0,01 | **0,72 / 0,95** |
| pedaços de um identificador camelCase (n=9) — hit@5 | 0,00 | 0,22 | 0,00 | **0,78** |
| latência por consulta (p50) | 283–299 ms | 1–14 ms | 282 ms | **1–2 ms** |

**22 perguntas parafraseadas à mão** (como um agente perguntaria no início de uma tarefa) sobre notas
reais de três projetos; alvo = uma nota específica:

| Motor / modo | hit@1 | hit@5 | MRR |
|---|---|---|---|
| v2.1 predefinido | 0,05 | 0,18 | 0,11 |
| v2.1 só BM25 | 0,36 | 0,68 | 0,51 |
| v3, todas as espécies juntas | 0,50 | 0,77 | 0,62 |
| **v3, só notas (é assim que o `recall` procura)** | **0,64** | **0,91** | **0,78** |

Com o limiar de relevância 0,5 do `recall`, o alvo sobrevive nas 22 e as notas candidatas caem de
~20–30 para 1–10 por pergunta.

**Custos:** migração v3→v4 de 10,5 mil registos: 1,7 s · primeiro `sync` (140 ficheiros de código, 3 158
símbolos): 5,5 s · `sync` seguinte sem mudanças (é o custo da sincronização automática): 0,14 s · base
de 55 MB → 38 MB depois de `reindex --vacuum` · `upgrade` completo num clone de um projeto real (6 912
registos, 260 ficheiros de código, 9 192 símbolos): 6,7 s, 22 de 23 testes do projeto a passar (o que
falha exigia `vectors >= 1` no `forget`).

**Limites destas medições:** amostras pequenas; as consultas de item conhecido são léxicas por
construção (favorecem o BM25); as 22 paráfrases foram escritas por quem desenhou as mudanças, depois de
ler as notas. O efeito do canal hashing é grande demais para ser ruído (0,92 → 0,12); as diferenças
finas entre variantes da v3 (com/sem radical: ±1 pergunta em 22) não são conclusivas.

**Porque o hashing estragava:** 256 dimensões para ~15 mil chunks dá colisões em massa e não há IDF —
as stopwords dominam o cosseno. Sozinho, o canal acerta 1–5 %. O RRF dava-lhe o mesmo voto do BM25.
(A tabela `chunks_vec` do sqlite-vec guardava os mesmos vetores hashing e nunca era consultada.)

## 4. O que a evidência diz, por pergunta

### 4.1 Uma skill de recuperação + índice, ou muitas skills?

- [E] Agent Skills usam divulgação progressiva em 3 níveis (metadados sempre no contexto → `SKILL.md`
  quando relevante → ficheiros ligados a pedido); como o agente não precisa de ler a skill inteira, o
  conhecimento atrás de UMA skill é, na prática, ilimitado, e a forma recomendada de crescer é partir em
  ficheiros referenciados dentro da skill, com scripts que correm sem entrar no contexto — afirmação de
  desenho, não experiência (Anthropic, *Equipping agents for the real world with Agent Skills*).
- [E] A escolha de skills por um LLM mantém-se estável até um tamanho crítico da biblioteca e depois cai
  a pique; a causa principal é a **confundibilidade semântica** entre skills parecidas; roteamento
  hierárquico recupera parte (Li, arXiv:2601.04748 — bibliotecas sintéticas, 2 modelos). Partir um domínio
  de conhecimento em muitas skills quase iguais é o pior caso.
- [E] SkillsBench (arXiv:2602.12670; 87 tarefas, 18 configurações): skills curadas sobem a taxa de
  sucesso de 33,9 % para 50,5 %; skills focadas (≤ 3 módulos) batem pacotes maiores ou exaustivos.
- [E] Ficheiros de contexto do repositório (AGENTS.md/CLAUDE.md) não melhoram em geral a taxa de sucesso
  e sobem o custo de inferência em mais de 20 %; as visões gerais do repositório, embora populares, não
  ajudam (Gloaguen et al., arXiv:2602.11988).

**Leitura:** nenhuma fonte comparou diretamente «uma skill de recuperação» com «N skills de
conhecimento» para o conhecimento de um projeto — é inferência. Mas todas apontam para o mesmo lado:
poucas skills, compactas, com o volume atrás de uma ferramenta; e nada de despejar o mapa do repositório
num ficheiro sempre carregado.

### 4.2 Localizar código

- [V] Recuperação léxica de um só disparo fica muito atrás da busca agêntica iterativa: no
  SWE-Bench-Lite, BM25 61,7 % (ficheiro, Acc@5) contra 86–94 % dos agentes (LocAgent, ACL 2025,
  arXiv:2503.09089); a mesma direção em SWE-Explore (arXiv:2606.07297) e LARGER (arXiv:2605.16352).
- [V] No melhor localizador com grafo, o que mais pesa é o **índice de palavras-chave sobre entidades ao
  nível do símbolo**: tirar o índice BM25 custa 13,1 pontos (ficheiro) e 11,3 (função); tirar a travessia
  do grafo, 2,2 e 5,5 (LocAgent, ablação).
- [V] Extrair símbolos e arestas conter/importar/invocar/herdar sem LLM é viável localmente; em Python a
  `ast` da biblioteca-padrão chega (LocAgent usa-a). Para outras linguagens a biblioteca-padrão não tem
  parser: regex ao estilo ctags é uma aproximação por provar.
- [V] Estrutura por cima de um ciclo de busca dá ganho positivo mas modesto (RepoGraph, ICLR 2025: +2,0
  a +2,7 pontos de resolução); o maior ganho relatado vem de **anexar os vizinhos do grafo aos resultados
  da busca léxica** (LARGER: +11,8 Acc@5; pré-publicação sem revisão).
- [V] Contexto de grafo a 2 saltos, despejado no prompt, pode ficar abaixo de não ter grafo (RepoGraph:
  26,0 % contra 27,3 %); 1 salto com teto é o suportado.
- [V] Um índice estrutural não é um upgrade garantido sobre um bom agente com grep; quando o grafo
  **substitui** a leitura dos ficheiros, a qualidade cai (0,83 contra 0,92). O desenho suportado é híbrido,
  com leitura de ficheiros como recurso.
- [E] Para consultas em linguagem natural → código, um recuperador denso treinado ganha a um BM25 de um só
  disparo (CodeRAG-Bench, arXiv:2406.14497). Noutros estudos de 2025–2026 sobre chunking e recuperação para
  código (ver fontes): em código → código, BM25 com tokenização por palavras é a melhor escolha; caminhos e
  imports ajudam; chunking por AST não bate janelas de linhas em completar código, e «um chunk por função»
  é a pior estratégia.
- [E] Sourcegraph: BM25F com reforço para nomes de ficheiro e definições de símbolos, dentro de UM
  cálculo BM25, melhorou a busca por palavras-chave em ~20 % nas avaliações internas (números do fornecedor).

### 4.3 Memória de longo prazo

- [V] No MemoryAgentBench (ICLR 2026) o BM25 simples (41,5) fica à frente de todos os RAG com embeddings
  neuronais (29,8–38,2) e de todos os sistemas de memória construídos por LLM (Mem0 21,1; Zep 24,0;
  MemGPT 28,3; GraphRAG 23,4; RAPTOR 27,0), só atrás do HippoRAG-v2 (41,6) — com construção do índice
  3 a 5 ordens de grandeza mais barata (0,12 s contra até 11 890 s) [2–1].
- [V] O resultado «filesystem is all you need» da Letta apoia ferramentas simples + iteração agêntica, não
  busca léxica sozinha (o agente tinha busca semântica obrigatória). Peso baixo (blog de fornecedor).
- [E] LongMemEval (arXiv:2410.10813): expandir a **chave de indexação** com factos extraídos melhora o
  recall (+9,4 %); substituir o conteúdo por resumos **perde** informação; despejar a história inteira é
  muito pior do que recuperar. No mesmo artigo, o BM25 fica abaixo de recuperadores densos — a evidência
  sobre léxico contra denso em memória conversacional não é unânime.

### 4.4 Frescura das memórias de código

- [E] GitHub Copilot guarda cada memória com **citações** para o código que a sustenta e verifica-as **na
  hora de ler**, em vez de manter um serviço de curadoria; trata a caducidade — não a recuperação — como o
  problema central; testes A/B: taxa de merge de PR 83 % → 90 %. A verificação serviu também de defesa
  contra memórias adversariais (GitHub Blog, 2026-01-15).

### 4.5 Envenenamento da memória

- [E] MINJA (arXiv:2503.03704): injeção só por consultas atinge >95 % de sucesso de injeção; exige memória
  partilhada entre utilizadores — uma memória local por projeto fica fora desse modelo de ameaça, salvo
  quando conteúdo não confiável dirige o que o agente grava. Filtros por conteúdo falham; a recência não
  defende.
- [E] *Bad Memory* (arXiv:2607.14611): em Claude Code e Codex é difícil fazer o agente reescrever a
  própria memória com conteúdo externo, mas o que **já lá está** ataca sessões futuras; recusar não remove.
- [E] Confiança limitada pela proveniência — o conteúdo só pode baixar a confiança, nunca subi-la acima
  do teto do canal — segurou o envenenamento volumétrico, com custo de utilidade; o «branqueamento» por
  um intermediário confiável exige rastreio de contaminação (Singh, arXiv:2606.22030).
- [E] Mais memórias recuperadas por consulta = mais exposição (arXiv:2601.05504).

## 5. O que mudou na v3, e porquê

| Mudança | Evidência |
|---|---|
| Canal hashing-256 e fusão RRF **retirados**; um só canal BM25 | §3 [M]; §4.3 [V] |
| **BM25F**: título / texto / identificadores / metadados (tags, chave, fonte) com pesos | §4.2 [E] Sourcegraph; §3 [M] |
| Identificadores partidos (camelCase, letra↔dígito), stopwords PT/EN fora da consulta, radical por prefixo | §3 [M] |
| **Catálogo de código**: símbolos por ficheiro (`ast` em Python, regex no resto), `symbols`, cartões com caminho + imports | §4.2 [V] LocAgent; [E] caminhos/imports |
| Grafo de referências **extraído** (não curado à mão), PageRank para ordenar o `map` | §4.2 [V] |
| Resultados de código trazem os **vizinhos a 1 salto**, com teto 5; nunca 2 saltos | §4.2 [V] LARGER, RepoGraph |
| O cartão guarda símbolos e linhas, **não o código**; o contrato da skill manda confirmar com grep/leitura | §4.2 [V] |
| **Divulgação progressiva**: `map` → `recall` (notas + ponteiros) → `search`/`symbols` → `get` → ficheiro | §4.1 [E]; §4.3 [E] |
| `recall` procura **por espécie** (as notas não competem com milhares de segmentos) | §3 [M] |
| Orçamento é **teto**: limiar de relevância 0,5, no máx. 8 notas, 8 documentos, 5 ficheiros | §4.2 [E] «~5 documentos»; §4.5 [E] |
| Caminho de cabeçalhos do documento no **índice** de cada segmento (o texto guardado não muda) | §4.3 [E] expansão da chave |
| **Âncoras**: a nota fica ligada aos ficheiros que cita e avisa ao ser lida se mudaram | §4.4 [E] |
| `sync` automático e barato (só relê o que mudou) antes do `recall`/`map` | §4.4 [E]: a caducidade é o problema |
| Registo `untrusted` não define a escala do ranking, tem teto, nunca entra por extenso no `recall`, sai delimitado | §4.5 [E] |
| Recência desce de 0,30 para 0,15 e só nas notas | §4.5 [E]: a recência não defende |
| `add` não duplica; avisa «parecida com #N»; `review` lista o que consolidar — sem resumir nem apagar | §4.3 [E]: resumir perde |
| Bloco do AGENTS.md **curto**, sem visão geral do repositório; `SKILL.md` local compacto | §4.1 [E] |
| Skill local só regista o que é durável, verificado e **não está já no código/docs** | §4.1 [E]: redundância não ajuda |
| Nome `<projeto>-coala-agent-skill` (a técnica no nome); o motor global deixa de se tomar por vendorizado | defeitos da v2.1 (§1) |

## 6. O que NÃO foi feito, e o que continua por provar

**Não adotado, por falta de apoio na evidência:**
- embeddings neuronais obrigatórios (§4.3 [V]: não são precisos para notas; custariam a regra «sem dependências»);
- memória construída por LLM, árvores de resumos (RAPTOR), GraphRAG (§4.3 [V]: pior e milhares de vezes mais caro);
- reranker neuronal (§4.2 [E]: não ajudou de forma fiável no CodeRAG-Bench);
- contexto de grafo a vários saltos (§4.2 [V]);
- consolidação que substitui notas por resumos (§4.3 [E]);
- visão geral do repositório sempre carregada no AGENTS.md (§4.1 [E]).

**Afirmações que soam bem e foram refutadas na verificação (0–3):** que um índice pré-construído localiza
código mais barato por token do que o grep iterativo; que a busca em grafo tem recall superior ao nível da
linha; que o FactConsolidation do MemoryAgentBench prova que os factos caducos têm de ser suplantados no
armazenamento. A supersessão fica, por isso, **nem apoiada nem contrariada** por esta pesquisa.

**Lacunas conhecidas:**
1. Não há avaliação de ponta a ponta: um agente com a skill resolve mais tarefas, ou gasta menos, do que
   sem ela? Nenhuma medição aqui o mostra.
2. Pergunta em linguagem natural → ficheiro de código, num só disparo, é onde um recuperador denso
   treinado ganha (§4.2 [E]). A resposta daqui é iteração (reformular, `symbols`, grep), não embeddings.
3. A extração por regex fora de Python é aproximada e não foi medida; as arestas de referência são por
   nome (ligam a mais e confundem homónimos).
4. O radical por prefixo é uma heurística PT/EN (não cobre, p. ex., «arranca»/«arranque»).
5. Os pesos do BM25F, o limiar 0,5 e a fórmula do `recall` foram escolhidos com 22 perguntas: são pontos
   de partida, não ótimos.
6. Rastreio de contaminação é por regra escrita (o que se deduz de `untrusted` fica `untrusted`), não
   imposto pelo motor.

## 7. Fontes

Verificadas [V]: LocAgent — arXiv:2503.09089 (ACL 2025) · RepoGraph — arXiv:2410.14684 (ICLR 2025) ·
MemoryAgentBench — arXiv:2507.05257 (ICLR 2026) · SWE-Explore — arXiv:2606.07297 · LARGER —
arXiv:2605.16352 · ablação de índice SuperAGI — arXiv:2606.22417 · Codebase-Memory — arXiv:2603.27277 ·
Letta, *Benchmarking AI agent memory* — letta.com/blog/benchmarking-ai-agent-memory. As quatro últimas
pré-publicações não têm revisão por pares; duas são de fornecedores.

Extraídas [E]: Anthropic, *Equipping agents for the real world with Agent Skills* —
anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills · Li, *When Single-Agent
with Skills Replace Multi-Agent Systems and When They Fail* — arXiv:2601.04748 · SkillsBench —
arXiv:2602.12670 · Gloaguen et al., *Evaluating AGENTS.md* — arXiv:2602.11988 · CodeRAG-Bench —
arXiv:2406.14497 · arXiv:2605.18561, arXiv:2605.04763, arXiv:2510.20609 (chunking e recuperação para
código) · Sourcegraph, *Keeping it boring (and relevant) with BM25F* —
sourcegraph.com/blog/keeping-it-boring-and-relevant-with-bm25f · LongMemEval — arXiv:2410.10813 · GitHub,
*Building an agentic memory system for GitHub Copilot* —
github.blog/ai-and-ml/github-copilot/building-an-agentic-memory-system-for-github-copilot · MINJA —
arXiv:2503.03704 · AgentPoison — arXiv:2407.12784 · *Bad Memory* — arXiv:2607.14611 · Singh —
arXiv:2606.22030 · arXiv:2601.05504.

Base original do desenho: Sumers et al., *Cognitive Architectures for Language Agents* (CoALA) —
arXiv:2309.02427; ver `coala.md` e `base-tecnica.md`.
