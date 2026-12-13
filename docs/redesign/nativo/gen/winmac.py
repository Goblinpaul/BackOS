import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from common import mini
OUT = sys.argv[1]

def css(dark):
    if dark:
        v = dict(win='#1c1c1c', side='#252525', group='#232323', grouphi='#2a2a2a', sel='rgba(255,255,255,.10)', t1='rgba(255,255,255,.88)', t2='rgba(255,255,255,.55)', t3='rgba(255,255,255,.32)', sep='rgba(255,255,255,.07)', field='rgba(255,255,255,.07)', btn='rgba(255,255,255,.12)', btnb='rgba(255,255,255,.06)', accent='#0a84ff', pri='#0a6ce0', pri2='#0959c4', acctxt='#4da3ff', ring='rgba(10,132,255,.55)', gbtn='linear-gradient(180deg,rgba(255,255,255,.16),rgba(255,255,255,.07)),rgba(44,44,48,.62)', gbtnsh='inset 0 1px 0 rgba(255,255,255,.26),inset 0 0 0 .5px rgba(255,255,255,.10),0 0 0 .5px rgba(0,0,0,.60),0 2px 8px rgba(0,0,0,.35)', prish='rgba(10,108,224,.35)', hov='1.18', solid='#3a3a3c', glass='rgba(50,50,52,.62)', glassb='rgba(255,255,255,.12)', menu='rgba(36,36,38,.86)', sw_off='rgba(255,255,255,.16)', wall='img/win-dark.jpg', icon='invert(1)', green='#30d158', orange='#ff9f0a', red='#ff453a', mute='#636366')
    else:
        v = dict(win='#ffffff', side='#efeff1', group='#f5f5f7', grouphi='#ececee', sel='rgba(0,0,0,.075)', t1='rgba(0,0,0,.86)', t2='rgba(0,0,0,.50)', t3='rgba(0,0,0,.28)', sep='rgba(0,0,0,.07)', field='rgba(0,0,0,.055)', btn='#ffffff', btnb='rgba(0,0,0,.12)', accent='#007aff', pri='#0071e3', pri2='#0062c6', acctxt='#0062cc', ring='rgba(0,122,255,.45)', gbtn='linear-gradient(180deg,rgba(255,255,255,.80),rgba(255,255,255,.56))', gbtnsh='inset 0 1px 0 rgba(255,255,255,1),inset 0 0 0 .5px rgba(255,255,255,.55),0 0 0 .5px rgba(0,0,0,.13),0 1px 2px rgba(0,0,0,.08),0 4px 12px rgba(0,0,0,.06)', prish='rgba(0,113,227,.28)', hov='1.05', solid='#ffffff', glass='rgba(246,246,248,.66)', glassb='rgba(0,0,0,.08)', menu='rgba(244,244,246,.86)', sw_off='rgba(0,0,0,.10)', wall='img/win-light.jpg', icon='none', green='#28cd41', orange='#ff9500', red='#ff3b30', mute='#8e8e93')
    v['dark'] = dark
    return v

