# Consolidação da sessão 2026-09-27 — tudo o que foi feito e aprendido

> Registo de memória da sessão que construiu o **dsh-work-game** (escritório 2D de agentes),
> o seu plugin para o DeepSeek Harness, a suíte de testes, a sincronização de skills e a
> paridade de configuração com o macmini. Este documento é material do projeto; os registos
> curados vivem na base CoALA desta pasta.

---

## 1. Objetivo e evolução do pedido

O utilizador quis um **jogo 2D de escritório de agentes**: mesas = projetos, pessoas = sessões,
computador = atividade, expressões conforme tool calls, mesas de subagentes coladas às de projeto.
A linguagem visual evoluiu em três decisões: (a) direção aprovada por imagem gerada (cartoon flat),
(b) restrição “sem efeitos — tudo SVG manual, exceto rostos”, (c) rostos **sempre** da biblioteca
Avataaars, nunca redesenhados nem gerados por IA.

O pedido final agregou: sala única em grade 3 colunas × linhas infinitas, balões de output de 1s,
expressões Avataaars, nomes/avatares aleatórios, sem conceito de cargo, crescimento de mesa por
4 cadeiras, sem sidebar nem header de sala, plugin DSH, CLI de terminal, testes no macmini e
fidelidade total às capacidades reais do DSH.

---

## 2. O que foi feito

### Fase 1 — Conceito, prompts e direção visual
- 10 prompts de imagem para o gerador da OpenAI, com variantes de paleta/composição.
- Direção aprovada: **cartoon 2D contemporâneo, flat, geométrico** — cores chapadas, formas
  arredondadas, contornos limpos; proibidos gradientes, sombras, texturas, reflexos, blur, 3D.
- Regra de composição: mesa em “U” raso de 4 lugares voltada à câmera, notebooks voltados para os
  donos, rostos sempre visíveis.

### Fase 2 — Demo estática (front-end puro)
- `index.html` + `styles.css` + `app.js` + `data.js` + `expressions.js`; zero dependências, zero build.
- `assets/furniture.svg` (mesa/cadeira/notebook/conector/ícones) e `assets/desk-module.svg` (módulo
  independente, 900 unidades de pitch, 4 cadeiras).
- 8 identidades Avataaars nomeadas + 12 aleatórias, todas com variantes de expressão locais.

### Fase 3 — Memória CoALA e roadmap
- Memória local do projeto `dsh-work-game` (SQLite, 461 registos) + 7 dossiês em `docs/conhecimento/`.
- Roadmap das 5 features futuras com **sinais DSH verificados**: perguntas do agente, sinalização de
  fim, emojis de estado, modelos/capacidade e custo em tempo real.

### Fase 4 — Testes
- `tests/functional.test.mjs` (CDP + Chrome headless, stdlib puro) + `tests/static-assets.test.mjs` +
  `tests/contracts.test.mjs` + `tests/plugin/*`.
- `tests/helpers/server.mjs` (HTTP estático) e `tests/helpers/cdp.mjs` (driver CDP próprio).
- Evoluiu de 69 → 129 → **130 testes verdes**, cobrindo funcionalidades (não linhas).

### Fase 5 — Plugin DSH e CLI
- `dsh-plugin/`: `state.js` (15 tipos de evento normalizados, pergunta persistente, emojis por
  precedência, CTX, custo com anti-dupla-contagem), `adapter.js` (eventos/projeções reais do DSH),
  `render.js` (SVG 3×N), `client.js` (painel + botão), `src/index.js` (entry host), manifesto +
  `cordis.patch.yml`.
- `dwg-cli/`: `status · doctor · logs · test · demo · plugin build|check · models`, `--json`,
  exit codes 0/1/2/3, JSONL em `logs/dwg.log`.
- `prompts/merge-retirar.md` (rebase com resolução total de conflitos → merge → limpar worktree →
  retirada) e `projects/` com 3 micro-repos + `teste-e2e.sh` (**30/30 PASS**).

