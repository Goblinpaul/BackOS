#!/bin/bash
# Bateria do PC, um arquivo de teste por vez com limite de tempo (a discover inteira não termina).
# Roda no PC (Git Bash), de qualquer pasta:  bash tools/bateria_pc.sh [segundos_por_arquivo] [saida]
# Pula os lentos de tools/testes_lentos.txt (BATERIA_LENTOS=1 roda so eles; ver tools/bateria_lentos.sh).
# Resumo em <saida>/resumo.txt (OK / FALHA / TEMPO / PULADO por arquivo); log de cada um em <saida>/<arquivo>.log.
# Par do tools/bateria_mac.sh.
LIMITE="${1:-90}"
PADRAO="${BATERIA_PADRAO:-test_*.py}"   # ex.: BATERIA_PADRAO=test_link.py roda só esse
SAIDA="${2:-${TMPDIR:-/tmp}/bateria-pc-$(date +%Y%m%d-%H%M)}"
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
RAIZ_W=$(cd "$RAIZ" && pwd -W)          # caminho Windows para o PYTHONPATH (separador ;)
PY="$RAIZ/win_app/.venv/Scripts/python.exe"
mkdir -p "$SAIDA"
: > "$SAIDA/resumo.txt"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
# Regra da bateria (docs/plano-windowsos.md): render nenhum dentro do repo.
mkdir -p "$SAIDA/renders"
REND=$(cd "$SAIDA/renders" && pwd -W)
export BEAMER_PAIRUI_RENDERS="$REND" BEAMER_RENDERS="$REND" BEAMER_RENDER_OUT="$REND"
antes=$(git -C "$RAIZ" status --porcelain)

for pasta in core/tests win_app/tests; do
    for f in "$RAIZ/$pasta"/$PADRAO; do
        [ -e "$f" ] || continue
        base=$(basename "$f" .py)
        rel="$pasta/$(basename "$f")"
        if grep -v '^#' "$RAIZ/tools/testes_lentos.txt" | tr -d '' | grep -qxF "$rel"; then lento=1; else lento=0; fi
        if [ "${BATERIA_LENTOS:-0}" = 1 ]; then
            [ "$lento" = 1 ] || continue
        elif [ "$lento" = 1 ]; then
            printf 'PULADO %s (lento: tools/bateria_lentos.sh)
' "$rel" >> "$SAIDA/resumo.txt"; continue
        fi
        nome="${pasta//\//_}-$base"
        inicio=$(date +%s)
        case "$pasta" in
            core/tests) (cd "$RAIZ" && PYTHONPATH="$RAIZ_W" timeout -k 5 "$LIMITE" "$PY" -m unittest "core.tests.$base") ;;
            win_app/tests) (cd "$RAIZ/win_app" && PYTHONPATH="$RAIZ_W;$RAIZ_W/win_app" \
                timeout -k 5 "$LIMITE" "$PY" -m unittest discover -s tests -p "$base.py") ;;
        esac > "$SAIDA/$nome.log" 2>&1
        rc=$?
        dur=$(( $(date +%s) - inicio ))
        n=$(grep -Eo '^Ran [0-9]+' "$SAIDA/$nome.log" | grep -Eo '[0-9]+' || echo 0)
        case "$rc" in 0) st=OK ;; 124|137) st=TEMPO ;; *) st=FALHA ;; esac
        printf '%s %s rc=%s testes=%s %ss\n' "$st" "$pasta/$(basename "$f")" "$rc" "$n" "$dur" >> "$SAIDA/resumo.txt"
    done
done

# A árvore tem de sair como entrou.
depois=$(git -C "$RAIZ" status --porcelain)
if [ "$antes" = "$depois" ]; then
    echo "ARVORE igual a de antes" >> "$SAIDA/resumo.txt"
else
    { echo "ARVORE SUJA: diferenca no git status"; diff <(printf '%s\n' "$antes") <(printf '%s\n' "$depois"); } >> "$SAIDA/resumo.txt"
fi
printf 'FIM %s\n' "$(date +%T)" >> "$SAIDA/resumo.txt"
awk '{print $1}' "$SAIDA/resumo.txt" | grep -E '^(OK|FALHA|TEMPO|PULADO)$' | sort | uniq -c
echo "resumo: $SAIDA/resumo.txt"