BASE = '''
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:%(W)dpx;height:%(H)dpx;overflow:hidden}
body{font-family:"Segoe UI Variable Text","Segoe UI Variable","Segoe UI",sans-serif;font-size:13px;color:%(t1)s;-webkit-font-smoothing:antialiased;background:url(%(wall)s) center/cover}
.ic{font-family:"Segoe Fluent Icons","Segoe MDL2 Assets";font-style:normal;line-height:1;display:inline-grid;place-items:center;flex:none}
.caps{margin-left:auto;display:flex;align-self:flex-start;margin-right:-24px}.caps span{width:46px;height:32px;display:grid;place-items:center;color:%(t1)s}
.sym{display:inline-block;background:currentColor;-webkit-mask:var(--m) center/contain no-repeat;flex:none}
.win{position:absolute;left:%(WX)dpx;top:%(WY)dpx;width:%(WW)dpx;height:%(WH)dpx;border-radius:8px;overflow:hidden;display:flex;background:%(win)s;box-shadow:0 0 0 .5px rgba(0,0,0,.5),0 0 0 1px rgba(255,255,255,%(rim)s) inset,0 24px 70px rgba(0,0,0,.45)}
.side{width:200px;background:%(side)s;padding:0 8px;flex:none;border-right:.5px solid %(sep)s}
.lights{display:flex;gap:8px;padding:20px 12px 16px}
.lights i{width:12px;height:12px;border-radius:6px;background:%(mute)s;opacity:.55}
.win.key .lights i:nth-child(1){background:#ff5f57;opacity:1}.win.key .lights i:nth-child(2){background:#febc2e;opacity:1}.win.key .lights i:nth-child(3){background:#28c840;opacity:1}
.search{height:28px;border-radius:8px;background:%(field)s;display:flex;align-items:center;gap:8px;padding:0 8px;color:%(t2)s;margin-bottom:12px}
.search .lead{width:20px;display:grid;place-items:center}
.acct{display:flex;align-items:center;gap:8px;padding:4px 0 12px}
.appicon{width:36px;height:36px;border-radius:8px;background:linear-gradient(180deg,#5ac8fa,#0a60ff);display:grid;place-items:center;color:#fff;box-shadow:0 1px 2px rgba(0,0,0,.25)}
.acct b{font-weight:600;font-size:13px;display:block}
.acct small{font-size:11px;color:%(t2)s;display:flex;align-items:center;gap:4px}
.dot{width:7px;height:7px;border-radius:4px;display:inline-block;flex:none}
.item{height:32px;display:flex;align-items:center;gap:8px;padding:0 8px;border-radius:8px;font-size:13px}
.item.on{background:%(sel)s}
.tile{width:20px;height:20px;border-radius:5px;display:grid;place-items:center;color:#fff;flex:none}
.gap{height:16px}
.main{flex:1;display:flex;flex-direction:column;min-width:0}
.tb{height:52px;display:flex;align-items:center;gap:16px;padding:0 24px;flex:none}
.navcap{height:34px;border-radius:17px;display:flex;align-items:center;background:%(gbtn)s;box-shadow:%(gbtnsh)s;color:%(t2)s}
.navcap span{width:36px;display:grid;place-items:center}
.navcap span+span{border-left:.5px solid %(sep)s;color:%(t3)s}
.tb h1{font-size:15px;font-weight:600}
.content{flex:1;overflow:hidden;padding:4px 24px 24px;-webkit-mask:linear-gradient(180deg,#000 calc(100%% - 24px),transparent)}
.grp{background:%(group)s;border-radius:12px;margin-bottom:8px;box-shadow:0 0 0 .5px %(sep)s}
.row{display:flex;align-items:center;gap:8px;min-height:40px;padding:0 12px;position:relative}
.row:has(.lbl small){min-height:52px}
.row.top{align-items:flex-start;padding:12px}
.row+.row:before{content:"";position:absolute;top:0;left:12px;right:12px;height:.5px;background:%(sep)s}
.row .lbl{flex:1;min-width:0}
.row .lbl small{display:block;color:%(t2)s;font-size:11px;margin-top:2px}
.sec{font-size:13px;font-weight:700;margin:16px 12px 8px;line-height:16px}
.sw{width:32px;height:18px;border-radius:9px;background:%(sw_off)s;position:relative;flex:none}
.sw:after{content:"";position:absolute;top:1.5px;left:1.5px;width:15px;height:15px;border-radius:8px;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.25)}
.sw.on{background:%(accent)s}.sw.on:after{left:15.5px}
.btn{height:28px;padding:0 14px;border-radius:14px;display:inline-flex;align-items:center;justify-content:center;gap:6px;font-size:13px;font-weight:500;line-height:16px;white-space:nowrap;flex:none;color:%(t1)s;background:%(gbtn)s;-webkit-backdrop-filter:blur(16px) saturate(180%%);backdrop-filter:blur(16px) saturate(180%%);box-shadow:%(gbtnsh)s}
.btn.pri{color:#fff;background:linear-gradient(180deg,%(pri)s,%(pri2)s);box-shadow:inset 0 1px 0 rgba(255,255,255,.38),inset 0 0 0 .5px rgba(255,255,255,.22),0 0 0 .5px rgba(0,0,0,.18),0 1px 2px rgba(0,0,0,.14),0 4px 12px %(prish)s}
.btn.txt{color:%(acctxt)s;background:transparent;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none}
.btn.hover{filter:brightness(%(hov)s)}.btn.txt.hover{filter:none;background:%(field)s}
.btn.press{filter:brightness(.88);transform:scale(.985)}
.btn.focus{outline:3px solid %(ring)s;outline-offset:1px}
.btn.dis{opacity:.42;filter:saturate(.2);box-shadow:inset 0 0 0 .5px %(sep)s}
.solid .btn{-webkit-backdrop-filter:none;backdrop-filter:none;background:%(solid)s;box-shadow:0 0 0 1px %(btnb)s}.solid .btn.pri{background:%(pri)s;box-shadow:none}.solid .btn.txt{background:transparent;box-shadow:none}
.solid .kbd kbd{-webkit-backdrop-filter:none;backdrop-filter:none;background:%(solid)s;box-shadow:0 0 0 1px %(btnb)s}
.hc .btn{background:#000;color:#fff;box-shadow:0 0 0 2px #fff;-webkit-backdrop-filter:none;backdrop-filter:none;filter:none}.hc .btn.pri{background:#8ee3f0;color:#000;box-shadow:0 0 0 2px #8ee3f0}.hc .btn.txt{color:#ffff00;box-shadow:none;text-decoration:underline}
.hc .kbd kbd{background:#000;color:#fff;box-shadow:0 0 0 1px #fff}
.pop{height:28px;padding:0 6px 0 14px;border-radius:14px;display:inline-flex;align-items:center;gap:8px;color:%(t1)s;font-weight:500;background:%(gbtn)s;box-shadow:%(gbtnsh)s}
.pop .chev{width:18px;height:18px;border-radius:9px;display:grid;place-items:center;background:%(field)s}
.muted{color:%(t2)s}
.kbd{display:inline-flex;align-items:center;gap:4px}
.kbd kbd{font:inherit;font-size:12px;font-weight:500;line-height:16px;min-width:24px;height:22px;padding:0 7px;border-radius:6px;display:grid;place-items:center;color:%(t1)s;background:%(gbtn)s;-webkit-backdrop-filter:blur(16px) saturate(180%%);backdrop-filter:blur(16px) saturate(180%%);box-shadow:%(gbtnsh)s,inset 0 -1px 0 rgba(0,0,0,.10)}
.info{color:%(t2)s}
.glass{background:%(glass)s;-webkit-backdrop-filter:blur(30px) saturate(180%%);backdrop-filter:blur(30px) saturate(180%%);box-shadow:0 0 0 .5px %(glassb)s,0 8px 30px rgba(0,0,0,.25)}
'''

