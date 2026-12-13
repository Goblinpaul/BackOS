#!/bin/bash
# WindowsOS: pede ao app do Mac a pilha de todas as threads (kill -USR1), sem root e sem reiniciar.
# Rodar do PC (Git Bash) ANTES de reiniciar o app travado. Detalhe em docs/plano-windowsos.md ("pilha").
#   bash tools/pilha_mac.sh
# Para testar contra outro processo: PILHA_PADRAO='<padrao pgrep -f>' PILHA_PASTA=<pasta dos pilha-*.txt>
#   PILHA_PID=<pid> pula a busca.
# O processo precisa ter o handler (app reconstruido com mac_app/pilha_mac.py). Sem ele o USR1 MATARIA o
# processo (acao padrao do sinal), entao o script confere o log antes de mandar.
set -euo pipefail

# O alias SSH e os IPs do Mac nao ficam no codigo: WINDOWSOS_MAC_SSH (obrigatorio), WINDOWSOS_MAC_IPS e
# WINDOWSOS_MAC_HOSTKEY_ALIAS vem do ambiente ou de tools/local.env (fora do git; veja tools/local.env.example).
[ -f "$(dirname "$0")/local.env" ] && . "$(dirname "$0")/local.env"
MAC_SSH="${WINDOWSOS_MAC_SSH:-}"
[ -n "$MAC_SSH" ] || { echo "defina WINDOWSOS_MAC_SSH (alias SSH do Mac) no ambiente ou em tools/local.env" >&2; exit 4; }

PADRAO="${PILHA_PADRAO:-Contents/MacOS/BackOS}"
PASTA="${PILHA_PASTA:-\$HOME/Library/Logs/WindowsOS}"
SSH_OPTS=(-o ConnectTimeout=6)
if ! ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$MAC_SSH" true 2>/dev/null; then
    SSH_OPTS+=(-o HostName="${WINDOWSOS_MAC_IP:-$(echo ${WINDOWSOS_MAC_IPS:-} | cut -d" " -f1)}" -o HostKeyAlias="${WINDOWSOS_MAC_HOSTKEY_ALIAS:-$MAC_SSH}")
fi
mac() { ssh "${SSH_OPTS[@]}" "$MAC_SSH" "setopt nonomatch 2>/dev/null; $*"; }  # zsh do Mac: glob sem acerto nao pode abortar

PID="${PILHA_PID:-}"
if [ -z "$PID" ]; then
    PID=$(mac "pgrep -f '$PADRAO' | head -1" || true)
fi
[[ "$PID" =~ ^[0-9]+$ ]] || { echo "nao achei processo com '$PADRAO' no Mac" >&2; exit 1; }

# Prova que o handler esta instalado neste PID: o app loga "pilha_mac: kill -USR1 <pid>" ao subir.
if ! mac "grep -qs 'pilha_mac: kill -USR1 $PID ' $PASTA/Beamer.log* ${PILHA_LOG_EXTRA:-/dev/null}"; then
    cat >&2 <<MSG
PID $PID NAO tem o handler (sem a linha "pilha_mac: kill -USR1 $PID" no log). Nao mando sinal: mataria o processo.
Caminho antigo, com sudo (pede a senha do Mac):
  scp docs/provas-1c/pilha_mac.py $MAC_SSH:/tmp/pilha.py
  ssh -t "$MAC_SSH" sudo /Library/Frameworks/Python.framework/Versions/3.14/bin/python3.14 /tmp/pilha.py
  ssh "$MAC_SSH" cat /tmp/pilha.txt
MSG
    exit 2
fi

ARQ=$(mac "ls -t $PASTA/pilha-*.txt 2>/dev/null | head -1" || true)
ANTES=0
[ -n "$ARQ" ] && ANTES=$(mac "wc -c < '$ARQ'" | tr -d ' ')
mac "kill -USR1 $PID"
echo "USR1 enviado ao PID $PID; esperando o despejo..."
for _ in 1 2 3 4 5 6 7 8 9 10; do
    sleep 1
    ARQ=$(mac "ls -t $PASTA/pilha-*.txt 2>/dev/null | head -1" || true)
    [ -n "$ARQ" ] || continue
    DEPOIS=$(mac "wc -c < '$ARQ'" | tr -d ' ')
    [ "$DEPOIS" -gt "$ANTES" ] && break
done
[ -n "$ARQ" ] && [ "${DEPOIS:-0}" -gt "$ANTES" ] || { echo "o arquivo nao cresceu; processo travado no nivel do SO?" >&2; exit 3; }

LOCAL="${PILHA_SAIDA:-${TMPDIR:-/tmp}/pilha-mac-$(date +%Y%m%d-%H%M%S).txt}"
mac "tail -c +$((ANTES + 1)) '$ARQ'" > "$LOCAL"
echo "no Mac:  $ARQ"
echo "no PC:   $LOCAL ($(wc -c < "$LOCAL") bytes, $(grep -c '^Thread 0x\|^Current thread 0x' "$LOCAL") threads)"
echo "--- resumo (primeiro frame de cada thread) ---"
grep -A1 '^Thread 0x\|^Current thread 0x' "$LOCAL" | grep -v '^--' | head -40
