# CoALA 4 · Validade e aprendizagem por projeto

A decisão central é separar o que se pode reconstruir do que precisa de julgamento. O catálogo
acompanha o código e os documentos. Uma interpretação proposta pelo agente só deve orientar tarefas
futuras depois de verificada. A memória de trabalho tem de poder ficar vazia.

O desenho mantém uma skill por projeto, SQLite, FTS5 ponderado por campo e consulta por níveis.
O [esquema 5](schema.md) descreve tabelas, comandos, pesos e contratos. O parecer técnico de
17 de dezembro de 2026 sobre a revisão `825b201` orientou as mudanças.

## O que muda num projeto

| Evento | Ação do motor | O que cabe ao agente |
|---|---|---|
| Abriu uma tarefa | Confere a árvore e procura notas, documentos e código separadamente | Começa com `analyze` e abre a fonte |
| O teste falhou | Aceita um episódio com revisão, ambiente e resultado | Regista só a observação durável e reformula a consulta |
| Encontrou um procedimento | Guarda a proposta fora do índice ativo | Explicita condição, alternativa, teste e resultado esperado |
| O teste passou | Confere a versão esperada e os hashes ao promover | Verifica se o teste cobre a afirmação e declara o resultado |
| O ficheiro mudou | Reavalia dependências pelo caminho e verifica o trecho ao ler | Confere conflitos e hipóteses em `review` |
| Mudou de branch | Compara HEAD, ancestralidade e fontes locais | Trata versões históricas compatíveis como pistas |
| Nova decisão do responsável | Exige autoria explícita e fonte para substituir a regra | Cita a decisão sem elevar uma dedução própria |

```text
ficheiros → sync → documentos e código ───────────────────────────────┐
                                                                    │
propose → fila por árvore → review → promote → notas e evidências ────┤
                               └─→ reject                           │
                                                                    ↓
         consulta → candidatos por espécie → validade → seleção → pacote
                                                                     ↓
                                      search / symbols / refs → get → fonte
```

A fila e as notas têm espaços de ids independentes. O processo de promoção usa `BEGIN IMMEDIATE`.
Quando duas propostas partem da mesma versão, a primeira promoção muda a versão esperada da segunda.
O agente precisa rever a divergência. `--result` regista uma confirmação declarada pelo operador.
O motor não executa o teste, não autentica o autor e não interpreta condições em linguagem natural.

## Tratar a pergunta certa

```bash
python3 .agents/<skill>/scripts/coala.py recall "pedido duplicado no retry" \
  --phase reproduce --path packages/api --symbol createOrder --budget 800 --explain
```

O escopo distingue a API do consumidor. Uma nota sobre idempotência por chave no mesmo tenant
não estabelece a regra para mensagens repetidas por `eventId`. Documenta essa diferença com
`--contrast`. Para editar, usa `--phase edit` e segue os chamadores. Para verificar, usa `verify`
e procura os testes de regressão. Só amplia o escopo depois de testar a condição mais ampla.

Uma nota antiga sem informação de revisão conserva a proveniência original. A migração não cria
confirmações retroativas. Um procedimento sem prova local entra como pista. Uma mudança num trecho
suspende a recomendação automática. Uma alteração fora da definição Python ou secção Markdown
pode preservar a evidência. Um hash igual também não garante a validade semântica de outras dependências.
Cita cada fonte relevante.

Por padrão cada worktree tem a sua base local. Ao apontar `--db` para a base de outra worktree
do mesmo repositório, o motor verifica as fontes da árvore chamadora e separa as propostas por árvore.
Revalida na revisão integrada antes de consolidar conhecimento para os outros ramos. Se o squash
remover a relação de ancestralidade, confirma a decisão no resultado integrado e propõe a versão
correspondente. O catálogo partilhado acompanha a última árvore sincronizada.

## Migração e recuperação

