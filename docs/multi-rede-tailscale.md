# Multi-rede com Tailscale: estado e o que falta

Rascunho de 20/11/2026 (volta 17, item c). Só leitura; nada foi instalado nem alterado.
Sem IP, conta, rede Tailscale nem nome de máquina neste arquivo (cru fora do repo).

## 1. MEDIDO em 20/11

| | PC (Windows) | Mac |
|---|---|---|
| Instalado | sim, CLI em `Program Files\Tailscale` | sim, `Tailscale.app` (CLI só dentro do app; `tailscale` não está no PATH) |
| Versão | 1.104.6 (`tailscale version`) | 1.104.7 (binário do app, `version`) |
| Daemon | rodando | `tailscaled` rodando (`pgrep`) |
| Estado | Running (`status --json`, `BackendState`) | Running (binário do app, `status --json`) |
| Peers | 2 (contagem de `Peer`) | 9 (idem) |
| MagicDNS | sim (`CurrentTailnet.MagicDNSEnabled`) | sim (idem) |

Os dois estão logados na mesma conta/rede Tailscale? NÃO MEDIDO (comparar exigiria ler nomes; fora do pedido).
O Mac enxerga o PC como peer? NÃO MEDIDO. Latência e MTU do túnel: NÃO MEDIDO.
Perfil de firewall da interface Tailscale no Windows: NÃO MEDIDO.

## 2. Como o WindowsOS acha o par hoje (MEDIDO no código)

- Link TCP na porta 24820 (`core/protocol.py:57`, `DEFAULT_PORT`); farol UDP na 24821 (`core/protocol.py:58`, `PAIRING_PORT`).
- O farol sai por broadcast: `255.255.255.255` mais o broadcast dirigido de cada interface IPv4
  (`core/pairing.py:984-1012`, `SO_BROADCAST` em `core/protocol.py:965`). Hyper-V/segunda interface já exigiu o dirigido (comentário em `core/pairing.py:988-995`).
- O par é identificado pelo `id` do farol: `beacon_matches` casa farol e Mac salvo por id, ou por nome+plataforma
  se faltar id (`win_app/vigia_win.py:146-162`). `BeaconListener` está na mesma área (`win_app/vigia_win.py:165`).
- `_note_beacon` guarda o endereço de origem do farol (`core/pairing.py:1664-1667`).
- O link segue esse endereço: `follow` escolhe o endpoint pelo id da máquina (`core/link.py:1018-1039`, `_try_by_id`),
  e `_try_by_id` é a única tentativa em endereço de farol que entrada salva aceita (`core/link.py:156-160`, uso em `:297-301`).
- Conexão autenticada com `_rehome` move o `host` salvo (`core/link.py:161`, `:531`), via `admit(..., rehome=True)`.
  A lista de pares é o `PeerBook` (`core/receiver.py:277`), com `host`, `port`, `id` e `host_pinned` por entrada.
- Resumo: host salvo é só IP/nome para TCP; o reencontro quando o IP muda depende do farol na LAN.

Por que não atravessa redes (NOTA, conhecimento do protocolo, não medido aqui): broadcast é limitado ao domínio L2;
o Tailscale/WireGuard é L3 ponto a ponto e não encaminha broadcast. Multicast também não, por padrão.
Então fora da LAN o farol nunca chega. O TCP unicast ao IP/nome do par chega sem problema pelo túnel.

## 3. O que seria preciso (recomendação primeiro)

**Recomendação:** não mexer na descoberta. Deixar o `host` salvo aceitar um nome MagicDNS ou um IP do rede Tailscale,
digitado pelo usuário (campo de host que já existe, sem dependência de Tailscale), e fazer o link tentar esse host
por TCP unicast quando o farol não chega. Opcional depois: botão «achar no Tailscale» que lê `tailscale status --json`
só se o CLI existir; falha de leitura = campo manual, sem erro.

Itens (NOTA/ESTIMATIVA, nada disso está implementado):

1. **Host salvo = nome ou IP.** Verificar que `_target`/validação de host (`core/link.py:~290`) e o pareamento aceitam nome DNS
   e não só IPv4. NÃO MEDIDO; ler antes de prometer.
2. **Sonda unicast.** Sem farol por N segundos, tentar o `host` salvo direto (já é o caminho padrão para entrada
   fixada, `host_pinned`); o ganho é não depender de `follow`. Cuidar para o `_rehome` não trocar um host
   rede Tailscale fixado por um endereço de LAN (e vice-versa) sem querer.
3. **Ordem LAN → rede Tailscale.** LAN primeiro (menor latência); se o farol sumir e o TCP da LAN falhar, cair no host
   alternativo. Exige guardar dois endereços por par (LAN e alternativo) em vez de um `host`. Mudança de formato do
   `PeerBook`: precisa de migração e de entrada em `docs/WIRE.md`.
4. **Latência e MTU (ESTIMATIVA).** WireGuard reduz o MTU (tipicamente 1280 no Tailscale) e, com relay DERP, a latência
   sobe muito. Mouse é fluxo pequeno de UDP/TCP; o risco é jitter, não banda. Medir RTT direto vs DERP
   (`tailscale ping`) antes de decidir. Mensagens maiores que o MTU precisam de fragmentação no TCP (já é fluxo, sem problema)
   e nada UDP grande no caminho de dados.
5. **Pareamento.** O código de pareamento usa o farol na 24821 (`core/pairing.py:1210`, `:1852`), logo só funciona na LAN.
   Recomendação: parear uma vez na LAN, depois usar o host alternativo. Parear só pelo rede Tailscale exigiria TCP unicast
   na 24821 com host digitado; NÃO existe hoje.
6. **Firewall do Windows.** As regras atuais são perfil Private (`win_app/firewall_win.py:71`). O perfil que o Windows
   dá à interface Tailscale: NÃO MEDIDO (costuma aparecer como rede não identificada/Public, ESTIMATIVA). Se Public,
   a regra Private não cobre; seria preciso regra restrita à interface ou ao intervalo do rede Tailscale, e o aviso de firewall
   (`firewall_win.py:214-229`) hoje fala de rede privada, então precisaria de texto próprio. ACLs do Tailscale
   também podem bloquear a porta; isso é fora do app.
7. **Mac.** Firewall do macOS e permissão de rede local não foram checados. NÃO MEDIDO.

## 4. O que NÃO fazer

- Não exigir Tailscale nem depender do CLI; sem ele o app funciona como hoje.
- Não gravar conta, rede Tailscale, IP 100.x nem nome de máquina no repo, em log de diagnóstico ou em fixture.
- Não abrir a porta ao mundo nem trocar o perfil de rede do Windows em nome do usuário.
- Não substituir o farol por serviço externo (relay próprio): fora de escopo e muda o modelo de confiança.
