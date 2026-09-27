#!/usr/bin/env bash
# unlink-skill-global.sh — DESREGISTA uma skill de todos os skill roots globais desta máquina
# (inverso do link-skill-global.sh). Só mexe em SYMLINKS: move-os para
# ~/Agent-Skills/.link-backups/<timestamp>/ (reversível); diretórios reais nunca são tocados.
# Idempotente.
# Uso:  ./unlink-skill-global.sh <nome-da-skill> [--check] [--dry-run]
set -uo pipefail

NAME=""
MODE=apply
while [ $# -gt 0 ]; do
  case "$1" in
    --check)   MODE=check ;;
    --dry-run) MODE=dryrun ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    -*) echo "Erro: opção desconhecida $1 — Solução: usa --check ou --dry-run" >&2; exit 2 ;;
    *) NAME="$1" ;;
  esac
  shift
done
if [ -z "$NAME" ] || [[ "$NAME" == */* ]] || [[ "$NAME" == .* ]]; then
  echo "Erro: nome de skill inválido '$NAME' — Solução: indica só o nome (ex.: coala-memoria-material)" >&2
  exit 2
fi

BAK_ROOT="${HOME}/Agent-Skills/.link-backups"
TS="$(date +%Y%m%d-%H%M%S)"
ok(){ printf '  \033[32mOK\033[0m   %s\n' "$*"; }
skip(){ printf '  \033[36mSKIP\033[0m %s\n' "$*"; }
act(){ printf '  \033[33mACT\033[0m  %s\n' "$*"; }
err(){ printf '  \033[31mERR\033[0m  %s\n' "$*" >&2; }
hdr(){ printf '\n\033[1m== %s\033[0m\n' "$*"; }

hdr "1. Skill roots globais — $NAME (modo: $MODE)"
declare -a ROOTS=()
for r in "$HOME/.agents/skills" "$HOME/.claude/skills" "$HOME/.jcode/skills" "$HOME/.pi/agent/skills" \
         "$HOME/.dsh/skills" "$HOME/.config/opencode/skill" "$HOME/.codex/skills"; do
  [ -d "$r" ] && ROOTS+=("$r")
done
for home in "$HOME"/.claude-*; do
  [ -d "$home/skills" ] || continue
  case "$home" in *.claude-cred-backups) continue ;; esac
  ROOTS+=("$home/skills")
done
printf '  %d roots\n' "${#ROOTS[@]}"

hdr "2. Symlinks"
LEFT=0
for root in "${ROOTS[@]}"; do
  dest="$root/$NAME"
  if [ -L "$dest" ]; then
    if [ "$MODE" = apply ]; then
      flat="$(printf '%s' "${root#$HOME/}" | tr '/' '_')"
      mkdir -p "$BAK_ROOT/$TS/$flat"
      if mv "$dest" "$BAK_ROOT/$TS/$flat/"; then act "$dest → movido para $BAK_ROOT/$TS/$flat/"
      else err "$dest — falhou mover"; LEFT=1; fi
    else
      act "$dest → $(readlink "$dest") (seria desregistado)"; LEFT=1
    fi
  elif [ -e "$dest" ]; then
    err "$dest é um diretório/ficheiro real — não mexo (remove à mão se for mesmo para sair)"; LEFT=1
  else
    ok "$dest — ausente"
  fi
done

hdr "3. Resultado"
if [ "$MODE" = check ] && [ "$LEFT" -ne 0 ]; then err "ainda há registos de $NAME"; exit 1; fi
if [ "$MODE" = apply ] && [ "$LEFT" -ne 0 ]; then err "ficaram registos por remover"; exit 1; fi
ok "concluído (modo: $MODE)"
