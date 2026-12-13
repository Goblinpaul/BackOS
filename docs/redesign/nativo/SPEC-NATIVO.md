# WindowsOS — Spec visual "Nativo" (t73u) · v0.1 · 2026-11-22 BRT
Status: AGUARDANDO APROVAÇÃO do dono. As frentes 02 (UI PC) e 03 (UI Mac) continuam paradas até lá.
Ponto de partida: o layout simples anterior (barra lateral + página de ajustes). Nenhuma identidade própria de cor; quem manda é o sistema.

## Princípio
Parecer app da Apple no Mac e app do Windows 11 no PC. Sem cor custom forte, sem fonte própria, sem raio/sombra própria.
Toda cor, fonte e acento vem do sistema. O único "branding" é o nome WindowsOS e o ícone do app.


## Nome da seção: Janelas (decisão do dono 22/11 09:20)
- "Linha do Tempo" passa a se chamar **Janelas** (⌥Tab no Mac, Alt+Tab no PC). Muda só o nome: a funcionalidade, o layout em tela cheia e os atalhos continuam iguais.
- No filtro do topo, "Tudo · Janelas · Capturas" vira **"Tudo · Abertas · Capturas"**, para o nome da seção não se repetir no filtro.
- A tela mostra o título "Janelas" com o keycap ⌥ Tab (Alt Tab no PC) à esquerda, no x da grade (borda esquerda da grade de 1144 px), na altura da barra do topo (32 px).
- i18n: no código, use `trc("section", "Windows")` (contexto "section"), porque "Windows" sozinho colide com o nome do sistema. Os textos ficam assim: pt Janelas, en Windows, es Ventanas, fr Fenêtres, de Fenster, it Finestre, ja ウィンドウ, zh 窗口, ko 창, ru Окна. O botão "Open Timeline" vira "Show Windows" (pt "Mostrar Janelas"), e o item da bandeja "Timeline…" vira "Windows…" (pt "Janelas…").

## Mac (Apple HIG, estilo Ajustes do Sistema do macOS 26/27)
- Janela: NSSplitViewController (sidebar + detalhe), toolbar unificada, título da página na toolbar, botões voltar/avançar.
- Sidebar: campo Buscar, linha de status no topo (ícone do app + "Ligado ao Meu PC", como a linha da Conta Apple),
  itens com SF Symbol branco em quadrado colorido de 20 pt (cores do sistema: systemBlue, systemIndigo, systemGreen, systemOrange, systemGray).
  Itens: Visão Geral · Janelas · Captura · Travessia · Teclado · Área de Transferência | Permissões · Aparência e Idioma · Conexão.
- Conteúdo: formulário agrupado (SwiftUI Form .grouped / NSGridView em caixas arredondadas), cabeçalhos de seção em negrito,
  controles nativos: NSSwitch (mini), NSPopUpButton, botões "Renomear…", "Parear por Perto…" com reticências.
- Fonte: SF (system font). Cores: labelColor/secondaryLabelColor, controlAccentColor do usuário (inclusive Multicolor), NSVisualEffectView na sidebar.
- Claro/escuro: automático pelo NSAppearance; o app permite Sistema/Claro/Escuro (força NSApp.appearance).
- Janelas (⌥Tab): sobreposição em tela cheia estilo Mission Control: mesa desfocada e escurecida; janelas abertas (Mac + PC, PC com selo "Meu PC")
  sem moldura, sombra e nome do app embaixo; seleção com contorno na cor de destaque. Embaixo, faixa de vidro "Capturas" estilo Fotos (Hoje/Ontem), seleção com check azul.
  Controle segmentado Tudo/Janelas/Capturas + busca. Teclas: Tab, Return, Espaço (Visualização Rápida), ⌘C, ⌘⌫ (mover para _desligado), esc.
- Captura: barra HUD igual à do ⇧⌘5 (Tela inteira, Janela, Seleção, Texto, Opções, Capturar) + barra de Marcação estilo Pré-Visualização
  (caneta, retângulo, elipse, linha, seta, texto, pixelar, conta-gotas, cor, desfazer/refazer, copiar, fixar, salvar, OK). Anotação em systemRed por padrão.

