# Gera winmac.py (Windows com o visual aprovado do Mac) a partir de mac.py, sem mexer no mac.py aprovado.
s = open('mac.py').read()
R = [
 ('font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text",system-ui;', 'font-family:"Segoe UI Variable Text","Segoe UI Variable","Segoe UI",sans-serif;'),
 ('.sym{display:inline-block;', '.ic{font-family:"Segoe Fluent Icons","Segoe MDL2 Assets";font-style:normal;line-height:1;display:inline-grid;place-items:center;flex:none}\n.caps{margin-left:auto;display:flex;align-self:flex-start;margin-right:-24px}.caps span{width:46px;height:32px;display:grid;place-items:center;color:%(t1)s}\n.sym{display:inline-block;'),
 # 22/11 06:48: o dono preferiu o AZUL nativo; o PC usa o mesmo azul do Mac (sem trocar accent/pri/acctxt/ring).
 ("wall='img/wall-dark.jpg'", "wall='img/win-dark.jpg'"), ("wall='img/wall-light.jpg'", "wall='img/win-light.jpg'"),
 ('border-radius:18px;overflow:hidden;display:flex;background:%(win)s', 'border-radius:8px;overflow:hidden;display:flex;background:%(win)s'),
 ("""<div class="side"><div class="lights"><i></i><i></i><i></i></div>'""", """<div class="side" style="padding-top:16px">'"""),
 ("""<h1>{title}</h1></div>""", """<h1>{title}</h1><div class="caps"><span>{G2('min',10)}</span><span>{G2('max',10)}</span><span>{G2('close',10)}</span></div></div>"""),
 ("<b>Meu Mac</b><small>", "<b>Meu PC</b><small>"), ("Ligado ao Meu PC</small>", "Ligado ao Meu Mac</small>"),
 ("('Permissões','hand.raised.fill','#0a84ff'),", ""),
 ("entre este Mac e seus PCs", "entre este PC e seus Macs"),
 ("Sem permissão de Gravação de Tela.<br>Ative em Ajustes do Sistema › Privacidade.", "Janela protegida pelo Windows.<br>O conteúdo não pode ser capturado."),
 ('<div class="lbl">Meu PC<small>Windows 11 · à esquerda deste Mac</small></div><span class="muted">Conectado</span>', '<div class="lbl">Meu Mac<small>macOS · à direita deste PC</small></div><span class="muted">Conectado</span>'),
 ('''{S("pc",17)}</span>
  <div class="lbl">Meu PC<small>Windows 11 · à esquerda deste Mac</small>''', '''{S("pc",17)}</span>
  <div class="lbl">Meu Mac<small>macOS · à direita deste PC</small>'''),
 ('<div class="sec">Este Mac</div>', '<div class="sec">Este PC</div>'),
 ('<span class="muted">Meu Mac</span><span class="btn" data-m="btn">Renomear…</span>', '<span class="muted">Meu PC</span><span class="btn" data-m="btn">Renomear…</span>'),
 ('No Meu PC</span>', 'No Meu Mac</span>'),
 ('<kbd>⌥</kbd><kbd>Tab</kbd>', '<kbd>Alt</kbd><kbd>Tab</kbd>'),
 ('segue o modo do Mac em', 'segue o modo do Windows em'),
 ('Do sistema (Ajustes &gt; Aparência)', 'Do Windows (Personalização &gt; Cores)'),
 ('<div class="sec">Barra de menus</div>', '<div class="sec">Área de notificação</div>'),
 ('Mostrar ícone na barra de menus', 'Mostrar ícone na área de notificação'),
 ("('browser','Safari','Notícias — apple.com',None),('code','Visual Studio Code','windowsos — core/history.py',None),('notes','Notas','Roteiro do vídeo',None),('sheet','Excel','Orçamento 2027.xlsx','Meu PC'),('design','Figma','Capas — episódio 12','Meu PC')",
  "('browser','Microsoft Edge','Notícias',None),('code','Visual Studio Code','windowsos — core/history.py',None),('sheet','Excel','Orçamento 2027.xlsx',None),('notes','Notas','Roteiro do vídeo','Meu Mac'),('design','Figma','Capas — episódio 12','Meu Mac')"),
 ('· 3 neste Mac, 2 no Meu PC', '· 3 neste PC, 2 no Meu Mac'),
 ("{S(\"pc\",11,\"#fff\")} {pc}", "{S(\"laptopcomputer\",11,\"#fff\")} {pc}"),
 ("('refwin','09:12','Meu PC')", "('refmac','09:12','Meu Mac')"), ("('refmac','13:05','Ajustes')", "('refwin','13:05','Configurações')"),
 ('<kbd>Return</kbd> abrir', '<kbd>Enter</kbd> abrir'),
 ('<kbd>Espaço</kbd> Visualização Rápida', '<kbd>Espaço</kbd> visualizar'),
 ('<kbd>⌘C</kbd> copiar', '<kbd>Ctrl+C</kbd> copiar'),
 ('<kbd>⌘⌫</kbd> mover', '<kbd>Del</kbd> mover'),
 ('<kbd>esc</kbd> fechar', '<kbd>Esc</kbd> fechar'),
 ('font-family:-apple-system,system-ui', "font-family:'Segoe UI Variable Text'"),
 ("f'{OUT}/mac-", "f'{OUT}/win-"),
]
for a, b in R:
    n = s.count(a)
    if n == 0: raise SystemExit('NAO ACHEI: ' + a[:70])
    s = s.replace(a, b)
FL = '''
G = {'display.2':'\\ue8ab','square.grid.2x2.fill':'\\ue7c4','camera.viewfinder':'\\ue722','arrow.left.arrow.right':'\\ue8ab','keyboard':'\\ue765','doc.on.clipboard':'\\uf0e3',
 'circle.lefthalf.filled':'\\ue793','network':'\\ue839','magnifyingglass':'\\ue721','chevron.left':'\\ue76b','chevron.right':'\\ue76c','pc':'\\ue7f4','laptopcomputer':'\\ue7f8',
 'info.circle':'\\ue946','chevron.up.chevron.down':'\\ue70d','checkmark':'\\ue73e','display':'\\ue7f4','macwindow':'\\ue737','rectangle.dashed':'\\ue7a8','text.viewfinder':'\\ue8e9',
 'pencil.tip':'\\ue76d','rectangle':'\\ue739','circle':'\\uea3a','line.diagonal':'\\ue738','arrow.up.right':'\\ue8ad','textformat':'\\ue8d2','checkerboard.rectangle':'\\ue8b3',
 'eyedropper':'\\uef3c','arrow.uturn.backward':'\\ue7a7','arrow.uturn.forward':'\\ue7a6','doc.on.doc':'\\ue8c8','pin':'\\ue718','square.and.arrow.down':'\\ue74e','xmark':'\\ue711',
 'min':'\\ue921','max':'\\ue922','close':'\\ue8bb'}
def S(name, size=16, color=None, extra=''):
    c = f'color:{color};' if color else ''
    rot = 'transform:rotate(-45deg);' if name == 'line.diagonal' else ''
    return f'<i class="ic" style="font-size:{round(size*0.92)}px;width:{size}px;height:{size}px;{c}{rot}{extra}">{G[name]}</i>'
G2 = S
'''
s = s.replace("SIDEBAR = [", FL + "\nSIDEBAR = [", 1)
open('winmac.py', 'w').write(s)
print('ok')