### Fase 6 — Integração visual no DSH
- Botão **“Modo jogo”** em `sidebar.footer.action` (order 0), encostado ao settings.
- Reações por eventos reais; auto-associação nome+estilo persistida; painel renderiza a sala.

### Fase 7 — Infraestrutura e sincronização
- Paridade de configuração no **macmini** via SSH: `settings.yaml` byte-idêntico, chaves
  OPENROUTER/DEEPCLAUDE/AZURE_OPENCODE resolvendo, plugin instalado e a ativar limpo.
- Modelo barato registado nas duas máquinas: `openrouter-extra/deepseek/deepseek-v4-flash-0731`.
- Skills espelhadas nos dois sentidos (**56 = 56**, zero diferenças), 6 repos criados no GitHub,
  11 skills commitadas/pushadas, 3 reconciliadas com rebase a partir do macmini.

### Fase 8 — Fidelidade ao DSH (princípio final)
- A UI **só oferece o que o harness suporta**: mesa de equipe e movimento acontecem exclusivamente
  com `subagent/start|end` reais; removidas ações inventadas (“Montar equipe”, “Recolher equipe”,
  “Simular conclusão”); demo ganhou *Simulador de eventos DSH*.

---

## 3. O que foi aprendido

### 3.1 Avataaars
- São três produtos: editor hospedado (getavataaars.com), gerador e biblioteca React. A biblioteca
  entrega **busto SVG** (viewBox `0 0 264 280`, proporção 33:35) — nunca corpo sentado/caminhada.
- `avatarStyle='Transparent'` remove só o círculo/fundo. Para escritório: busto atrás do tampo.
- Identidade fixa por pessoa: só `eyeType`/`eyebrowType`/`mouthType` mudam; cabelo/pele/roupa nunca.
- Armadilhas de enum: `FrownNatural` existe como ficheiro mas **não é registada**; `ShortHairShaggy`
  está comentada no render (topType tem 35 valores válidos); `BeardMagestic` é typo do dist
  (certo: `BeardMajestic`).
- IDs SVG: a v2.0.0 corrigiu ids não únicos, mas copiar o MESMO SVG inline várias vezes colide
  máscaras/defs — usar `<img>` por instância ou prefixar ids.
- Validação mínima: XML bem formado, viewBox, sem script/foreignObject/`on*`/URLs externas,
  rasterizar para confirmar não vazio.

### 3.2 Plugin de cliente do DSH (o mais caro de aprender)
- O bundle do cliente é **lazy-CJS**: `window.__ModuleLoader__.load({ id, factory: (require) => … })`,
  devolvendo `module.exports` com `{ inject, apply }`.
- **O `id` TEM de ser o nome do pacote.** Um id diferente deixa o loader sem factory → “import failed”.
- `exports.inject` lista **nomes de serviço** (`'slots'`, `'layout'`, `'sessions'`, `'locale'`…),
  não pacotes. Serviço não injetado pode **lançar** ao ser acedido — qualquer acesso tem de ser
  tolerante, senão o `apply` morre na primeira linha e o pacote inteiro falha (“1 entry did not
  activate / import failed”). *(Esta foi a causa real do bug mais demorado da sessão.)*
- Nomes de slot são **tipados (SlotMap)**: um nome inválido rebenta o `apply` inteiro → proteger cada
  `slots.inject` com try/catch e ter fallback (ex.: `sidebar.panellist`).
- Descobertas de superfície: o item de **settings vive em `sidebar.settings`** (pé da barra); a ação
  adjacente é **`sidebar.footer.action`** (lista ordenada por `order`). `layout.selectPanel(id)`
  lança se a key `main` não estiver registada.
- O loader rejeita **registro duplicado** (“bundle executed twice without invalidate?”) — acontece
  quando a camada aparece duas vezes (bundle patch do pacote + overlay `--patch`).
