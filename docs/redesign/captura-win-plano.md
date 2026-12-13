# Frente 04 — captura no PC (iScreenshot Windows): plano e estado

Atualizado 22/11/2026, iteração 5 (frente fechada como modelo sem UI; resultado no outcome.md da frente). Rótulos: MEDIDO / HERDADO / SUPOSIÇÃO.

> **Nome visível (decisão do dono 22/11 09:20):** a seção que este doc chama de «Linha do Tempo» aparece ao
> usuário como **Janelas** (EN *Windows*, com `trc("section", "Windows")`). Só muda o texto visível: `timeline_items()`,
> `TIMELINE_BOX`, ids, classes e arquivos `timeline` continuam iguais (contrato). A frente 04 não tem string visível
> com o nome da seção (MEDIDO 09:3x por grep em `win_app/` e `core/`); a troca na UI é da 02/03 e os catálogos da 05.

## Medido na investigação
- PC não tem screenshot: `win_app/capture_win.py` é captura de **input** (hooks), não de tela. MEDIDO.
- Mac: `mac_app/capture_mac.py` (modos Área/Janela/Tela/Ler texto, Vision OCR, fixar, salvar na Mesa)
  e `mac_app/annotate_mac.py` (8 ferramentas, 10 cores, 3 larguras, **só desfazer**, sem histórico). MEDIDO.
- PC: Python 3.14 + PySide6 6.12 no `win_app/.venv`; sem `winrt`. Nenhum `EnumWindows`/`RegisterHotKey` em `win_app`. MEDIDO.

## Feito (commits nesta branch)
1. `core/capture_history.py` — pasta `~/Pictures/Capturas/WindowsOS/AAAA-MM-DD/` + `indice.json` atômico;
   remover = mover para `_desligado/AAAA-MM-DD/` com nota `religar`; `restore()`; índice quebrado → `.corrompido` + reconstrução;
   `timeline_items()` = **contrato do provider** para a Linha do tempo (frente Alt-Tab):
   `{id, source:"capture", kind, machine, band:"today"|"yesterday"|ISO, time "HH:MM", width, height, title, has_text, text_preview≤120, pinned}`;
   sem caminho absoluto; arquivo via `path_of(id)` / `thumb_of(id)`.
2. `core/annotation.py` — `Drawing` com desfazer/refazer, geometria igual à do Mac (origem no topo).
   Paleta: nasceu SINAL (8 cores, 9365d0a); desde a direção t73u (22/11) é a do Mac, cores padrão do
   sistema (10, vermelho primeiro), `PALETTE_KEYS` para a UI mapear à cor do sistema. Texto: Segoe UI Variable.
3. `win_app/screenshot_paint.py` (a36b4f9) — pintura e recorte em QPainter, testados em QImage offscreen.
4. `win_app/window_list_win.py` (39c7afa) — janelas do modo Janela (EnumWindows + DWM), só leitura.
5. `win_app/ocr_win.py` (1f6a559) — Ler texto pelo Windows.Media.Ocr via PowerShell.
   MEDIDO 22/11: lê "CAPTURA 2026 TESTE" sintético; idioma sem pacote → `no_engine`.
   Armadilha MEDIDA: offscreen no Windows tem 0 fontes; teste carrega `arial.ttf` do sistema.
6. `win_app/screenshot_session.py` — modelo da captura sem UI: `freeze()` (só por ação do usuário),
   `Session` com Área/Janela/Tela/Texto, mover seleção, conta-gotas, `image()`, `copy()`, `save(history)`,
   `save_as(path)`, `pin()` (imagem + posição/tamanho em pontos para janela sem moldura no topo), `read_text()`.
   MEDIDO 22/11: 18 testes em quadros sintéticos (2 telas, 100 % e 150 %); mutação "ignorar ratio" → 2 falhas.