import base64, functools
@functools.lru_cache(None)
def _uri(name):
    p = os.path.join(os.path.dirname(OUT_SYM), 'sym', name + '.png') if False else os.path.join(OUT, 'sym', name + '.png')
    return 'data:image/png;base64,' + base64.b64encode(open(p,'rb').read()).decode()
OUT_SYM = ''
def S(name, size=16, color=None, extra=''):
    c = f'color:{color};' if color else ''
    return f'<i class="sym" style="--m:url({_uri(name)});width:{size}px;height:{size}px;{c}{extra}"></i>'


G = {'display.2':'\ue8ab','square.grid.2x2.fill':'\ue7c4','camera.viewfinder':'\ue722','arrow.left.arrow.right':'\ue8ab','keyboard':'\ue765','doc.on.clipboard':'\uf0e3',
 'circle.lefthalf.filled':'\ue793','network':'\ue839','magnifyingglass':'\ue721','chevron.left':'\ue76b','chevron.right':'\ue76c','pc':'\ue7f4','laptopcomputer':'\ue7f8',
 'info.circle':'\ue946','chevron.up.chevron.down':'\ue70d','checkmark':'\ue73e','display':'\ue7f4','macwindow':'\ue737','rectangle.dashed':'\ue7a8','text.viewfinder':'\ue8e9',
 'pencil.tip':'\ue76d','rectangle':'\ue739','circle':'\uea3a','line.diagonal':'\ue738','arrow.up.right':'\ue8ad','textformat':'\ue8d2','checkerboard.rectangle':'\ue8b3',
 'eyedropper':'\uef3c','arrow.uturn.backward':'\ue7a7','arrow.uturn.forward':'\ue7a6','doc.on.doc':'\ue8c8','pin':'\ue718','square.and.arrow.down':'\ue74e','xmark':'\ue711',
 'min':'\ue921','max':'\ue922','close':'\ue8bb'}
def S(name, size=16, color=None, extra=''):
    c = f'color:{color};' if color else ''
    rot = 'transform:rotate(-45deg);' if name == 'line.diagonal' else ''
    return f'<i class="ic" style="font-size:{round(size*0.92)}px;width:{size}px;height:{size}px;{c}{rot}{extra}">{G[name]}</i>'
G2 = S

SIDEBAR = [('Visão Geral','display.2','#0a84ff'),('Janelas','square.grid.2x2.fill','#5e5ce6'),('Captura','camera.viewfinder','#8e8e93'),('Travessia','arrow.left.arrow.right','#30d158'),('Teclado','keyboard','#8e8e93'),('Área de Transferência','doc.on.clipboard','#ff9f0a'),None,('Aparência e Idioma','circle.lefthalf.filled','#1c1c1e'),('Conexão','network','#0a84ff')]

def sidebar(v, sel):
    h = '<div class="side" style="padding-top:16px">'
    h += f'<div class="search"><span class="lead">{S("magnifyingglass",13)}</span>Buscar</div>'
    h += f'<div class="acct"><div class="appicon">{S("display.2",20,"#fff")}</div><div><b>Meu PC</b><small><span class="dot" style="background:{v["green"]}"></span>Ligado ao Meu Mac</small></div></div>'
    for it in SIDEBAR:
        if it is None:
            h += '<div class="gap"></div>'; continue
        n, sym, col = it
        border = 'box-shadow:0 0 0 .5px rgba(255,255,255,.25) inset;' if (col == '#1c1c1e' and v['dark']) else ''
        h += f'<div class="item{" on" if n==sel else ""}"><span class="tile" style="background:{col};{border}">{S(sym,13,"#fff")}</span>{n}</div>'
    return h + '</div>'

def page(v, W, H, body, extra_css=''):
    d = dict(v); d.update(W=W, H=H, WX=0, WY=0, WW=0, WH=0, rim='.08' if v['dark'] else '0')
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{BASE % d}{extra_css}</style></head><body class="{"dark" if v["dark"] else "light"}">{body}</body></html>'

def window(v, W, H, WX, WY, WW, WH, sel, title, content, extra_css=''):
    d = dict(v); d.update(W=W, H=H, WX=WX, WY=WY, WW=WW, WH=WH, rim='.08' if v['dark'] else '0')
    body = f'<div class="win key">{sidebar(v, sel)}<div class="main"><div class="tb"><div class="navcap"><span>{S("chevron.left",13)}</span><span>{S("chevron.right",13)}</span></div><h1>{title}</h1><div class="caps"><span>{G2('min',10)}</span><span>{G2('max',10)}</span><span>{G2('close',10)}</span></div></div><div class="content">{content}</div></div></div>'
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{BASE % d}{extra_css}</style></head><body>{body}</body></html>'