Segue o [guia de instalação](instalar.md). O ensaio confere o esquema numa cópia. A execução cria um
snapshot SQLite antes de alterar a instalação e confere identidade, conteúdo e histórico depois do
`sync`. Uma sincronização pode criar novos cartões e expirar segmentos removidos. Um erro de migração
exige conferir o diagnóstico e o backup. A migração de ficheiros e SQLite não é uma única transação.
`restore --from <snapshot> --yes` recupera os dados e abre-os no esquema do motor em execução.
Guarda backups fora do Git. `forget` não altera snapshots anteriores.

## Verificação reproduzível

```bash
python3 scripts/coala.py --selftest
python3 scripts/coala-install.py --selftest
python3 -m unittest discover -s scripts/dev -v
python3 scripts/dev/retrieval-bench.py scripts/coala.py <copia.sqlite> 100 --save <consultas.json>
python3 scripts/dev/retrieval-bench.py <outro-motor.py> <outra-copia.sqlite> --replay <consultas.json>
```

Usa snapshots da mesma base e guarda a lista de consultas em local privado. Os alvos usam ids da
fotografia. O desempate por frequência e termo e a ordenação por id tornam a amostragem repetível.
A bancada mede o ranking interno. Erros de busca e respostas vazias são contados separadamente.

Na verificação local desta revisão, duas execuções com `PYTHONHASHSEED` 17 e 71 geraram listas
idênticas. A amostra de 100 registos produziu 275 consultas a partir da mesma fotografia de 280
registos ativos. O resultado entre os cinco primeiros coincidiu nas duas versões, sem erros de busca.

| Consulta | Quantidade | Hit@5 na v3 | Hit@5 na v4 |
|---|---:|---:|---:|
| Termos raros | 91 | 100% | 100% |
| Pergunta em português | 91 | 100% | 100% |
| Título de secção | 81 | 95,1% | 95,1% |
| Partes de identificadores | 12 | 100% | 100% |

Em duas notas de procedimento quase iguais, com `--top 1`, a fonte do primeiro resultado mudou.
Nos três orçamentos testados (400, 800 e 1500), a v3 entregou a primeira nota. A v4 entregou a segunda
com um aviso sobre a primeira. A regressão executável está em `scripts/dev/test_memory.py`.
O ensaio isola seleção e orçamento. A taxa de resolução de tarefas por agentes continua por medir.

## Avaliar resultados de tarefas

```bash
python3 scripts/dev/coala_eval.py demo
python3 scripts/dev/coala_eval.py compare runs.jsonl --base v3 --candidate v4
```

`demo` usa dados simulados. `compare` recebe uma linha JSON por execução, por exemplo

```json
{"repo":"api","task":"42","commit":"a67bec9","agent":"codex","model":"M","seed":1,"arm":"v3","resolved":false,"cost":0.12}
{"repo":"api","task":"42","commit":"a67bec9","agent":"codex","model":"M","seed":1,"arm":"v4","resolved":true,"cost":0.10}
```

Regista, se disponíveis, `delivered` e `used` como booleanos observáveis, `recall_ms` e `task_ms` em
milissegundos. Fixa agente, modelo, ferramentas, cache, limites e unidade de custo. Inclui o custo
das falhas e da validação. O comparador calcula resgates, perdas, ganho em pontos percentuais, p50,
p95 e custo por solução. O intervalo de 95% reamostra repositórios inteiros 10 mil vezes. Com um
projeto, o intervalo é indefinido. Com poucos, é exploratório.

Antes de investir em embeddings, relações de compilador ou hipergrafos, compara um braço sem memória,
a versão anterior e a seleção com validade. Separa leitura congelada de aprendizagem cronológica em
bases independentes. Evita informação futura. Reserva casos de confirmação, incluindo tarefas já
resolvidas e consultas sem resposta. Define o custo máximo e a perda tolerável antes de observar os
resultados. O piloto sugerido de 40 tarefas em quatro projetos com três repetições requer um executor
de agentes e testes de aceitação próprios de cada projeto.