## Windows (Windows 11, Fluent/WinUI, estilo Configurações)
- Janela: backdrop Mica (Mica Alt na barra de título), barra de título com voltar + ícone + "WindowsOS", botões de legenda padrão.
- NavigationView à esquerda (modo Left, 300 px): cartão do dispositivo no topo ("Meu PC · Conectado ao Meu Mac"), itens com ícones Segoe Fluent Icons,
  item selecionado com o indicador na cor de destaque. Mesmos itens do Mac (sem Permissões).
- Página: título 28 px Segoe UI Variable Display Semibold; cartões de configuração (SettingsCard/Expander do Community Toolkit): ícone, título, descrição, controle à direita.
  Controles: ToggleSwitch, ComboBox, Button / AccentButton, RadioButtons com miniaturas de tema.
- Fonte: Segoe UI Variable. Cor de destaque: a do Windows (UISettings.GetColorValue Accent / AccentLight2 no escuro, AccentDark1 no claro). Mockups usam o roxo real deste PC. [SUBSTITUÍDO em 22/11 06:48: o destaque é o azul nativo nos dois sistemas; ver Botões de vidro]
- Claro/escuro: segue o sistema (RequestedTheme Default); opção Usar configuração do sistema/Claro/Escuro.
- Janelas (Alt+Tab do WindowsOS): painel Acrylic igual ao Alt+Tab do Windows 11: cartões de janela com ícone, título e X; seleção com contorno branco/preto;
  janelas do Mac com selo "Meu Mac"; linha "Capturas · Hoje" estilo Fotos/Ferramenta de Captura; SelectorBar Tudo/Janelas/Capturas + AutoSuggestBox.
- Captura: barra superior igual à Ferramenta de Captura (Retângulo, Janela, Tela inteira, Forma livre, Texto, fechar) + barra de anotação
  (caneta, marca-texto, borracha, retângulo, elipse, seta, texto, pixelar, conta-gotas, cor, desfazer/refazer, copiar, fixar, salvar, Concluído).

## Os dois
- Aparência e Idioma: tema Sistema/Claro/Escuro + seletor "Idioma do app" com Automático + pt-BR, en, es, fr, de, it, ja, zh-CN, ko, ru
  (nomes no próprio idioma), troca na hora. Formato de data/hora: igual ao sistema.
- Termos: Janelas, Captura, Travessia, Área de Transferência; ações destrutivas = "Mover para _desligado" (nunca apagar).
- Acessibilidade: tudo vem de controles nativos (VoiceOver/Narrador, Contraste Alto, tamanho de texto do sistema).

## O que NÃO entra
Paleta própria, laranja/ciano, Archivo/JetBrains/Hanken/B612, bordas grossas, sombras chapadas, abas no topo, letras maiúsculas decorativas.