- Diagnóstico headless eficaz: escrever estado em `window.__wgDiag` dentro da factory/apply;
  o loader só reporta “import failed (see console)”.

### 3.3 Modelos, rotas e custos
- O bloco `openrouter` (catálogo do pi-ai) **não resolve rotas no override de agentes**;
  `openrouter-extra` (rotas explícitas com `api`/`baseURL`/`thinkingFormat`) resolve.
- `reasoningEfforts` é **obrigatório** no schema pi-ai (ou `false`); uma entrada sem níveis é rejeitada.
- Rota barata validada: `openrouter-extra/deepseek/deepseek-v4-flash-0731` (1.31M contexto,
  $0.021/M entrada, $0.32/M saída). `maxActiveSubagents` é global (8), não por modelo.
- Token semantics do DSH: `tokenUsage` acumulado em 4 buckets (reasoning dentro de output);
  `contextPressure` = `projectedTokens ?? pressureTokens` sobre `contextWindow`; forks herdam
  prefixo — agregar só `seq >= inheritedEventCount`.

### 3.4 Testes
- `node --test 'tests/**/*.test.mjs'` — **`node --test <dir>` não funciona** neste Node 24.
- Chrome é necessário para os testes de browser; no macmini, o cask `chromium` está **desativado por
  Gatekeeper** — usar `google-chrome` e `CHROME_PATH`.
- Harness CDP próprio sem dependências funciona bem; mas `Page.addScriptToEvaluateOnNewDocument`
  via CLI não grudou entre navegações — diagnóstico por marcadores no DOM foi mais confiável.
- Testes que valem: semântica de produto (cada comportamento tem asserção), não linhas de código.
- Lição de regressão: comentários com a palavra `TODO` reprovam o teste estático (intencional).

### 3.5 Git, GitHub e skills
- `git push` para repo **sem remote** falha silenciosamente se só olharmos ao exit do commit —
  verificar `git status -sb`/comparar HEAD com `@{u}` sempre.
- Rebase com conflitos nos LEARNINGS (dois lados acrescentaram): resolução por **união** (manter
  ambos os lados); `settings.local.json` local deve sair do tracking.
- Um `git rebase` pode deixar ficheiros residuais com nomes quebrados — remover via
  `git ls-files -z` + loop, nunca com parsing por espaços.
- Sincronizar skills é tridirecional: repos (git), ficheiros (pasta do repo) e registos globais
  (symlinks em `~/.agents/skills` etc.).

### 3.6 CoALA
- O ingest do motor **exclui `.agents/**`** — material de conhecimento tem de viver fora
  (ex.: `docs/conhecimento/`), senão os ficheiros são ignorados silenciosamente.
- Supersessão por `--key` preserva histórico (bitemporal) — correções de factos usam o mesmo key.
- Políticas: `memory/` fora do git; proveniência `owner > agent > untrusted`; nunca segredos;
  recall orçamentado.

### 3.7 Fidelidade ao DSH (princípio arquitetural)
> **As funcionalidades adaptam-se ao que o DSH oferece — nunca o contrário.**
> Não existe “mover funcionário para outra mesa”; isso acontece apenas quando a sessão chama
> subagentes. Estados e emoções derivam de eventos reais, nunca de simulação inventada.
> O crescimento de mesa é regra de renderização de capacidade (4 lugares), não uma ação.

---

## 4. Estado atual e próximos passos

**Atual:** demo completa e publicada (repo `frederico-kluser/dsh-work-game`, commit `27303ca`);
plugin instalado e a ativar sem avisos nas duas máquinas; botão “Modo jogo” funcional; painel renderiza;
130/130 testes verdes local e no macmini; memórias CoALA em `dsh-work-game` e nesta pasta.

**Pendente natural:** ligar o transporte real de sessões ao painel (o adaptador já consome a
superfície `sessions.list/assinar`; sem canal mostra “telemetria indisponível”, por contrato) e
depois implementar as cinco features do roadmap conforme os sinais DSH já verificados.