def overview(v):
    g, o = v['green'], v['t3']
    c = f'''
<div class="grp"><div class="row top" style="padding:16px 12px;gap:16px">
  <div class="appicon" style="width:56px;height:56px;border-radius:12px">{S("display.2",30,"#fff")}</div>
  <div class="lbl"><b style="font-size:13px">WindowsOS</b><small style="font-size:12px;line-height:1.4;margin-top:4px">Use um teclado, um mouse e uma área de transferência entre este PC e seus Macs. Leve o cursor até a borda da tela para passar para o outro computador.</small></div>
</div><div class="row"><div class="lbl">Compartilhar teclado e mouse</div><div class="sw on"></div></div></div>

<div class="sec">Computadores</div>
<div class="grp">
 <div class="row"><span class="tile" style="width:28px;height:28px;border-radius:7px;background:{v['field']};color:{v['t1']}">{S("pc",17)}</span>
  <div class="lbl">Meu Mac<small>macOS · à direita deste PC</small></div>
  <span class="muted" style="display:flex;align-items:center;gap:6px"><span class="dot" style="background:{g}"></span>Conectado</span><span class="info">{S("info.circle",16)}</span></div>
 <div class="row"><span class="tile" style="width:28px;height:28px;border-radius:7px;background:{v['field']};color:{v['t1']}">{S("laptopcomputer",17)}</span>
  <div class="lbl">Notebook<small>Windows 11 · visto pela última vez às 22:10</small></div>
  <span class="muted" style="display:flex;align-items:center;gap:6px"><span class="dot" style="background:{o}"></span>Fora da rede</span><span class="info">{S("info.circle",16)}</span></div>
 <div class="row foot" data-m="foot" style="justify-content:flex-end;min-height:52px"><span class="btn" data-m="btn">Digitar Código…</span><span class="btn pri" data-m="btn">Parear por Perto…</span></div>
</div>


<div class="sec">Este PC</div>
<div class="grp">
 <div class="row"><div class="lbl">Nome</div><span class="muted">Meu PC</span><span class="btn" data-m="btn">Renomear…</span></div>
 <div class="row"><div class="lbl">Cursor agora</div><span class="muted" style="display:flex;align-items:center;gap:6px">{S("pc",14)} No Meu Mac</span></div>
 <div class="row"><div class="lbl">Janelas<small>Janelas abertas e capturas recentes, dos dois computadores</small></div><span class="kbd"><kbd>Alt</kbd><kbd>Tab</kbd></span></div>
</div>'''
    return c

def appearance(v):
    acc = v['accent']
    def thumb(kind, label, on):
        if kind == 'light': inner = '<div style="position:absolute;inset:0;background:linear-gradient(160deg,#8ec5fc,#e0c3fc)"></div><div style="position:absolute;left:10px;top:9px;right:14px;bottom:0;background:#fff;border-radius:5px 5px 0 0"><div style="height:8px;background:#ececec;border-radius:5px 5px 0 0"></div><div style="margin:6px;height:5px;width:50%;background:#007aff;border-radius:3px"></div><div style="margin:4px 6px;height:4px;width:70%;background:#ddd;border-radius:2px"></div></div>'
        elif kind == 'dark': inner = '<div style="position:absolute;inset:0;background:linear-gradient(160deg,#141e30,#243b55)"></div><div style="position:absolute;left:10px;top:9px;right:14px;bottom:0;background:#2a2a2c;border-radius:5px 5px 0 0"><div style="height:8px;background:#3a3a3c;border-radius:5px 5px 0 0"></div><div style="margin:6px;height:5px;width:50%;background:#0a84ff;border-radius:3px"></div><div style="margin:4px 6px;height:4px;width:70%;background:#48484a;border-radius:2px"></div></div>'
        else: inner = '<div style="position:absolute;inset:0;background:linear-gradient(90deg,#8ec5fc 50%,#243b55 50%)"></div><div style="position:absolute;left:10px;top:9px;right:14px;bottom:0;background:linear-gradient(90deg,#fff 50%,#2a2a2c 50%);border-radius:5px 5px 0 0"><div style="height:8px;background:linear-gradient(90deg,#ececec 50%,#3a3a3c 50%);border-radius:5px 5px 0 0"></div></div>'
        ring = f'box-shadow:0 0 0 2px {v["win"]},0 0 0 4px {acc};' if on else f'box-shadow:0 0 0 .5px {v["sep"]};'
        return f'<div style="text-align:center;font-size:11px"><div style="position:relative;width:68px;height:46px;border-radius:7px;overflow:hidden;{ring}margin:0 auto 6px">{inner}</div><span style="{"font-weight:600" if on else "color:"+v["t2"]}">{label}</span></div>'
    c = f'''
<div class="grp">
 <div class="row top" style="min-height:92px"><div class="lbl">Aparência<small>O WindowsOS segue o modo do Windows em “Sistema”.</small></div>
  <div style="display:flex;gap:16px">{thumb('auto','Sistema',True)}{thumb('light','Claro',False)}{thumb('dark','Escuro',False)}</div></div>
 <div class="row"><div class="lbl">Cor de destaque</div><span class="muted">Do Windows (Personalização &gt; Cores)</span></div>
</div>
<div class="sec">Idioma</div>
<div class="grp">
 <div class="row"><div class="lbl">Idioma do app<small>Muda na hora, sem reiniciar.</small></div>
  <span class="pop" id="popa">Automático — Português (Brasil)<span class="chev">{S("chevron.up.chevron.down",10)}</span></span></div>
 <div class="row"><div class="lbl">Formato de data e hora</div><span class="muted">Igual ao sistema</span></div>
</div>
<div class="sec">Área de notificação</div>
<div class="grp">
 <div class="row"><div class="lbl">Mostrar ícone na área de notificação</div><div class="sw on"></div></div>
 <div class="row"><div class="lbl">Abrir ao iniciar sessão</div><div class="sw on"></div></div>
</div>'''
    langs = [('Automático — Português (Brasil)',True),None,('Português (Brasil)',False),('English',False),('Español',False),('Français',False),('Deutsch',False),('Italiano',False),('日本語',False),('简体中文',False),('한국어',False),('Русский',False)]
    m = '<div class="glass" style="position:absolute;right:14px;top:350px;width:262px;border-radius:12px;padding:5px;background:%s;font-size:13px;z-index:5">' % v['menu']
    for L in langs:
        if L is None: m += f'<div style="height:.5px;background:{v["sep"]};margin:5px 10px"></div>'; continue
        name, on = L
        hl = f'background:{acc};color:#fff;' if name == 'English' else ''
        m += f'<div style="height:24px;display:flex;align-items:center;gap:6px;padding:0 8px;border-radius:6px;{hl}"><span style="width:14px">{S("checkmark",11) if on else ""}</span>{name}</div>'
    m += '</div>'
    return c, m

