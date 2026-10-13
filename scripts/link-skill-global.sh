#!/usr/bin/env bash
# link-skill-global.sh — regista as skills DESTE repositório, por symlink, em todos os skill roots
# globais desta máquina (mesmas convenções do config-agent-skills). Idempotente.
# Skills registadas: a da raiz (coala-agent-skill — instala) e cada pasta skills/<nome>/ com SKILL.md
# (coala-upgrade-agent-skill — arruma projetos com a versão antiga).
# Uso:  ./link-skill-global.sh [--check] [--dry-run]
set -uo pipefail

REPO="$(readlink -f "$(cd "$(dirname "$0")/.." && pwd)")"
BAK_ROOT="${HOME}/Agent-Skills/.link-backups"

MODE=apply
while [ $# -gt 0 ]; do
  case "$1" in
    --check)   MODE=check ;;
    --dry-run) MODE=dryrun ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "Erro: opção desconhecida $1 — Solução: usa --check ou --dry-run" >&2; exit 2 ;;
  esac
  shift
done

ok(){ printf '  \033[32mOK\033[0m   %s\n' "$*"; }
skip(){ printf '  \033[36mSKIP\033[0m %s\n' "$*"; }
act(){ printf '  \033[33mACT\033[0m  %s\n' "$*"; }
err(){ printf '  \033[31mERR\033[0m  %s\n' "$*" >&2; }
hdr(){ printf '\n\033[1m== %s\033[0m\n' "$*"; }

FAIL=0
TS="$(date +%Y%m%d-%H%M%S)"

declare -a SKILLS=("$REPO")
for d in "$REPO"/skills/*/; do
  [ -f "${d}SKILL.md" ] && SKILLS+=("${d%/}")
done

hdr "0. Preflight — ${#SKILLS[@]} skill(s) em $REPO"
for SRC in "${SKILLS[@]}"; do
  NAME="$(basename "$SRC")"
  [ -f "$SRC/SKILL.md" ] || { err "fonte inválida: $SRC/SKILL.md não existe"; exit 1; }
  # Frontmatter estrutural (delimitadores + name/description não vazios + name == diretório)
  if ! awk -v want="$NAME" '
    NR==1 && $0!="---" { print "sem frontmatter"; exit 1 }
    NR>1 && $0=="---"  { end=1; exit }
    /^name:/        { sub(/^name:[ \t]*/,""); n=$0 }
    /^description:/ { sub(/^description:[ \t]*/,""); d=$0 }
    END { if(!end||n==""||d==""){print "frontmatter incompleto"; exit 1}
          if(n!=want){print "name="n" != "want; exit 1} }
  ' "$SRC/SKILL.md" >/dev/null 2>&1; then
    err "frontmatter inválido em $SRC/SKILL.md (precisa de name == '$NAME' e description)"; exit 1
  fi
  ok "$NAME — fonte e frontmatter válidos ($SRC)"
done

hdr "1. Descoberta dos skill roots globais"
declare -a ROOTS=() WHY=()
add_root(){ [ -d "$1" ] || { skip "$3 — home ausente ($1)"; return; }; ROOTS+=("$2"); WHY+=("$3"); }
add_root "$HOME/.agents"          "$HOME/.agents/skills"          "universal (dsh user-agents + opencode external)"
add_root "$HOME/.claude"          "$HOME/.claude/skills"          "Claude Code (perfil default) + opencode external"
add_root "$HOME/.jcode"           "$HOME/.jcode/skills"           "jcode (root global próprio)"
add_root "$HOME/.pi/agent"        "$HOME/.pi/agent/skills"        "pi-coding-agent (<agentDir>/skills)"
add_root "$HOME/.dsh"             "$HOME/.dsh/skills"             "dsh (user-dsh, rank 400)"
add_root "$HOME/.config/opencode" "$HOME/.config/opencode/skill"  "opencode (global, dir no singular)"
add_root "$HOME/.codex"           "$HOME/.codex/skills"           "codex (preventivo)"
for home in "$HOME"/.claude-*; do
  [ -d "$home" ] || continue
  case "$home" in *.claude-cred-backups) continue ;; esac
  if [ -f "$home/.claude.json" ] || [ -f "$home/settings.json" ]; then
    add_root "$home" "$home/skills" "conta Claude $(basename "$home")"
  fi
done
printf '  %d roots\n' "${#ROOTS[@]}"

hdr "2. Symlinks"
for SRC in "${SKILLS[@]}"; do
  NAME="$(basename "$SRC")"
  for i in "${!ROOTS[@]}"; do
    root="${ROOTS[$i]}"; why="${WHY[$i]}"; dest="$root/$NAME"
    if [ ! -d "$root" ]; then
      if [ "$MODE" = apply ]; then mkdir -p "$root" && act "$root — root criado"; else skip "$root (seria criado)"; fi
    fi
    if [ -L "$dest" ]; then
      cur="$(readlink -f "$dest" 2>/dev/null || true)"
      if [ "$cur" = "$SRC" ]; then ok "$dest — já correto ($why)"; continue; fi
      if [ "$MODE" = apply ]; then
        mkdir -p "$BAK_ROOT/$TS"; mv "$dest" "$BAK_ROOT/$TS/" && act "$dest — link divergente movido para backup"
      else
        act "$dest — link divergente seria movido ($why)"; continue
      fi
    elif [ -e "$dest" ]; then
      # Alinhado com o unlink-skill-global.sh: diretório/ficheiro REAL nunca é movido para backup.
      err "Erro: $dest é um diretório/ficheiro real — Solução: remove-o à mão se for mesmo para sair (nunca movo dados de skill para backup)"
      FAIL=1; continue
    fi
    if [ "$MODE" = apply ]; then
      ln -s "$SRC" "$dest" && act "$dest → $SRC ($why)"
    else
      act "$dest → $SRC (seria criado) ($why)"
    fi
  done
done

hdr "3. Resultado"
if [ "$MODE" = check ]; then
  for SRC in "${SKILLS[@]}"; do
    for i in "${!ROOTS[@]}"; do
      dest="${ROOTS[$i]}/$(basename "$SRC")"
      [ "$(readlink -f "$dest" 2>/dev/null)" = "$SRC" ] || { FAIL=1; err "fora de conformidade: $dest"; }
    done
  done
  [ "$FAIL" -eq 0 ] && ok "todos os roots em conformidade" || { err "há roots fora de conformidade"; exit 1; }
elif [ "$FAIL" -ne 0 ]; then
  err "há registos por resolver (ver ERR acima)"; exit 1
else
  ok "concluído (modo: $MODE)"
fi