## Limitações reais (multi-monitor / OCR)
- Seleção vive numa tela só; Área não atravessa telas (recorta na borda da tela onde começou). Desenho.
- Janela que atravessa duas telas é cortada na tela que contém o centro dela (DPI misto: uma escala só).
- Retângulo físico das telas vem de `EnumDisplayMonitors`/`GetMonitorInfoW` casado pelo nome `\\.\DISPLAYn`
  do `QScreen.name()`. SUPOSIÇÃO não medida em 2 monitores reais (este PC: só o primário testado);
  sem casamento, usa a origem lógica do Qt + tamanho capturado (correto em 1 tela / mesma escala).
- `QScreen.grabWindow(0)` não captura conteúdo protegido por DRM (fica preto) — HERDADO, não remedido.
- Histórico com várias instâncias (captura + Linha do tempo): cada leitura/alteração recarrega o índice se o
  disco mudou (mtime+tamanho); duas gravações no mesmo instante não têm trava, vence a última. Falha de leitura
  (antivírus/Syncthing) sobe como OSError e o índice fica onde está. Pendente da revisão: `restore` de um id
  desligado duas vezes deixa o 2º PNG `(2)` em `_desligado` (nada se perde, não volta sozinho).
- OCR: só idiomas com pacote OCR instalado no Windows (`no_engine` sem ele); acima de 10000 px reduz;
  colunas/tabelas não são reconstruídas. Sem fallback, sem rede.

## Próximo (ordem)
3. FEITO (c7e6755, alinhamento ae75d40) na direção 22/11 04:49 (visual do Mac nos dois, sem Fluent/SINAL):
   `win_app/screenshot_win.py`. Ver "Casca visual" abaixo.
4. Janela: `EnumWindows` + `DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)` via ctypes, recorte do quadro congelado (sem PrintWindow).
5. Ações: Copiar (`QClipboard.setImage`), Salvar (histórico + "Salvar como"), Fixar (janela sem moldura, sempre no topo), OK/Esc/Enter/Ctrl+Z/Ctrl+Y.
6. OCR: `win_app/ocr_win.py` chamando Windows.Media.Ocr pelo `powershell.exe` (WinRT, sem instalar nada), texto por stdout.
   Limitação a documentar: precisa do pacote de idioma OCR instalado no Windows; sem ele → mensagem, sem fallback.
7. Atalho Ctrl+Shift+2: integrar ao gatilho existente só por contrato (não mexer em hooks de input nesta frente).
   FEITO (5da8dbf) como contrato em `win_app/capture_keys_win.py`, NÃO ligado ao hook:
   - `CaptureHotkey(texto).handle(is_down, vk, held, autorepeat, injected, redirecting, receiving)` →
     `"fire"` / `"swallow"` / `None`, igual a `mac_app/capture_hotkey.py` (VK Win32, modificadores exatos
     `ctrl/alt/shift/win`). Quem integrar: chamar no hook de baixo nível, e no `"fire"` só agendar a
     abertura na thread da UI (nunca abrir dentro do callback). Configuração: `capture_hotkey` da máquina.
   - Conflito: `ctrl+shift+2` já é aceito como `jump_key` de par (core/ways.py `check_jump_key`).
     `clashes(capture, jump_keys)` lista os iguais; a tela de configuração deve recusar um dos dois.
   - Dentro da captura: `editor_action(tecla, ctrl, shift, alt, typing, has_selection)` → `close` (Esc, sem
     salvar), `copy_close` (Enter, Ctrl+C), `save` (Ctrl+S), `undo` (Ctrl+Z), `redo` (Ctrl+Y, Ctrl+Shift+Z);
     digitando texto só Esc é da captura. `Session.perform(ação)` executa e diz se as telas fecham.
   - Alças da seleção: `Session.part_at(ponto)` + `Session.adjust(antes, parte, origem, ponto)` (como Mac).
8. Multi-monitor/DPI misto: documentar o medido (grab por tela, escala por `devicePixelRatio`).

## Casca visual (contrato para a frente 02)

Abertura, só na thread Qt e só por ação do usuário (atalho global ou botão); nunca dentro do callback do hook:

```python
from screenshot_win import open_capture
from core.capture_history import CaptureHistory, default_root

controller = open_capture(history=CaptureHistory(default_root()), mode="area")  # "area" | "window" | "screen" | "text"
controller.finished.connect(on_done)  # on_done(result): "copied" | "saved" | "pinned" | "closed"
```

