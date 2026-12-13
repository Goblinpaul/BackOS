# Frente 07: auto-conexao

Pedido do dono (22/11 09:21): ligar o Windows, o app conectar sozinho e o crossing ficar certo pela
posicao dos monitores. Branch `redesign/07-auto-conexao`, de `redesign-v1.1` 5648fbd.

## 1. Reconexao com backoff (FEITO, iteracao 1)

- `core/backoff.py`: espera de 2 s que dobra ate 30 s; jitter que encurta ate 20 % (nunca passa do teto).
  Para outro intervalo (testes usam 0,05 s) o teto e 15x o intervalo.
- `core/link.py` (`OutboundLink`, usado pelos DOIS apps): cada falha de discagem espera `backoff.failed()`;
  o link que sobe (`_serve`) zera o backoff, entao a primeira rediscagem depois de uma queda e 2 s.
  `refresh()` e o novo `wake_now()` zeram e acordam na hora. `FORGOTTEN_RETRY_SECONDS` (30 s) continua
  sendo o piso quando o par esqueceu o pareamento.
- O `mac_app/bridge.py:2572` (`_connection_worker`) NAO e reconexao: so sincroniza a lista de links a cada
  `reconnect_interval_s`. Ficou como estava.
- Gancho de rede/suspensao: no Mac nao havia; criado `mac_app/screen_watch.py` (ver item 3), que liga
  `NSWorkspaceDidWakeNotification` a `bridge.wake_links()` (acorda so os links que estao caidos).
  No PC nao havia gancho (procurado: WM_POWERBROADCAST, NotifyAddrChange). Iteracao 2: criado
  `win_app/power_watch.py` (filtro nativo Qt; `WM_POWERBROADCAST` com `PBT_APMRESUMEAUTOMATIC`/
  `PBT_APMRESUMESUSPEND` -> `kvm_bridge_win._wake_links` -> `sender.LinkSet.wake()` -> `wake_now()` em
  cada link; nunca consome a mensagem). Instalado em `kvm_bridge_win.py` logo apos ligar os sinais de tela.
  Teste: `win_app/tests/test_power_watch.py` (4: so resume conta, MSG real lido do endereco, filtro acorda e
  devolve `(False, 0)`, `LinkSet.wake` chega a todos os links). NAO MEDIDO num resume real (app instalado
  nao foi trocado nem reiniciado, regra da frente). Troca de rede no PC: sem gancho, fica so o backoff.

Teste: `core/tests/test_link_backoff.py` (10, relogio falso: evento de espera que grava os tempos e
fonte aleatoria fixa; 2, 4, 8, 16, 30, 30, 30; jitter 0,5 -> 1,8 / 3,6 / 7,2; link que sobe volta ao 1o passo).

```
PYTHONUTF8=1 PYTHONPATH=. <venv>/python.exe -m unittest core.tests.test_link_backoff
```

## 2. Boot (FEITO, iteracao 2)

- "Abrir ao iniciar" JA EXISTE nos dois: PC em `win_app/autostart_win.py` (Tarefa Agendada por usuario,
  modos `windows` / `mac` (vigia, padrao, decisao do dono 18/11 20:19) / `manual`); Mac em
  `mac_app/login_item.py` (SMAppService). Por isso nao foi criado um segundo caminho por HKCU Run
  (dois mecanismos abririam o app duas vezes). DIVERGENCIA DO PEDIDO: o prompt pedia valor Run
  "WindowsOS" padrao LIGADO; o padrao existente e o modo `mac` (vigia), decisao anterior do dono. Nao mudado.
- Teste `win_app/tests/test_auto_conexao_boot.py` (5): com par pareado o `LinkSet` (o que a janela
  sincroniza de `settings["peers"]` ao abrir) cria e inicia o link sozinho; sem par nada disca; token
  digitado ou migrado do 1.4 nao conta como par; sem par troca de tela nao cria zona; a opcao existe.

### Boot real do PC em processo separado (iteracao 3, MEDIDO 22/11 10:37-10:40 BRT)

`win_app/tests/boot_probe_r07.py <pasta-de-log>` (nao e unittest). O pai cria um LOCALAPPDATA
temporario (a variavel que `app_dir.py` ja le; o settings.json do teste fica em `<tmp>\WindowsOS`,
nunca no real) e um Mac falso (`core/tests/responder_harness.Machine`) em loopback numa porta livre
(nunca 24820). O filho faz o que a janela faz ao abrir: `load_config` + `ReadFallbackPeerBook` +
`LinkSender.start(config)`. Sem janela, sem hooks de entrada e sem responder: um segundo app completo
brigaria com os hooks e a instancia unica do instalado (DESVIO do pedido "suba o app": sobe o caminho
de boot, nao a janela). Unico gancho de teste: `is_local=False`, porque 127.0.0.1 e (com razao) este PC.