def timeline(v, W, H):
    # Estilo Mission Control: área de trabalho escurecida e desfocada; janelas sem moldura; capturas como no Fotos.
    acc = v['accent']; dk = v['dark']
    lab = 'rgba(255,255,255,.92)'
    wins = [('browser','Microsoft Edge','Notícias',None),('code','Visual Studio Code','windowsos — core/history.py',None),('sheet','Excel','Orçamento 2027.xlsx',None),('notes','Notas','Roteiro do vídeo','Meu Mac'),('design','Figma','Capas — episódio 12','Meu Mac')]
    sizes = [(360,225)]*5
    row = ''
    for i,((k,app,t,pc),(w,h)) in enumerate(zip(wins,sizes)):
        selr = f'outline:3px solid {acc};outline-offset:3px;' if i==1 else ''
        badge = f'<span style="position:absolute;top:8px;right:8px;display:flex;align-items:center;gap:4px;font-size:11px;font-weight:600;padding:3px 7px;border-radius:7px;background:rgba(0,0,0,.55);color:#fff;-webkit-backdrop-filter:blur(10px)">{S("laptopcomputer",11,"#fff")} {pc}</span>' if pc else ''
        row += f'''<div data-m="win" style="display:flex;flex-direction:column;align-items:center;gap:8px"><div data-m="wthumb" style="position:relative;border-radius:10px;overflow:hidden;box-shadow:0 10px 30px rgba(0,0,0,.45),0 0 0 .5px rgba(255,255,255,.15);{selr}">{mini(k,dk,w,h)}{badge}</div>
        <div style="display:flex;align-items:center;gap:6px;color:{lab};font-size:12px;{"font-weight:600" if i==1 else ""};text-shadow:0 1px 3px rgba(0,0,0,.6)">{app}</div></div>'''
    caps = [('photo','14:32',''),('refwin','13:05','Configurações'),('code','11:48',''),('browser','10:20','Texto'),('refmac','09:12','Meu Mac'),('design','08:40','')]
    grid = ''
    for i,(k,t,tag) in enumerate(caps):
        chk = f'<span style="position:absolute;right:6px;bottom:6px;width:20px;height:20px;border-radius:10px;background:{acc};display:grid;place-items:center;box-shadow:0 0 0 1.5px #fff">{S("checkmark",10,"#fff")}</span>' if i==0 else ''
        tg = f'<span style="position:absolute;left:6px;bottom:6px;font-size:10px;font-weight:600;color:#fff;padding:2px 6px;border-radius:5px;background:rgba(0,0,0,.5)">{tag}</span>' if tag else ''
        grid += f'<div data-m="cap" style="position:relative;border-radius:6px;overflow:hidden;{"outline:3px solid "+acc+";outline-offset:2px;" if i==0 else ""}">{mini(k,dk,184,115)}{tg}{chk}</div>'
    older = ''.join(f'<div style="border-radius:6px;overflow:hidden;opacity:.9">{mini(k,dk,178,112)}</div>' for k in ['notes','photo','sheet','browser','refmac','code'])
    glass = 'rgba(30,30,32,.55)' if dk else 'rgba(250,250,252,.62)'
    t1 = v['t1']; t2 = v['t2']
    body = f'''<div style="position:absolute;inset:-40px;background:url({v['wall']}) center/cover;filter:blur(28px) brightness({.55 if dk else .62})"></div>
<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;padding-top:22px">
 <div data-m="title" style="position:absolute;left:calc(50% - 572px);top:22px;height:32px;display:flex;align-items:center;gap:10px;color:#fff;font-size:20px;font-weight:700;text-shadow:0 1px 3px rgba(0,0,0,.5)">Janelas <span class="kbd"><kbd>Alt</kbd><kbd>Tab</kbd></span></div>
 <div data-m="topbar" style="display:flex;gap:10px;align-items:center">
  <div class="glass" style="height:32px;border-radius:16px;display:flex;padding:3px;gap:2px;font-size:13px;color:{t1};background:{glass}">
   <span style="padding:0 14px;display:grid;place-items:center;border-radius:13px;background:{'rgba(255,255,255,.18)' if dk else '#fff'};font-weight:600;box-shadow:0 1px 2px rgba(0,0,0,.15)">Tudo</span><span style="padding:0 14px;display:grid;place-items:center">Abertas</span><span style="padding:0 14px;display:grid;place-items:center">Capturas</span></div>
  <div class="glass" style="height:32px;width:220px;border-radius:16px;display:flex;align-items:center;gap:6px;padding:0 12px;color:{t2};background:{glass}">{S("magnifyingglass",13)} Buscar janelas e capturas</div>
 </div>
 <div data-m="hdr" style="width:1144px;margin:24px 0 8px;color:#fff;font-size:13px;font-weight:600;text-shadow:0 1px 3px rgba(0,0,0,.5);display:flex;gap:8px;align-items:center">Janelas abertas <span style="font-weight:400;opacity:.75">· 3 neste PC, 2 no Meu Mac</span></div>
 <div data-m="wgrid" style="display:grid;grid-template-columns:repeat(3,360px);justify-content:center;gap:24px 32px;width:1144px">{row}</div>
 <div data-m="cappanel" class="glass" style="position:absolute;left:50%;transform:translateX(-50%);width:1176px;bottom:56px;border-radius:20px;padding:16px;background:{glass};color:{t1}">
   <div style="display:flex;align-items:baseline;gap:8px;margin-bottom:8px"><b style="font-size:15px">Capturas</b><span style="color:{t2};font-size:12px">Hoje</span><span style="flex:1"></span><span style="color:{t2};font-size:12px">Ontem · 12</span></div>
   <div style="display:grid;grid-template-columns:repeat(6,184px);gap:8px">{grid}</div>
 </div>
 <div data-m="hints" class="glass" style="position:absolute;bottom:12px;height:32px;border-radius:16px;display:flex;align-items:center;gap:16px;padding:0 8px;font-size:11.5px;color:{t2};background:{glass}">
  <span class="kbd"><kbd>Tab</kbd> navegar</span><span class="kbd"><kbd>Enter</kbd> abrir</span><span class="kbd"><kbd>Espaço</kbd> visualizar</span><span class="kbd"><kbd>Ctrl+C</kbd> copiar</span><span class="kbd"><kbd>Del</kbd> mover para _desligado</span><span class="kbd"><kbd>Esc</kbd> fechar</span></div>
</div>'''
    return page(v, W, H, body)

