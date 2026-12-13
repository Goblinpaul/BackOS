# Glossário fixo — catálogos `locales/<code>.po`

Regra geral: nomes próprios e de protocolo não se traduzem: **WindowsOS**, **PC**, **Mac**, **Windows**, **macOS**,
Wi-Fi, Bluetooth, OCR, PIN, IP, TCP, PNG/JPG, nomes de teclas (Ctrl, Alt, Shift, Cmd, Option, Esc).
**Beamer** só permanece em texto de protocolo/compatibilidade ("um Beamer anterior à versão 4"); o nome de produto na UI é WindowsOS
(a troca nos literais `tr()` do código é feita à parte, ver `docs/redesign/SPEC-VISUAL.md` §7).
Campos `{nome}`, `{n}`: idênticos ao original, podem mudar de posição. Formal-neutro (pt: sem "tu"; fr: vous; de: Sie; ru: вы).

| Conceito (en) | pt-BR | es | fr | de | it | ja | zh | ko | ru |
|---|---|---|---|---|---|---|---|---|---|
| crossing (travessia do cursor entre máquinas) | travessia | cruce | passage | Übergang | passaggio | 切り替え | 切换 | 전환 | переход |
| Windows (seção ⌥Tab / Alt+Tab, ex-"timeline"; msgctxt "section", nunca o SO) | Janelas | Ventanas | Fenêtres | Fenster | Finestre | ウィンドウ | 窗口 | 창 | Окна |
| Open (filtro da seção Janelas; msgctxt "filter") | Abertas | Abiertas | Ouvertes | Geöffnet | Aperte | 開いている | 已打开 | 열린 창 | Открытые |
| capture | captura | captura | capture | Aufnahme | acquisizione | キャプチャ | 截图 | 캡처 | снимок |
| machine | máquina | equipo | machine | Rechner | computer | マシン | 设备 | 컴퓨터 | компьютер |
| pair / paired | parear / pareado | emparejar | associer | koppeln | associare | ペアリング | 配对 | 페어링 | сопряжение |
| clipboard | área de transferência | portapapeles | presse-papiers | Zwischenablage | appunti | クリップボード | 剪贴板 | 클립보드 | буфер обмена |
| profile | perfil | perfil | profil | Profil | profilo | プロファイル | 配置文件 | 프로필 | профиль |
| annotate | anotar | anotar | annoter | markieren | annotare | 注釈 | 标注 | 주석 | пометки |
| layout (disposição das telas) | disposição | disposición | disposition | Anordnung | disposizione | 配置 | 布局 | 배치 | расположение |

Plurais: ja/zh/ko 1 forma; ru 3 formas; es/de/it 2 (n != 1); fr 2 (n > 1); pt 2 (n != 1). Hoje o catálogo-fonte não usa `trn`.
CJK: fonte de fallback (Noto Sans JP/SC/KR no PC; sistema no Mac).
