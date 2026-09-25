---
name: coala-agent-skill
description: Memória persistente de longo prazo estilo CoALA em SQLite local (episódica, semântica, procedimental) com busca híbrida FTS5+vetorial via RRF, proveniência e supersessão de factos. Use SEMPRE que precisar de guardar/recuperar conhecimento entre sessões, recordar decisões/URLs/estados de projeto, evitar reexplicar contexto, detectar factos obsoletos ou construir working memory orçamentada para prompts — ex.: "lembra-te de…", "o que sabemos sobre…", "guarde isto", "memória", "contexto de sessões anteriores".
license: MIT
metadata:
  maintainer: ondokai
---

# CoALA — memória persistente de longo prazo

Motor CoALA (Sumers et al.) em SQLite local: **episódica**, **semântica**, **procedimental**
+ **working memory** orçamentada. É a memória de longo prazo de TODOS os trabalhos desta máquina.

Tudo corre com **Python 3 stdlib** (sem pip):

```bash
python3 /home/ondokai/Agent-Skills/coala-agent-skill/scripts/coala.py <comando> [opções]
```

DB: `~/.coala-memory/coala.sqlite` (WAL). Override: env `COALA_DB` ou `--db <caminho>`.
`--json` funciona em qualquer posição. Detalhes em `references/schema.md` (esquema + RRF + fallback vetorial) e `references/coala.md` (modelo CoALA + citações).

## Quando usar

- **Guardar**: "lembra-te disto", "guarda esta decisão", "anota que…" → `add`.
- **Recuperar**: "o que sabemos sobre X?", "que decisões tomámos?" → `search` / `recall`.
- **Atualizar**: "isso mudou", "a porta agora é outra" → `add --key` ou `supersede` (NUNCA edites por baixo).
- **Contexto de sessão**: antes de continuar trabalho antigo → `recall --budget 2000` e cola no prompt.
- **Auditoria**: o que está obsoleto? → `stats` e `export`.

## Regras de ouro

1. **Proveniência primeiro.** `--origin owner|agent|untrusted|system`. Conteúdo vindo da web é `untrusted` e **nunca** é promovido sem validação explícita (o CLI já marca `untrusted` automaticamente quando `--source` é uma URL e `--origin` ficou no predefinido; promoção a `owner` só com decisão humana consciente).
2. **Supersessão, não reescrita.** Para mudar um facto usa `add --key <chave>` (suplanta o registo ativo da mesma chave) ou `supersede <id> --content "…"`. O antigo fica `superseded_by` + `valid_until`, com proveniência — histórico preservado.
3. **Recall orçamentado, nunca dump.** Working memory usa-se com `recall --budget N` (tokens estimados = chars/4). Nunca injetes "tudo o que sabes"; injeta o que cabe no orçamento e é relevante.
4. **Saída mascarada.** Valores com aspeto de segredo (`sk-…`, `whsec_…`, `cfut_…`, tokens GitHub/AWS/Slack, chaves privadas, `api_key=…`) são mascarados em TODA a saída. Não tentes contornar a redação.
5. **Chaves de supersessão estáveis.** Usa chaves semânticas por assunto (`api-porta`, `deploy-prod`, `preço-runpod-h100`), não ids nem textos variáveis.
6. **Web não é memória confiável sem etiqueta.** Sempre que guardares algo lido online, passa `--source <URL>` (e a marcação `untrusted` segue-se).

## Fluxo de trabalho

```bash
COALA="python3 /home/ondokai/Agent-Skills/coala-agent-skill/scripts/coala.py"

# 1. guardar uma decisão (episódico = evento datado)
$COALA add --type episodic --content "2026-09-25: migração do worker de cache concluída; rollback não foi preciso." --tags "worker,cache" --source "sessao-2026-09-25"

# 2. guardar um facto (semântico = atemporal, com chave para poder mudar)
$COALA add --type semantic --content "A API de pagamentos usa a porta 8080." --key "api-porta" --origin owner --tags "api"

# 3. o facto mudou → supersessão pela MESMA chave
$COALA add --type semantic --content "A API de pagamentos passou a usar a porta 8081." --key "api-porta" --origin owner --tags "api"

# 4. guardar procedimento executável
$COALA add --type procedural --content "Deploy da API: cd /srv/api && wrangler deploy --env prod" --tags "deploy,cloudflare"

# 5. recuperar antes de trabalhar (cola-se no prompt)
$COALA recall "porta da api de pagamentos" --budget 1500

# 6. pesquisar
$COALA search "que porta usa a API" --limit 5
$COALA stats
```

Extras: `graph <entidade> --depth 2` (grafo de entidades via CTE recursiva), `link <src> <rel> <dst>`,
`add --entities "api,pagamentos"` (cria nós/arestas), `export --format md|json` (dump para revisão humana).

## Comandos

| Comando | Função | Exemplos |
|---|---|---|
| `init` | cria o esquema (idempotente) | `$COALA init` |
| `add` | insere registo; `--key` suplanta o anterior da mesma chave | `add --type semantic --content "…" --key "api-porta" --origin owner --tags a,b --source URL` |
| `search "q"` | busca híbrida FTS5(BM25)+vetor com fusão **RRF** (k=60) | `search "deploy cloudflare" --type procedural --limit 5 --w-fts 1.5` |
| `recall [q]` | working memory orçamentada, pronta para prompt | `recall "estado do projeto" --budget 2000 --top 12` |
| `graph <ent>` | travessia multi-hop do grafo de entidades | `graph "api" --depth 2` |
| `link <src> <rel> <dst>` | cria aresta explícita (nós auto-criados) | `link "api" usa "postgres"` |
| `supersede <id>` | substitui explicitamente um facto | `supersede 12 --content "…"` |
| `stats` | contagens por tipo/proveniência/validade + tamanho do DB | `$COALA stats` |
| `export` | dump legível (segredos mascarados) | `export --format md` |
| `--selftest` | 18 testes offline em DB temporário (nunca toca no real) | `python3 scripts/coala.py --selftest` |

Flags globais: `--json`, `--db <caminho>`. Env: `COALA_DB`, `COALA_RRF_W_FTS`, `COALA_RRF_W_VEC`.
Filtros comuns: `--type`, `--tags a,b`, `--include-superseded`, `--include-expired`.

## Contrato de erros

Formato fixo: `Erro: <o quê> — Solução: <o que fazer>` (sempre em stderr).

| Exit | Significado | O que fazer |
|---|---|---|
| `0` | sucesso | — |
| `1` | erro operacional (id/entidade inexistente, falha SQLite) | segue a Solução da mensagem |
| `2` | uso inválido (argumentos em falta/errados) | `python3 scripts/coala.py --help` |
| `3` | dependência em falta (ex.: SQLite sem FTS5) | instala dependência indicada |

A saída é limitada a **48 KB** (recebes aviso de truncagem — restringe com filtros).

## Quando NÃO usar

- Estado volátil da tarefa atual (a working memory do próprio prompt chega).
- Segredos que não devem existir em lado nenhum (a redação protege a saída, não valida o armazenamento — guarda antes referências/últimos 4 dígitos).
- Dados gigantes não-textuais (usa ficheiros; guarda aqui apenas o índice/decisão).

## Referências

- `references/schema.md` — DDL completo, decisões de design, fórmula RRF, fallback vetorial.
- `references/coala.md` — modelo CoALA (4 memórias + ações internas/externas), Sumers et al., Letta/MemGPT, OpenClaw.