- Caso 2, sem par: 0 links, 0 discagens, 0 conexoes num ouvinte na porta, peers e zonas continuam `[]`.
- Caso 1, pareado: link em 0,42 s desde o spawn (0,07 s desde o boot do filho). Mac falso para: esperas
  entre o fim de uma discagem e a proxima 1,71 / 3,26 / 7,68 / 12,95 / 26,3 / 24,46 / 25,03 s
  (= 2/4/8/16/30/30/30 menos jitter de 0-20 %, `core/backoff.py:44` so encurta). Cada discagem a porta
  fechada leva ~2 s no Windows (dois connects de ~1 s), por isso a espera e medida do fim, nao do inicio.
  Mac falso volta na mesma porta: religa na proxima discagem; nova queda: 1,96 / 3,66 s (voltou a 2 s).

## 3. Crossing pela geometria real (FEITO; Mac real MEDIDO pelo orquestrador 22/11 10:11)

- Mac: antes so reagia a troca de tela no tick de status (`mac_app/windows_input.py:125`). Agora
  `mac_app/screen_watch.py` observa `NSApplicationDidChangeScreenParametersNotification` e chama
  `crossing_displays_changed` na hora (ligado em `kvm_bridge_app.TrayApp.__init__`, modulo no `setup.py`).
  Teste: `mac_app/tests/test_screen_watch.py` (5, centros falsos, roda no PC). Mac real: MEDIDO pelo
  orquestrador 22/11 10:11 com 20e7619 do codigo-fonte (sem instalar): modo 1920x1080 -> 1600x900 ->
  1920x1080 (kCGConfigureForAppOnly) deu 2 notificacoes (1,36 s e 4,72 s), display_map acompanhou,
  `displays_changed` recompilou com a geometria nova, link PC-Mac ficou vivo.
- e2e `core/tests/test_auto_conexao_crossing.py` (9 na iteracao 1, 14 na 2; MEDIDO no PC 22/11): telas do PC 1920x1080 em 0,0
  e -1920,257 (sinteticas, iguais as medidas). Mac a esquerda -> zona na tela "1" (a de -1920); a direita
  -> tela "0". 1->2 telas: zona vai para a nova tela da esquerda, `send_picture`. Tela da esquerda removida:
  zona passa para a "0", `send_picture`. Principal trocada (origem muda) e ordem trocada: a zona segue a
  geometria, nao o numero. Mesmas telas de novo: nada muda, nada e enviado. Resolucao nova no Mac
  (1920x1080 -> 1512x982): geometria salva no tile, `send_picture`; o span e fracao da borda, entao com
  uma tela continua [0,1]. Sem par: nenhuma zona. Esse comportamento JA EXISTIA no core; o teste o fixa.
- Iteracao 2: `receive_picture` no PC com a imagem do Mac de resolucao nova (1512x982): PC guarda a
  geometria nova do tile do Mac, zona continua `edge/1/left`, lado intacto (`left, 5, PC`). Teste
  `test_the_pc_takes_the_macs_new_resolution_and_keeps_its_zone`.
- Hotplug real no Windows (`kvm_bridge_win.py:708-710` geometryChanged/screenAdded/screenRemoved ->
  `_displays_changed`) ja existia; NAO MEDIDO com monitor fisico nesta frente.

## 4. Lado na primeira conexao (FEITO, iteracao 2: so testes, comportamento preservado)

- Nada de localizacao fisica inventada (pedido revisado: o SO so sabe das proprias telas). A ideia
  anterior deste doc de escolher o lado pelo arranjo das telas do PC foi DESCARTADA.
- Existente, MEDIDO 22/11 10:05: Mac `core/ways.py:1373 default_side` poe o PC a direita, sem carimbo
  (`side_set_at=0`, `side_by=""`), entao qualquer escolha vence. No PC, um par sem lado no primeiro
  link fica onde `derive_layout` poe o tile (embaixo) e o compile carimba `side=bottom` com
  `layout_set_at` do PC. Preservado; o usuario escolhe no Arranjo.
- Testes `ChosenSideTests` (3): troca de tela nunca muda `side/side_set_at/side_by`; sem lado, o drop
  no Arranjo (Mac a esquerda) vira o lado e a zona vai para a tela da esquerda, e sobrevive a tela
  removida; o padrao do Mac nunca substitui um lado escolhido. `NoPairTests`: sem par, peers e zonas
  continuam vazios e a entrada nao e tocada.

## Bateria

```
cd <worktree>;          PYTHONUTF8=1 QT_QPA_PLATFORM=offscreen <venv>/python.exe -m unittest discover -s core/tests -t .
cd <worktree>/win_app;  PYTHONUTF8=1 QT_QPA_PLATFORM=offscreen <venv>/python.exe -m unittest discover -s tests
```
`<venv>` = `win_app\.venv\Scripts` do checkout principal do beamer. Resultado em `status/07-auto-conexao/outcome.md`.

HERDADO (MEDIDO na base 5648fbd, iteracao 3): `test_pc_three_machines` CrossingPageTests
`test_removing_a_machine_that_shared_a_side_leaves_the_zones_as_a_fresh_compile` falha igual na base
(`(peer, 'part')` ausente, so `edge`); nao e desta frente.
