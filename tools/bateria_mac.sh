#!/bin/bash
# Bateria do Mac, um arquivo de teste por vez com limite de tempo (a discover inteira não termina).
# Roda no Mac, na raiz do clone:  bash tools/bateria_mac.sh [segundos_por_arquivo] [saida]
# Pula os lentos de tools/testes_lentos.txt (BATERIA_LENTOS=1 roda so eles; ver tools/bateria_lentos.sh).
# BATERIA_SO="core/tests/test_x.py mac_app/tests/test_y.py" roda so esses arquivos (lentos inclusive).
# Resumo em <saida>/resumo.txt (OK / FALHA / TEMPO / PULADO por arquivo); log de cada um em <saida>/<arquivo>.log.
LIMITE="${1:-90}"
SAIDA="${2:-/tmp/bateria-mac-$(date +%Y%m%d-%H%M)}"
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
PY="$RAIZ/mac_app/.venv/bin/python3"
mkdir -p "$SAIDA"
: > "$SAIDA/resumo.txt"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
# Regra da bateria (docs/plano-windowsos.md): render nenhum dentro do repo.
mkdir -p "$SAIDA/renders"
export BEAMER_PAIRUI_RENDERS="$SAIDA/renders" BEAMER_RENDERS="$SAIDA/renders" BEAMER_RENDER_OUT="$SAIDA/renders"

# Espera até LIMITE segundos; macOS não tem `timeout`.
roda() {
    local log="$1"; shift
    "$@" > "$log" 2>&1 &
    local pid=$! t=0
    while kill -0 "$pid" 2>/dev/null; do
        if [ "$t" -ge "$LIMITE" ]; then kill -TERM "$pid" 2>/dev/null; sleep 2; kill -KILL "$pid" 2>/dev/null; wait "$pid" 2>/dev/null; return 124; fi
        sleep 1; t=$((t + 1))
    done
    wait "$pid"
}

for pasta in core/tests mac_app/tests; do
    case "$pasta" in
        core/tests) cwd="$RAIZ"; pp="$RAIZ" ;;
        mac_app/tests) cwd="$RAIZ/mac_app"; pp="$RAIZ:$RAIZ/mac_app/tests" ;;
    esac
    for f in "$RAIZ/$pasta"/test_*.py; do
        base=$(basename "$f" .py)
        rel="$pasta/$(basename "$f")"
        if [ -n "${BATERIA_SO:-}" ]; then
            case " $BATERIA_SO " in *" $rel "*) ;; *) continue ;; esac
        fi
        if grep -v '^#' "$RAIZ/tools/testes_lentos.txt" | tr -d '' | grep -qxF "$rel"; then lento=1; else lento=0; fi
        if [ "${BATERIA_LENTOS:-0}" = 1 ]; then
            [ "$lento" = 1 ] || continue
        elif [ "$lento" = 1 ] && [ -z "${BATERIA_SO:-}" ]; then
            printf 'PULADO %s (lento: tools/bateria_lentos.sh)
' "$rel" >> "$SAIDA/resumo.txt"; continue
        fi
        nome="${pasta//\//_}-$base"
        case "$pasta" in core/tests) mod="core.tests.$base" ;; *) mod="tests.$base" ;; esac
        inicio=$(date +%s)
        (cd "$cwd" && export PYTHONPATH="$pp" && roda "$SAIDA/$nome.log" "$PY" -m unittest "$mod")
        rc=$?
        dur=$(( $(date +%s) - inicio ))
        n=$(grep -Eo '^Ran [0-9]+' "$SAIDA/$nome.log" | grep -Eo '[0-9]+' || echo 0)
        case "$rc" in 0) st=OK ;; 124) st=TEMPO ;; *) st=FALHA ;; esac
        printf '%s %s rc=%s testes=%s %ss\n' "$st" "$pasta/$(basename "$f")" "$rc" "$n" "$dur" >> "$SAIDA/resumo.txt"
    done
done
printf 'FIM %s\n' "$(date +%T)" >> "$SAIDA/resumo.txt"