- Fora da thread Qt: `RuntimeError` (o hook agenda com `QTimer.singleShot(0, ...)` ou sinal enfileirado).
  Modo fora da lista: `ValueError`.
- `open_capture` congela todas as telas no instante da chamada (`screenshot_session.freeze`) e lista as janelas
  (`window_list_win.windows`, sem a própria). Testes passam `frames`/`windows` sintéticos e `show=False`.
- Opcionais: `clipboard` (padrão: o do Qt), `dark` (padrão: o do sistema), `accent` (padrão: `QPalette.Accent`
  do Windows), `recognise` (padrão: `ocr_win`; o OCR roda fora da thread Qt).
- Com uma captura já aberta, `open_capture` devolve a mesma (traz para frente, não congela de novo).
- `controller.close()` fecha sem salvar (= Esc). `finished` dispara uma vez; as telas fecham sozinhas.
- Teclas dentro da captura: as de `capture_keys_win.editor_action` (Esc, Enter, Ctrl+C/S/Z/Y, Ctrl+Shift+Z).
- Teclado e leitor de tela nos botões pintados (HUD, Marcação, paleta): Tab / Shift+Tab percorrem os botões
  ativos (desativados pulados), com anel de 2 px na cor de destaque; Espaço ou Enter aperta o botão em foco
  (Enter só copia quando nenhum botão está em foco). Clique devolve o teclado à tela. O nome acessível da
  janela vira "Captura: <botão>" (dica traduzida) e o Qt avisa o leitor de tela (`NameChanged` + `Focus`).
  Sem Tab, nada muda na tela (render idêntico ao anterior).

Medidas (gerador aprovado `gen/winmac.py capture()` + SPEC "Alinhamento 22/11 05:05"), a 1x:
HUD 54 px, raio 16, 34 px acima da borda inferior, centrado na tela; Marcação 40 px, raio 20, centrada na
seleção e 16 px acima dela (abaixo da etiqueta, ou dentro, se não couber); etiqueta L×A 20 px, rente à borda
direita da seleção, 8 px abaixo. Testes: `win_app/tests/test_screenshot_win.py`
(`test_alignment_geometry_follows_the_spec`, `test_alignment_measured_on_the_window_pixels`).

## GlassButton do PC (SPEC "Botões de vidro padronizados", 22/11 06:25)

Um componente só, para a captura e para as janelas do app (frente 02 pode reusar sem copiar):

- `win_app/glass_tokens.py`: geometria (28/14/14, 13 px peso 500, 8 entre botões, keycap 22, rodapé 52 com
  borda direita = cartão − 12) e TODAS as cores (claro/escuro, primário, só-texto, sólido, alto contraste).
  Nenhuma cor do botão fora dele (teste `test_no_colour_outside_the_tokens`, com controle positivo).
- `win_app/glass_button.py`:
  - `GlassButton(text, variant="primary"|"secondary"|"text", parent, material=None, dark=None, accent=None,
    trailing="")`: QAbstractButton, `sizeHint` = conteúdo (nunca largura fixa), nome acessível = texto, anel
    de foco só com Tab. O anel fica 1+3 px fora do botão: o layout do pai precisa de 4 px de folga.
  - `paint_glass_button(painter, rect, label, variant, dark, accent, hover, pressed, focus, enabled,
    material, backdrop, trailing, ...)`, `paint_keycap(...)`, `footer_buttons(card, larguras)`.
  - `system_material()`: "contrast" (SPI_GETHIGHCONTRAST), "solid" (EnableTransparency = 0), senão "glass".
  - Azul nativo (nota do dono 22/11 06:48): primário claro #0071e3→#0062c6, escuro #0a6ce0→#0959c4; link/só-texto
    #0062cc (sobre #f5f5f7) e #4da3ff (sobre #232323); foco/marcas systemBlue #007AFF/#0A84FF. `system_accent()`
    devolve o destaque do Windows só se for azul (`is_blue`: matiz HSL 200–230°, saturação ≥ 50%), senão `None`
    e valem os tokens. `mark_colour(accent, dark)` dá a cor de seleção/ferramenta ativa/foco. A 02 deve passar
    `accent=None` (ou o do sistema) e nunca um roxo fixo.
    Só leitura de registro e SystemParametersInfo.
  - `primary_colours(accent, dark)` / `text_only_colour(...)`: destaque do sistema escurecido/clareado até AA.