def capture(v, W, H):
    dk = v['dark']; t1=v['t1']; t2=v['t2']
    red = v['red']
    sx, sy, sw, sh = 300, 150, 620, 380
    glass = 'rgba(34,34,36,.62)' if dk else 'rgba(248,248,250,.70)'
    tools = [('pencil.tip',0),('rectangle',0),('circle',0),('line.diagonal',0),('arrow.up.right',1),('textformat',0),('checkerboard.rectangle',0),('eyedropper',0)]
    tb = ''.join(f'<span style="width:30px;height:28px;border-radius:8px;display:grid;place-items:center;{"background:"+v["accent"]+";color:#fff;" if on else ""}">{S(s,16)}</span>' for s,on in tools)
    body = f'''<div style="position:absolute;inset:0;background:url({v['wall']}) center/cover"></div>
<div style="position:absolute;left:120px;top:70px;border-radius:12px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.45)">{mini('browser',dk,760,480)}</div>
<div style="position:absolute;left:640px;top:240px;border-radius:12px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.45)">{mini('notes',dk,520,340)}</div>
<div style="position:absolute;inset:0;background:rgba(0,0,0,.34);clip-path:polygon(0 0,100% 0,100% 100%,0 100%,0 {sy}px,{sx}px {sy}px,{sx}px {sy+sh}px,{sx+sw}px {sy+sh}px,{sx+sw}px {sy}px,0 {sy}px)"></div>
<div data-m="sel" style="position:absolute;left:{sx}px;top:{sy}px;width:{sw}px;height:{sh}px;box-shadow:0 0 0 1px rgba(255,255,255,.9),0 0 0 2px rgba(0,0,0,.25)"></div>
''' + ''.join(f'<div style="position:absolute;left:{x-4}px;top:{y-4}px;width:8px;height:8px;border-radius:4px;background:#fff;box-shadow:0 0 0 .5px rgba(0,0,0,.4)"></div>' for x in (sx,sx+sw//2,sx+sw) for y in (sy,sy+sh//2,sy+sh) if not (x==sx+sw//2 and y==sy+sh//2)) + f'''
<div data-m="size" style="position:absolute;left:{sx+sw}px;transform:translateX(-100%);top:{sy+sh+8}px;font-size:11px;font-weight:600;color:#fff;background:rgba(0,0,0,.6);padding:3px 8px;border-radius:6px">1240 × 760 px</div>
<svg style="position:absolute;left:{sx}px;top:{sy}px" width="{sw}" height="{sh}"><rect x="330" y="150" width="230" height="110" rx="8" fill="none" stroke="{red}" stroke-width="4"/><path d="M110 300 L322 210" stroke="{red}" stroke-width="5" stroke-linecap="round"/><path d="M322 210 L297 209 M322 210 L306 229" stroke="{red}" stroke-width="5" stroke-linecap="round"/>
<text x="70" y="335" style="font-family:'Segoe UI Variable Text'" font-size="22" font-weight="600" fill="{red}">aqui</text></svg>
<div data-m="markup" class="glass" style="position:absolute;left:{sx+sw//2}px;transform:translateX(-50%);top:{sy-56}px;height:40px;border-radius:20px;display:flex;align-items:center;gap:2px;padding:0 6px;color:{t1};background:{glass}">{tb}
 <span style="width:.5px;height:20px;background:{v['sep']};margin:0 4px"></span>
 <span style="width:20px;height:20px;border-radius:10px;background:{red};box-shadow:0 0 0 2px {glass},0 0 0 3px {v['t3']};margin:0 6px"></span>
 <span style="width:.5px;height:20px;background:{v['sep']};margin:0 4px"></span>
 <span style="width:30px;display:grid;place-items:center">{S('arrow.uturn.backward',15)}</span><span style="width:30px;display:grid;place-items:center;color:{v['t3']}">{S('arrow.uturn.forward',15)}</span>
 <span style="width:.5px;height:20px;background:{v['sep']};margin:0 4px"></span>
 <span style="width:30px;display:grid;place-items:center">{S('doc.on.doc',15)}</span><span style="width:30px;display:grid;place-items:center">{S('pin',15)}</span><span style="width:30px;display:grid;place-items:center">{S('square.and.arrow.down',15)}</span>
 <span class="btn pri" data-m="btn" style="margin-left:4px">OK</span></div>
<div data-m="hud" class="glass" style="position:absolute;left:50%;transform:translateX(-50%);bottom:34px;height:54px;border-radius:16px;display:flex;align-items:center;gap:4px;padding:0 10px;color:{t1};background:{glass}">
 <span style="width:34px;height:34px;display:grid;place-items:center;color:{t2}">{S('xmark',13)}</span>
 <span style="width:.5px;height:28px;background:{v['sep']};margin:0 4px"></span>
 <span style="width:42px;height:38px;border-radius:9px;display:grid;place-items:center">{S('display',22)}</span>
 <span style="width:42px;height:38px;border-radius:9px;display:grid;place-items:center">{S('macwindow',22)}</span>
 <span style="width:42px;height:38px;border-radius:9px;display:grid;place-items:center;background:{'rgba(255,255,255,.16)' if dk else 'rgba(0,0,0,.08)'}">{S('rectangle.dashed',22)}</span>
 <span style="width:42px;height:38px;border-radius:9px;display:grid;place-items:center">{S('text.viewfinder',22)}</span>
 <span style="width:.5px;height:28px;background:{v['sep']};margin:0 4px"></span>
 <span class="btn txt" data-m="btn">Opções {S('chevron.up.chevron.down',9)}</span>
 <span class="btn pri" data-m="btn" style="margin-left:4px">Capturar</span>
</div>'''
    return page(v, W, H, body)

def componentes(v, W, H):
    dk = v['dark']; t1=v['t1']; t2=v['t2']
    def b(lbl, cls=''): return f'<span class="btn {cls}" data-m="btn">{lbl}</span>'
    states = [('Normal',''),('Hover','hover'),('Pressionado','press'),('Foco','focus'),('Desabilitado','dis')]
    head = ''.join(f'<div style="color:{t2};font-size:11px;font-weight:600">{n}</div>' for n,_ in states)
    rows = ''
    for nome, cls, lbl in [('Primário','pri','Conectar'),('Secundário','','Parear por Perto…'),('Só-texto','txt','Cancelar')]:
        rows += f'<div style="color:{t2};font-size:12px;align-self:center">{nome}</div>' + ''.join(f'<div>{b(lbl, cls+" "+st)}</div>' for _,st in states)
    keys = '<span class="kbd"><kbd>Alt</kbd><kbd>Tab</kbd></span><span class="kbd"><kbd>Enter</kbd> abrir</span><span class="kbd"><kbd>Espaço</kbd> visualizar</span><span class="kbd"><kbd>Ctrl+C</kbd> copiar</span><span class="kbd"><kbd>Esc</kbd> fechar</span>'
    sec = lambda t: f'<div class="sec" style="margin-left:0">{t}</div>'
    nb = 'rgba(255,255,255,.06)' if dk else 'rgba(0,0,0,.04)'
    nop = (f'<div data-m="noperm" style="width:240px;height:150px;border-radius:10px;background:{nb};box-shadow:inset 0 0 0 .5px {v["sep"]};display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;text-align:center;padding:12px">'
           f'<span class="tile" style="width:32px;height:32px;border-radius:8px;background:#1e1e1e">{S("macwindow",16,"#fff")}</span><b style="font-size:12px">Visual Studio Code</b>'
           f'<span style="font-size:11px;color:{t2};line-height:1.35">Janela protegida pelo Windows.<br>O conteúdo não pode ser capturado.</span></div>')
    pc_row = f'<div class="row"><span class="tile" style="width:28px;height:28px;border-radius:7px;background:{v["field"]};color:{t1}">{S("pc",17)}</span><div class="lbl">Meu Mac<small>macOS · à direita deste PC</small></div><span class="muted">Conectado</span></div>'
    body = (f'<div style="position:absolute;inset:0;background:url({v["wall"]}) center/cover"></div>'
      f'<div class="win key" style="left:40px;top:30px;width:{W-80}px;height:{H-60}px;display:block;padding:24px 32px;overflow:hidden">'
      f'<div style="display:flex;align-items:baseline;gap:12px"><b style="font-size:17px">Botões de vidro</b><span style="color:{t2}">componente único · 28 px de altura · padding 0 14 · raio 14 · 13 px peso 500</span></div>'
      + sec('Variantes × estados') +
      f'<div class="grp" style="padding:16px;display:grid;grid-template-columns:96px repeat(5,1fr);gap:12px 16px;align-items:center"><div></div>{head}{rows}</div>'
      '<div style="display:grid;grid-template-columns:1fr 1fr;gap:24px"><div>'
      + sec('Keycaps de vidro') + f'<div class="grp" style="padding:12px;display:flex;flex-wrap:wrap;gap:12px 16px;color:{t2};font-size:12px">{keys}</div>'
      + sec('Ações sob uma lista: dentro do cartão, rentes à coluna') +
      f'<div class="grp">{pc_row}<div class="row foot" style="justify-content:flex-end;min-height:52px">{b("Digitar Código…")}{b("Parear por Perto…")}</div></div></div><div>'
      + sec('Sobre conteúdo: blur do que está atrás') +
      f'<div style="height:116px;border-radius:12px;background:url(img/th-browser.jpg) 0 -40px/640px auto;display:flex;align-items:center;justify-content:center;gap:12px">{b("Copiar")}{b("Salvar…")}{b("Capturar","pri")}</div>'
      + sec('Reduzir transparência / Alto contraste') +
      f'<div style="display:flex;gap:12px"><div class="grp solid" style="flex:1;padding:12px;display:flex;gap:8px;justify-content:center;margin:0">{b("Renomear…")}{b("OK","pri")}{b("Cancelar","txt")}</div>'
      f'<div class="hc" style="flex:1;padding:12px;display:flex;gap:8px;justify-content:center;background:#000;border-radius:12px;box-shadow:0 0 0 1px #fff">{b("Renomear…")}{b("OK","pri")}{b("Cancelar","txt")}</div></div></div></div>'
      + sec('Miniaturas: conteúdo real, recortado, proporção mantida / sem permissão') +
      f'<div style="display:flex;gap:16px;align-items:flex-start"><div style="border-radius:10px;overflow:hidden;box-shadow:0 0 0 .5px {v["sep"]}">{mini("code",dk,240,150)}</div>'
      f'<div style="border-radius:10px;overflow:hidden;box-shadow:0 0 0 .5px {v["sep"]}">{mini("sheet",dk,240,150)}</div>{nop}'
      f'<div style="flex:1;color:{t2};font-size:12px;line-height:1.5;padding-top:4px">A miniatura mostra a área de conteúdo da janela (sem barra de título vazia), com a proporção mantida e nitidez a 2x. Sem permissão: ícone, nome e aviso. A permissão nunca é contornada.</div></div>'
      '</div>')
    return page(v, W, H, body)

for dark in (False, True):
    v = css(dark); suf = 'dark' if dark else 'light'
    open(f'{OUT}/win-overview-{suf}.html','w').write(window(v,980,700,40,30,900,640,'Visão Geral','Visão Geral',overview(v)))
    c, menu = appearance(v)
    open(f'{OUT}/win-aparencia-{suf}.html','w').write(window(v,980,700,40,30,900,640,'Aparência e Idioma','Aparência e Idioma',c).replace('<div class="win key">', '<div class="win key">' + menu, 1))
    open(f'{OUT}/win-timeline-{suf}.html','w').write(timeline(v,1440,900))
    open(f'{OUT}/win-captura-{suf}.html','w').write(capture(v,1440,900))
    open(f'{OUT}/win-botoes-{suf}.html','w').write(componentes(v,1280,760))
print('ok')
