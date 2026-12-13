# PC UI "nativo" — contrato (frente 02, 22/11/2026)

Direção: SPEC-NATIVO.md, decisão 22/11 04:49 (Windows espelha o Mac aprovado). SINAL arquivado em
`win_app/_desligado/sinal/` e `docs/redesign/_desligado/sinal/` (religar: ver LEIA.txt lá).

## Pacote `win_app/nativo/` (UI velha `pages_win.py`/`kvm_bridge_win.py` intacta; troca de entrada pendente)
- `tokens.py` — números e cores dos mockups win-* (gen/winmac.py): sidebar 232, toolbar 52, linha ≥40, switch 32×18,
  grupo raio 12, controles 24 px. `palette(dark, accent)`; `accessible_accent` escurece o accent do usuário até 3:1 com branco.
- `style.py` — Segoe UI Variable + Segoe Fluent Icons carregadas de `%WINDIR%\Fonts` (nunca empacotadas); tema Sistema/Claro/Escuro
  (registro AppsUseLightTheme), accent do Windows (HKCU\...\DWM AccentColor), legenda DWM.
- `widgets.py` — Tile, SidebarItem, SearchField, Switch, Button, PopupButton (menu com check), Keycaps, Row, Group, section.
- `settings_window.py` — `NativeSettingsWindow(link, theme, language, accent)`: 8 páginas (sem Permissões), voltar/avançar
  (Alt+←/→), Ctrl+F busca, tema e idioma ao vivo (`core.i18n.install` + rebuild; lista = Automático + `i18n.LANGUAGES`).
- `search.py` — todas as palavras, qualquer ordem, sem acento/caixa (sidebar; Linha do Tempo vai usar a mesma).
- `windows_pc.py` — janelas do PC (Win32, só leitura) para a Linha do Tempo.

## Pendente (medido 22/11)
- Linha do Tempo (Mission Control + Fotos), HUD de captura/Marcação (casca da frente 04), bandeja, troca de entrada do app.
- Strings novas sem tradução (frente 05); extrator de i18n precisa varrer `win_app/nativo/`.

## Teste e prints
- `cd win_app; QT_QPA_PLATFORM=offscreen PYTHONPATH="<wt>/win_app;<wt>/win_app/tests;<wt>" .venv/Scripts/python.exe -m unittest test_nativo_ui test_nativo_windows_pc`
- `QT_QPA_PLATFORM=offscreen PYTHONPATH="<wt>/win_app;<wt>" win_app/.venv/Scripts/python.exe tools/nativo_shots_win.py <saida>`