- Peso 500: a Segoe UI Variable não tem instância Medium; `button_font()` usa o eixo `wght` = 500
  (`QFont.setVariableAxis`, Qt 6.7+). Sem o eixo, 500 cai para 400 (MEDIDO 22/11: massa de tinta 284/329/369
  para 400/500/600).
- Na captura: Capturar (HUD) e OK (Marcação) são primários; Opções é só-texto com chevron.

## Miniaturas reais do PC (SPEC "Miniaturas com conteúdo real", 22/11 06:25)

`win_app/window_thumbs_win.py`, só leitura, só no computador local (para a Linha do Tempo da frente 02/03):

- `window_thumb(hwnd, box=(360, 225), ratio=escala_do_monitor, title="", wgc=None) -> Thumb`: quadro estático da
  janela por Windows.Graphics.Capture (`wgc_win.capture`, primeiro) ou `PrintWindow(PW_RENDERFULLCONTENT)` (último
  recurso; `wgc=False` força). `Thumb.source` diz qual: `"wgc"` ou `"printwindow"`. Recortado na área cliente (caption vazia e bordas invisíveis saem; janela
  que desenha na caption mantém), cover ancorado no topo, reduzido com filtro suave a partir da escala do
  monitor (nunca ampliado; `devicePixelRatio` já posto). Chamar na thread Qt, ao abrir a Linha do Tempo e a
  cada 2 s com ela aberta; nada em segundo plano.
- `Thumb.status`: `OK` (imagem em `.image`), `PROTECTED` (a janela pediu `SetWindowDisplayAffinity`; não é lida)
  ou `FAILED` (minimizada, sumiu, elevada vista sem elevação, PrintWindow recusou = DIB todo preto).
  `Thumb.warning` = `PROTECTED_TEXT` (fonte N_ "Window protected by Windows. Its content cannot be captured.", pt-BR "Janela protegida pelo Windows. O conteúdo não pode ser capturado.")
  para tudo que não é OK: o cartão mostra ícone + nome + aviso. Nunca elevar, nunca contornar.
- `DwmLiveThumbnail(dest_hwnd, source_hwnd)`: miniatura ao vivo composta pelo DWM numa janela de primeiro nível
  nossa; `.place((l, t, r, b))` (área cliente só, cover no topo), `.source_size()`, `.close()`.
- `history_thumb(caminho_png, box=(184, 115), ratio)`: miniatura da captura salva a partir do PNG real do
  histórico (não do `.thumb.png` de 320 px, que ampliaria em 2x), em cache por caminho + tamanho + mtime.
- Windows.Graphics.Capture: `win_app/wgc_win.py`, ctypes puro (sem projeção WinRT): D3D11CreateDevice →
  CreateDirect3D11DeviceFromDXGIDevice, `IGraphicsCaptureItemInterop::CreateForWindow`, frame pool free-threaded
  (B8G8R8A8, 1 buffer), 1º quadro copiado para textura staging e lido uma vez; tudo fechado em seguida. Cobre o
  quadro visível (`DWMWA_EXTENDED_FRAME_BOUNDS`). Cursor fora (`IsCursorCaptureEnabled = false`). A borda amarela
  é o indicador do sistema: o app só *pede* `IsBorderRequired = false` pela API pública; se o Windows recusar, a
  borda aparece. Janela com affinity nunca chega aqui (PROTECTED antes). `WGC = wgc_win.AVAILABLE`.
- Testes: `win_app/tests/test_window_thumbs_win.py` com `tests/thumb_window_fixture.py` (janela fictícia em
  processo próprio, conteúdo conhecido azul/vermelho/verde/amarelo, sem dado pessoal). A janela aparece ~1 s
  em (60, 60) sem roubar o foco.
