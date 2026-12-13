#!/bin/bash
# WindowsOS: leva os commits do PC para o clone do Mac (~/dev/WindowsOS) por git, no lugar do scp de arquivos.
# Fluxo e motivo em docs/fluxo-mac-git.md. Roda no PC (Git Bash), na raiz do repo.
#   bash tools/enviar_mac.sh            # manda a main
#   bash tools/enviar_mac.sh outra-ramo # manda outra branch (o Mac precisa estar nela)
# Só commits vão; o que não está commitado no PC fica no PC.
# Caminho: plano A = o Mac faz git fetch do origin (quando o origin já tem o HEAD do PC);
#          plano B = git bundle por scp (sempre funciona, não precisa de credencial do GitHub no Mac).
# O Mac só avança em fast-forward e nada é sobrescrito: se a árvore de lá tiver algo solto, ou se
# o Mac tiver commit que o PC não tem, o script para e não mexe em nada.
set -euo pipefail

# O alias SSH e os IPs do Mac nao ficam no codigo: WINDOWSOS_MAC_SSH (obrigatorio), WINDOWSOS_MAC_IPS e
# WINDOWSOS_MAC_HOSTKEY_ALIAS vem do ambiente ou de tools/local.env (fora do git; veja tools/local.env.example).
[ -f "$(dirname "$0")/local.env" ] && . "$(dirname "$0")/local.env"
MAC_SSH="${WINDOWSOS_MAC_SSH:-}"
[ -n "$MAC_SSH" ] || { echo "defina WINDOWSOS_MAC_SSH (alias SSH do Mac) no ambiente ou em tools/local.env" >&2; exit 4; }

BRANCH="${1:-main}"
MAC_DIR='~/dev/WindowsOS'
MAC_BUNDLE='~/dev/windowsos-pc.bundle'

# O DHCP muda o IP do Mac. Quando o alias SSH nao responde, tenta os IPs de WINDOWSOS_MAC_IPS (e WINDOWSOS_MAC_IP)
# com a chave de host de WINDOWSOS_MAC_HOSTKEY_ALIAS (padrao: o proprio alias). Tudo vem de tools/local.env.
SSH_OPTS=(-o ConnectTimeout=6)
HOSTKEY="${WINDOWSOS_MAC_HOSTKEY_ALIAS:-$MAC_SSH}"
if ! ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$MAC_SSH" true 2>/dev/null; then
    achou=""
    for ip in ${WINDOWSOS_MAC_IP:-} ${WINDOWSOS_MAC_IPS:-}; do
        if ssh "${SSH_OPTS[@]}" -o BatchMode=yes -o HostName="$ip" -o HostKeyAlias="$HOSTKEY" "$MAC_SSH" true 2>/dev/null; then
            achou="$ip"; break
        fi
    done
    [ -n "$achou" ] || { echo "o Mac não respondeu no alias nem nos IPs de WINDOWSOS_MAC_IP(S)" >&2; exit 5; }
    SSH_OPTS+=(-o HostName="$achou" -o HostKeyAlias="$HOSTKEY")
fi
mac() { ssh "${SSH_OPTS[@]}" "$MAC_SSH" "$@"; }

git rev-parse --verify -q "refs/heads/$BRANCH" >/dev/null || { echo "não existe a branch $BRANCH no PC" >&2; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || echo "aviso: há mudanças não commitadas no PC; elas NÃO vão para o Mac"

# 1. O Mac está limpo e na branch certa? (protege edição que só exista lá)
estado=$(mac "cd $MAC_DIR && git branch --show-current && git status --porcelain")
atual=$(printf '%s\n' "$estado" | head -1)
solto=$(printf '%s\n' "$estado" | tail -n +2)
[ "$atual" = "$BRANCH" ] || { echo "o Mac está na branch '$atual', não em '$BRANCH'; nada foi feito" >&2; exit 2; }
if [ -n "$solto" ]; then
    echo "a árvore do Mac tem arquivos soltos; nada foi feito. Commite lá ou traga para o PC antes:" >&2
    printf '%s\n' "$solto" >&2
    exit 3
fi

pc_head=$(git rev-parse "$BRANCH")

# 2. Plano A: o Mac busca do origin privado, se o origin já tem exatamente este HEAD (o script não faz push).
#    Sem prompt nem espera: credencial ausente no Mac ou rede fora → cai no plano B.
via=""
#    No Mac o origin vai por ssh com a deploy key SÓ LEITURA (~/.ssh/<chave_deploy>, Host github.com
#    no ~/.ssh/config de lá). O macOS não tem `timeout`: o limite é o ConnectTimeout do ssh.
origin_url="${WINDOWSOS_MAC_ORIGIN:-https://github.com/GoblinPaul/BackOS.git}"
origin_head=$(GIT_TERMINAL_PROMPT=0 timeout 30 git ls-remote origin "refs/heads/$BRANCH" 2>/dev/null | cut -f1 || true)
if [ "$origin_head" = "$pc_head" ]; then
    if mac "cd $MAC_DIR && { git remote get-url origin >/dev/null 2>&1 || git remote add origin $origin_url; } \
        && git remote set-url origin $origin_url \
        && GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND='ssh -o BatchMode=yes -o ConnectTimeout=10' git fetch -q origin $BRANCH \
        && git merge -q --ff-only origin/$BRANCH" 2>/dev/null; then
        via="origin"
    else
        echo "plano A (fetch do origin no Mac) falhou; indo pelo bundle" >&2
    fi
else
    echo "origin não está em ${pc_head:0:7} (sem push ainda?); indo pelo bundle" >&2
fi

# 3. Plano B: pacote git com a branch, levado ao Mac por scp. O git confere a integridade no fetch.
if [ -z "$via" ]; then
    pacote="${TMPDIR:-/tmp}/windowsos-pc.bundle"   # sobrescrito a cada envio
    git bundle create -q "$pacote" "$BRANCH"
    scp -q "${SSH_OPTS[@]}" "$pacote" "$MAC_SSH:$MAC_BUNDLE"
    # No Mac: remote 'pc' aponta para o pacote; só fast-forward.
    mac "cd $MAC_DIR && { git remote get-url pc >/dev/null 2>&1 || git remote add pc $MAC_BUNDLE; } \
        && git bundle verify -q $MAC_BUNDLE && git fetch -q pc && git merge -q --ff-only pc/$BRANCH"
    via="bundle"
fi

mac_head=$(mac "cd $MAC_DIR && git rev-parse HEAD")
[ "$pc_head" = "$mac_head" ] || { echo "o Mac ficou em $mac_head, o PC está em $pc_head" >&2; exit 4; }
echo "Mac em $(git log -1 --format='%h %s' "$BRANCH") (via $via)"