## Mockups (png/)
mac-{overview,timeline,captura,aparencia}-{light,dark}.png  — renderizados no Mac (Chrome headless, fonte SF real, SF Symbols reais exportados do sistema).
win-{overview,timeline,captura,aparencia}-{light,dark}.png  — renderizados no PC (Edge headless, Segoe UI Variable e Segoe Fluent Icons reais, papéis de parede do Windows).
Fonte dos mockups: mockups/*.html + gen/{mac,win,common}.py. Referências reais (dados pessoais borrados): ref/.

## Decisão 22/11 04:49: Windows espelha o Mac

**APROVADO pelo dono:** o visual do Mac (Ajustes do Sistema, SF, Janelas estilo Mission Control, HUD ⇧⌘5 + Marcação).
**Substitui a seção Windows acima:** o Windows NÃO seguirá Windows 11 Settings/Mica/NavigationView. O Windows espelha a aparência aprovada do Mac:
- Mesma sidebar compacta (232 px), mesmos cartões agrupados, hierarquia, linhas de 40 px, switches de 32×18 px, popups, espaçamentos e barra de ferramentas.
- Mesma tela Janelas (janelas estilo Mission Control + faixa de capturas estilo Fotos), mesmos filtros e fluxo de teclado.
- Mesma barra HUD de captura + Marcação, com os modos e ferramentas da versão Mac.
- **Adaptações estritamente de plataforma:** fonte Segoe UI Variable no Windows em vez de SF; Segoe Fluent Icons instalados no Windows como equivalentes (não distribuir SF Symbols nem SF no Windows); botões min/max/fechar de Windows; Alt/Enter/Ctrl/Del no lugar de Option/Return/Command; cor de destaque do próprio sistema; macOS Permissões omitido no PC.
- Não empacotar fontes/ícones proprietários do outro sistema: carregar a fonte e a fonte de ícones já presentes no OS. Se faltar equivalente, SVG próprio/licença MIT com atribuição, sem converter SF Symbols para distribuição Windows.
- Os mockups win-* foram refeitos do mesmo gerador/base de layout do Mac (gen/winmac.py derivado de mac.py) e renderizados no PC com Segoe UI Variable/Segoe Fluent Icons reais. Os antigos Fluent estão em png/_desligado/20261122-0449/.
- Claro/Escuro/Sistema e Automático + 10 idiomas continuam obrigatórios e funcionais.

**Execução aprovada:** religar 01-spec, 02-pc-ui (layout Mac no Windows) e 03-mac-ui (visual Mac aprovado), reabrir 04-captura-win para a casca no padrão Mac e correção do aceite 12bc86d; 03 deve corrigir a busca multi-palavra detectada em 5813ea3. Integrar branches em redesign-v1.1, sem squash/amend/rebase/reescrever história, rodar bateria completa e teste Mac preservando builds 203/200. Não instalar no PC, não mergear main, não publicar.

## Alinhamento (pedido 22/11 05:05)

O visual de Mac e Windows está aprovado. Esta seção só fixa o alinhamento. Os valores em px valem para os dois sistemas, a 1x (pt no Mac, px efetivo/DIP no Windows). Medição: `gen/measure.js` + `gen/audit.py` (DOM do mockup) e, no app real, a captura de tela comparada ao mockup.

### Grade
- Base de 8 px. Meio-passo de 4 px só para ajustes internos (ícone↔texto, rótulo↔subtítulo).
- Nenhuma margem, padding ou espaço entre blocos fora de múltiplos de 4. Os de layout (margens, colunas, gaps de grade) em múltiplos de 8.

### Janela de ajustes (Visão Geral, Aparência, demais telas)
| Regra | Valor |
|---|---|
| Barra lateral | 232 px de largura, padding lateral 8 px |
| Item da barra lateral | 32 px de altura, padding 0 8 px, raio 8, ícone 20×20, gap ícone→texto 8 px |
| Coluna de ícones da lateral | centro do ícone em x=26 da borda da lateral para busca, ícone do app (36×36) e itens. Busca: ícone dentro de caixa de 20 px |
| Espaço entre grupos da lateral | 16 px |
| Conteúdo | margem 24 px à esquerda e à direita (igual dos dois lados) |
| Barra de ferramentas | 52 px de altura, padding 0 24 px: a borda esquerda da cápsula voltar/avançar fica na mesma coluna x dos cartões. O título fica 16 px à direita da cápsula |
| Windows: botões da janela | encostados na borda direita/superior (compensam os 24 px de padding) |
| Título de seção | x = borda do cartão + 12 px (mesma coluna do texto das linhas), line-height 16, 16 px acima e 8 px abaixo |
| Cartão (grupo) | raio 12, 8 px entre cartões |
| Linha de 1 linha de texto | 40 px de altura |
| Linha com rótulo + subtítulo | 52 px de altura |
| Linha com controle alto (seletor de aparência, cabeçalho do app) | alinhada ao topo, padding 12 px (cabeçalho 16 px), altura total múltipla de 4 (Aparência = 92 px) |
| Rótulo, valor e controle | centralizados verticalmente na linha (tolerância ±1 px). Exceção: linhas alinhadas ao topo, onde o rótulo encosta no topo do controle |
| Ícone na linha | centralizado na vertical; gap 8 px até o texto |
| Botões de ação abaixo de um cartão | à direita, alinhados à borda direita do cartão, gap 8 px |

### Janelas (tela cheia)
| Regra | Valor |
|---|---|
| Miniaturas de janela | todas do mesmo tamanho, 360×225 (16:10), grade de 3 colunas, gap 32 px na horizontal e 24 px na vertical, grade centralizada (largura 1144 px a 1440) |
| Rótulo da miniatura | centralizado sob ela, 8 px abaixo |
| Cabeçalho "Janelas abertas" | mesmo x da 1ª miniatura (borda esquerda da grade) |
| Painel de capturas | centralizado, largura = grade + 2×16 (1176 px), padding 16 px: as miniaturas de captura começam no mesmo x da grade de janelas e sobram 16 px iguais à esquerda e à direita |
| Miniaturas de captura | 6 × 184×115, gap 8 px, preenchem a largura |
| Barra do topo (filtros + busca), barra de atalhos e HUD | centralizadas na tela (translateX(-50%)), tolerância 0 px |

### Captura
| Regra | Valor |
|---|---|
| Barra de Marcação | centralizada no centro horizontal da seleção, 16 px acima dela |
| Etiqueta de tamanho (L×A) | borda direita rente à borda direita da seleção, 8 px abaixo |
| HUD de instrução | centralizado na tela |

### O que a auditoria encontrou (mockups de 04:52, Mac e Windows iguais)
1. Margem do conteúdo de 22 px (fora da grade).
2. A cápsula voltar/avançar estava 10 px à esquerda da coluna dos cartões.
3. Os títulos de seção estavam em +4 px, e o texto das linhas em +12.
4. Linhas de 2 linhas com 51 px (Mac) / 45 px (Win), fora da grade de 4.
5. Linha da Aparência com 91 px.
6. Coluna de ícones da lateral desalinhada: itens em 26, busca em 24, ícone do app em 35.
7. Janelas com miniaturas em 2 tamanhos (372×236 e 330×236) e grade não uniforme.
8. Cabeçalho "Janelas abertas" em x=46, mas a 1ª miniatura em x=149.
9. Faixa de capturas com 18 px sobrando à esquerda e 264 px à direita.
10. Barra de Marcação 25 px fora do centro da seleção.
11. Etiqueta de tamanho 30 px para dentro da borda direita da seleção.

Já estavam certos: HUD e barra do topo centralizados.

### Critério de aceite (todas as frentes de UI)
- Tirar uma captura de tela do app real (Windows: PNG da janela; Mac: `screencapture -l <janela>`) de cada tela que a frente mexeu, nos temas Claro e Escuro, e comparar com o mockup correspondente (`win-*` / `mac-*`).
- Conferir e registrar no `outcome.md` os valores medidos na captura, em px:
  - margem do conteúdo (24/24);
  - x da cápsula = x dos cartões;
  - título de seção = texto das linhas (+12);
  - altura das linhas (40/52);
  - centro vertical rótulo/controle (±1);
  - coluna de ícones da lateral (centro x igual para todos);
  - em Janelas: miniaturas iguais, cabeçalho no x da grade, sobra igual dos dois lados no painel de capturas, barras e HUD centralizados;
  - na Captura: Marcação centralizada na seleção e etiqueta rente à direita.
- Tolerância de ±1 px (a 1x).
- Divergência acima da tolerância = não aceito. Corrigir ou registrar em `outcome.md` como pendência, com o motivo.
- Guardar as capturas fora do repositório (podem ter dados pessoais), na pasta de status da frente.

## Botões de vidro padronizados (pedido 22/11 06:25)

Origem: o dono apontou, num print do app real do PC, os botões "Digitar Código…" e "Parear por Perto…". Eram cinza, achatados e soltos fora do cartão, e "Renomear…" e os chips Alt/Tab tinham estilos diferentes. Pedido: "botões padronizados… mais bonitos, glassified". Há um componente único, `GlassButton`, para os dois sistemas e para todas as telas. A referência é o Liquid Glass do macOS 26/iOS 26. Mockups: `png/{mac,win}-botoes-{light,dark}.png` (folha do componente) e as telas `overview`, `captura` e `timeline` atualizadas.

### Geometria (igual em todas as variantes; 1x, pt no Mac, DIP no Windows)
| Item | Valor |
|---|---|
| Altura | 28 px (tolerância 0) |
| Padding horizontal | 14 px dos dois lados; com ícone, o ícone tem 16 px e fica a 6 px do texto |
| Raio | 14 px (cápsula) |
| Fonte | 13 px, peso 500 (SF Pro Text Medium / Segoe UI Variable Text peso 500), line-height 16 |
| Largura mínima | a do conteúdo; nunca largura fixa (os textos crescem até 40% em de/fr/ru) |
| Espaço entre botões vizinhos | 8 px |
| Keycap (atalhos) | 22 px de altura, largura mínima 24, padding 0 7, raio 6, 12 px peso 500, 4 px entre keycaps |
| Popup (menu de escolha) | o mesmo material e a mesma altura de 28/raio 14, com a cápsula da seta de 18 px |
| Barra voltar/avançar | o mesmo material, mantém 34 px (tamanho de barra de ferramentas) |

### Material de vidro
| Camada | Claro | Escuro |
|---|---|---|
| Fundo secundário | gradiente vertical branco 80%→56% | branco 16%→7% sobre rgba(44,44,48,.62) |
| Blur do que está atrás | 16 px, saturação 180% | 16 px, saturação 180% |
| Realce especular (borda de cima, interno) | 1 px, branco 100% | 1 px, branco 26% |
| Borda interna clara | 0,5 px, branco 55% | 0,5 px, branco 10% |
| Contorno externo | 0,5 px, preto 13% | 0,5 px, preto 60% |
| Sombra | 0 1 2 preto 8% + 0 4 12 preto 6% | 0 2 8 preto 35% |
| Primário | gradiente destaque→destaque escuro, texto branco, realce 1 px branco 38%, borda interna 0,5 px branco 22%, sombra 0 4 12 no tom do destaque | idem |
| Só-texto | sem fundo e sem sombra, texto na cor do destaque legível | idem |

Cores (decisão do dono, 22/11 06:48: "preferi os botões azuis"). O destaque é o **azul nativo nos dois sistemas**: systemBlue do macOS, #007AFF no claro e #0A84FF no escuro. O PC usa o mesmo azul, nada de roxo.
- O destaque do sistema só é seguido se for azul: matiz de 200° a 230° e saturação ≥ 50% (NSColor.controlAccentColor no Mac; UISettings Accent no PC). Em qualquer outro caso (roxo, rosa, verde, grafite, Multicolor fora do azul), fica o azul padrão.
- O vidro continua; o primário é vidro tingido de azul (gradiente, realce especular e borda interna clara).

Contraste AA do texto, MEDIDO com a fórmula WCAG em 22/11 06:50:

| Uso | Cor | Contraste |
|---|---|---|
| systemBlue puro com texto branco | #007AFF / #0A84FF | 4,02:1 / 3,65:1. NÃO passa, por isso não é o fundo do primário |
| Primário claro, texto branco | gradiente #0071e3 → #0062c6 | 4,70:1 no topo, 5,89:1 embaixo |
| Primário escuro, texto branco | gradiente #0a6ce0 → #0959c4 | 4,96:1 no topo, 6,49:1 embaixo |
| Só-texto (link) claro | #0062cc | 5,80:1 sobre #ffffff, 5,33:1 sobre o cartão #f5f5f7 |
| Só-texto (link) escuro | #4da3ff | 6,49:1 sobre #1c1c1c, 5,99:1 sobre o cartão #232323 |
| Switch ligado e anel de foco (não é texto, exige 3:1) | #007aff / #0a84ff | 3,69:1 sobre o cartão claro, 4,31:1 sobre o cartão escuro |

Texto do secundário: 16,4:1 no claro e 8,6:1 no escuro. Se o destaque do sistema for azul, mas o texto branco der menos de 4,5:1 sobre ele, o app escurece o tom (em HSL, reduz a luminosidade de 2 em 2%) até passar. O link segue a mesma regra com 4,5:1 sobre o cartão.

### Estados
| Estado | Efeito |
|---|---|
| Hover | brilho ×1,05 (claro) / ×1,18 (escuro); no só-texto aparece um fundo de campo (preto 5,5% / branco 7%) |
| Pressionado | brilho ×0,88 e escala 0,985 (encolhe 1,5%), sem mexer no layout (a transformação é visual) |
| Foco visível (teclado) | anel de 3 px no destaque a 45–60%, afastado 1 px; só com foco por teclado |
| Desabilitado | opacidade 42%, saturação 20%, sem sombra; não precisa de AA (WCAG exime controles inativos), mas o texto tem que continuar legível |

### Onde ficam
- Ações sob uma lista ficam **dentro do cartão**, como a última linha (52 px, botões à direita, borda direita rente ao padding de 12 px do cartão: mesma coluna dos controles das linhas).
  - MEDIDO no mockup: borda direita do último botão = borda do cartão − 12. Base do botão = base do cartão − 12.
  - Nunca botão solto entre cartões.
- "Renomear…", "Digitar Código…", "Parear por Perto…", "OK" (Marcação), "Capturar" (HUD), "Opções" (só-texto) e todos os botões de diálogo usam o `GlassButton`.
- Os atalhos (Alt/⌥ Tab na Visão Geral e a barra de dicas de Janelas) usam o keycap de vidro.

### Implementação
- **Mac (AppKit):**
  - Um `GlassButton` (NSButton com camada própria): NSVisualEffectView `.withinWindow`, material `.hudWindow`/`.popover`, com `CAGradientLayer` por cima (gradiente + realce de 1 px) e `CALayer` de borda e sombra.
  - No macOS 26, preferir o material Liquid Glass do sistema (`NSGlassEffectView`) quando existir, com fallback para o anterior.
  - `accessibilityDisplayShouldReduceTransparency` → sólido (claro #ffffff com contorno de 1 px preto 12%; escuro #3a3a3c).
  - `accessibilityDisplayShouldIncreaseContrast` → contorno de 1 px a 40% e sem gradiente.
- **PC (Qt/Win32):**
  - A janela continua opaca, como no visual aprovado (o Windows espelha o Mac). Sem Mica na janela.
  - Os botões são um único `GlassButton` (QAbstractButton com paintEvent próprio): gradiente, realce de 1 px, bordas e sombra desenhados.
  - O blur do que está atrás vem de uma cópia do fundo da janela borrada (QGraphicsBlurEffect / cache de pixmap) quando o botão fica sobre conteúdo (HUD, Marcação, Janelas). Sobre a janela opaca, a simulação é só gradiente + realce, o que é visualmente fiel.
  - Acrylic (`DWMSBT_TRANSIENTWINDOW`) só nas superfícies flutuantes (HUD, Marcação, barra de dicas), se não destoar do mockup; senão, uma simulação desenhada.
  - "Efeitos de transparência" desligado (`HKCU\...\Themes\Personalize\EnableTransparency = 0`) → sólido.
  - Alto contraste (`SystemParametersInfo SPI_GETHIGHCONTRAST` / `QStyleHints`) → cores do sistema: ButtonFace/ButtonText com borda de 2 px; primário em Highlight/HighlightText; só-texto em HotTrack sublinhado; sem vidro.
- Nenhum valor de cor hard-coded fora da tabela de tokens: um arquivo de tokens por plataforma, que os testes leem.

## Miniaturas com conteúdo real (pedido 22/11 06:25)

"As miniaturas [devem] mostrar realmente a tela, o que realmente importa."

### Fonte da imagem
| Onde | PC | Mac |
|---|---|---|
| Janelas abertas (tela Janelas) | `DwmRegisterThumbnail` (ao vivo, sem custo de cópia) para mostrar; `Windows.Graphics.Capture` (GraphicsCaptureItem da HWND) para quadro estático e cache; `PrintWindow(PW_RENDERFULLCONTENT)` como último recurso | ScreenCaptureKit: `SCShareableContent` + `SCScreenshotManager.captureImage(contentFilter: SCContentFilter(desktopIndependentWindow:))` |
| Capturas (histórico) | o arquivo real do histórico (miniatura gerada a partir do PNG salvo, em cache) | o mesmo |

### Enquadramento
- Recortar a área de conteúdo: tirar a barra de título/caption vazia e as bordas invisíveis.
  - PC: `DwmGetWindowAttribute DWMWA_EXTENDED_FRAME_BOUNDS` menos a altura da caption quando a janela não desenha conteúdo nela.
  - Mac: `SCWindow.frame` menos a barra de título padrão (28 pt) quando ela é vazia. As janelas com toolbar unificada mantêm a toolbar, porque ela é conteúdo.
- Preservar a proporção: `object-fit: cover` com âncora no topo (o que importa fica em cima). Nunca esticar.
- A miniatura de Janelas é 360×225 (16:10) e a captura no painel é 184×115.
- Nitidez em HiDPI: capturar na escala da tela (2x no Retina; no PC, a escala do monitor) e reduzir com filtro de qualidade (Lanczos/área). Nunca ampliar uma imagem pequena.
- Atualizar ao abrir a tela Janelas e a cada 2 s enquanto ela estiver aberta. Nada de captura contínua em segundo plano.

### Sem permissão ou sem imagem
- **Mac:** sem a permissão de Gravação de Tela (TCC), ou com `CGPreflightScreenCaptureAccess() == false`, o cartão mostra:
  - ícone do app + nome da janela;
  - o aviso "Sem permissão de Gravação de Tela. Ative em Ajustes do Sistema › Privacidade";
  - um botão secundário "Abrir Ajustes…", que abre o painel com `x-apple.systempreferences:` e não faz mais nada.
  - Nunca contornar o TCC, nunca chamar `CGRequestScreenCaptureAccess` em loop, nunca usar API privada.
- **PC:** janela protegida (`SetWindowDisplayAffinity`/DRM), janela elevada vista de um processo sem elevação, ou captura falhou: ícone + nome + "Janela protegida pelo Windows. O conteúdo não pode ser capturado." Nunca contornar o UAC nem se elevar para capturar.
- A captura acontece só no computador local. As miniaturas do outro computador chegam pelo link já existente, nunca por uma nova cópia de tela.

### Dados pessoais
- Mockups, testes e fixtures só usam conteúdo fictício: os geradores `gen/thumbs.py` (código, notícia, planilha, notas, design) e `gen/mac.py`/`gen/winmac.py`.
- Nomes de máquina são genéricos: "Meu PC", "Meu Mac", "Notebook" (resolve o D-NOME-1).
- O app real mostra o nome que o próprio usuário deu ao computador.
- Nenhuma captura de tela real entra no repositório.

### Critério de aceite (02, 03, 04)
1. Print do app real em claro e escuro, comparado ao mockup correspondente.
2. Botões idênticos ao mockup em ±1 px, medidos no print:
   - altura 28;
   - padding 14/14;
   - raio 14;
   - 13 px peso 500;
   - espaço de 8;
   - rodapé dentro do cartão, com a borda direita = cartão − 12;
   - keycap de 22.
3. Miniatura com conteúdo real: num teste com janelas fictícias abertas (texto e cores conhecidos), a miniatura tem que conter esses pixels, sem barra de título vazia e com a proporção mantida (erro < 1%).
4. Caminho sem permissão demonstrado: Mac com TCC negado (sem contornar), PC com janela protegida fictícia (`SetWindowDisplayAffinity` no próprio processo de teste).
5. "Reduzir transparência" e alto contraste caem para sólido, provado por teste ou print.

## Janela compacta (pedido 22/11 06:53)

O dono pediu: "faça o app pequeno igual o beamer p n ficar inconveniente abrir uma tela tão grande".

MEDIDO no código do Beamer upstream (igual nas tags v1.5.0 e v1.5.21):

| Item | PC (`win_app/kvm_bridge_win.py`) | Mac (`mac_app/kvm_bridge_app.py`) |
|---|---|---|
| Tamanho padrão | `self.resize(900, 640)` (linha 795) | `initWithContentRect ((0,0),(900,640))` (linha 1244) e `settings_normal_frame`: 900×640 se não houver quadro salvo (974–988) |
| Mínimo | `setMinimumSize(320, 300)` | `setMinSize_((640, 540))`; o quadro salvo é limitado a ≥ 320×300 |
| Posição | padrão do Qt | centralizada no `visibleFrame` da tela, sempre dentro dela |
| Lembra o quadro | não | sim (`settings_window_frame`, só o quadro "normal", sem zoom, tela cheia ou tiling) |
| Barra lateral | 176 px (janela ≥ 800), 144 px (< 800), trilho de ícones de 56 px (< 640) (`win_app/widgets.py:1757-1759`) | mesma família |

As capturas do Beamer não estavam disponíveis: o app do PC estava só na bandeja, sem janela aberta para medir, e o app do Mac não foi aberto. Valem os números do código. A faixa de 680–760 × 460–520 passada como referência não confere com o Beamer: ele abre com 900×640.

Antes deste pedido, o mockup aprovado usava uma janela de 1020×720 (+13% na largura, +12,5% na altura, +27% na área em relação ao Beamer). Pela NATIVO-IMPLEMENTACAO, o app novo do PC já abria entre 940×680 e 1020×720.

### Regra nova (os dois sistemas)
| Item | Valor |
|---|---|
| Tamanho padrão | 900×640 (= Beamer). Tolerância ±10%: 810–990 × 576–704 |
| Barra lateral | 200 px (antes 232) com a janela ≥ 760 de largura; 184 px de 720 a 759; abaixo de 720 vira trilho de ícones de 56 px (só os tiles de 20 px centrados, sem texto; o nome do item fica no tooltip e no nome acessível). A coluna de ícones continua com centro em x=26 no trilho alargado e em x=28 no trilho de 56 |
| Conteúdo | margens de 24/24; os cartões usam a largura que sobra (652 px numa janela de 900: 900 − 200 da lateral − 24 − 24); rolagem vertical quando não couber, com fade de 24 px na borda de baixo; nunca cortar e nunca encolher a fonte |
| Mínimo | 560×400 (trilho de 56 + 504 de conteúdo); no Mac, `setContentMinSize` com o mesmo valor |
| Primeira abertura | centralizada na área útil do monitor do cursor |
| Depois | lembra tamanho **e** posição (D-KEY-2 da frente 01): só o quadro normal (nada de maximizado, tela cheia ou tiling) |
| Restaurar | limitar à área útil de um monitor que ainda exista. Se o monitor sumiu ou mudou de DPI, centralizar de novo com o tamanho salvo, limitado à área |
| Janelas e Captura | continuam em tela cheia (não são a janela principal) |

Implementação:
- PC: `QWidget.saveGeometry/restoreGeometry` em `_config` (chave `settings_window_geometry`), ou x, y, w, h do quadro normal, gravados ao mover ou redimensionar com debounce de 500 ms e ao fechar.
- Mac: manter o `settings_window_frame` que o Beamer já tem.

Mockups da Visão Geral e da Aparência e Idioma (Mac e PC) refeitos com janela de 900×640 num fundo de 980×700. Os anteriores estão em `png/_desligado/20261122-0655-antes-janela-compacta/`.

Critério de aceite: print do app real com a janela medida em 900×640 (±10%), lateral de 200 e rolagem funcionando na Aparência e Idioma. A janela reabre na posição e no tamanho deixados (fechar e abrir de novo), recolhe para o trilho abaixo de 720 px e respeita o mínimo de 560×400.
