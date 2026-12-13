#!/bin/bash
# Suite dos testes lentos (lista em tools/testes_lentos.txt), com limite proprio maior que o da bateria normal.
# PC (Git Bash) ou Mac:  bash tools/bateria_lentos.sh [segundos_por_arquivo] [saida]   (padrao 1500 s)
DIR=$(cd "$(dirname "$0")" && pwd)
LIMITE="${1:-1500}"
case "$(uname -s)" in
    Darwin) BATERIA_LENTOS=1 exec bash "$DIR/bateria_mac.sh" "$LIMITE" "${2:-/tmp/lentos-mac-$(date +%Y%m%d-%H%M)}" ;;
    *) BATERIA_LENTOS=1 exec bash "$DIR/bateria_pc.sh" "$LIMITE" "${2:-${TMPDIR:-/tmp}/lentos-pc-$(date +%Y%m%d-%H%M)}" ;;
esac
