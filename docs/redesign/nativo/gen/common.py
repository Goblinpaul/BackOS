# Mini janelas falsas (CSS) para miniaturas de Janelas.
def mini(kind, dark=True, w=320, h=210, title=''):
    # Miniatura com CONTEUDO REAL da janela (recorte da area de conteudo, sem barra de titulo vazia),
    # proporcao preservada (fontes 16:10, 1280x800 = nitida a 2x ate 640 px de largura).
    REAL = {'browser':'th-browser','code':'th-code','notes':'th-notes','design':'th-design','sheet':'th-sheet','refmac':'th-ajustes-mac','refwin':'th-ajustes-win'}
    if kind in REAL:
        return f'<div style="width:{w}px;height:{h}px;background:#000 url(img/{REAL[kind]}.jpg) top center/cover;image-rendering:auto"></div>'
    bg = '#1e1e1e' if dark else '#ffffff'
    fg = 'rgba(255,255,255,.75)' if dark else 'rgba(0,0,0,.7)'
    ln = 'rgba(255,255,255,.18)' if dark else 'rgba(0,0,0,.12)'
    if kind == 'browser':
        body = f'''<div style="height:22px;background:{'#2b2b2d' if dark else '#ececec'};display:flex;align-items:center;gap:6px;padding:0 8px">
        <i style="width:6px;height:6px;border-radius:3px;background:#ff5f57"></i><i style="width:6px;height:6px;border-radius:3px;background:#febc2e"></i><i style="width:6px;height:6px;border-radius:3px;background:#28c840"></i>
        <span style="flex:1;margin:0 30px;height:12px;border-radius:6px;background:{ln}"></span></div>
        <div style="height:46%;background:url(img/wall-a.jpg) center/cover"></div>
        <div style="padding:10px 14px"><div style="height:9px;width:62%;background:{fg};border-radius:2px;opacity:.8"></div>
        <div style="height:5px;width:90%;background:{ln};margin-top:8px;border-radius:2px"></div><div style="height:5px;width:84%;background:{ln};margin-top:5px;border-radius:2px"></div><div style="height:5px;width:70%;background:{ln};margin-top:5px;border-radius:2px"></div></div>'''
    elif kind == 'code':
        cols = ['#c586c0','#9cdcfe','#dcdcaa','#4ec9b0','#ce9178','#6a9955']
        rows = ''.join(f'<div style="display:flex;gap:5px;margin:4px 0 0 {8+(i%4)*10}px">' + ''.join(f'<i style="height:5px;width:{18+((i*7+j*13)%40)}px;background:{cols[(i+j)%6]};border-radius:2px;opacity:.85"></i>' for j in range(1+(i*3)%4)) + '</div>' for i in range(20))
        body = f'<div style="display:flex;height:100%"><div style="width:22%;background:#252526;padding-top:8px">' + ''.join(f'<div style="height:5px;width:{50+(i*17)%40}%;background:rgba(255,255,255,.18);margin:6px 8px;border-radius:2px"></div>' for i in range(12)) + f'</div><div style="flex:1;background:#1e1e1e;padding-top:6px">{rows}</div></div>'
        bg = '#1e1e1e'
    elif kind == 'notes':
        body = f'''<div style="display:flex;height:100%"><div style="width:30%;background:{'#262626' if dark else '#f2f2f2'};padding:10px 8px">''' + ''.join(f'<div style="padding:5px;border-radius:4px;{"background:#e8b631;" if i==1 else ""}margin-bottom:3px"><div style="height:5px;width:80%;background:{fg};opacity:.7;border-radius:2px"></div><div style="height:4px;width:55%;background:{ln};margin-top:4px;border-radius:2px"></div></div>' for i in range(6)) + f'''</div><div style="flex:1;padding:16px 18px"><div style="height:10px;width:55%;background:{fg};border-radius:2px"></div>''' + ''.join(f'<div style="height:5px;width:{70+(i*13)%28}%;background:{ln};margin-top:7px;border-radius:2px"></div>' for i in range(11)) + '</div></div>'
    elif kind == 'design':
        body = f'''<div style="display:flex;height:100%;background:{'#2c2c2c' if dark else '#f5f5f5'}"><div style="width:16%;background:{'#252525' if dark else '#fff'}"></div>
        <div style="flex:1;display:grid;place-items:center"><div style="width:70%;height:70%;background:linear-gradient(135deg,#ff6b6b,#845ef7);border-radius:6px;box-shadow:0 4px 14px rgba(0,0,0,.3);display:grid;place-items:center"><div style="width:40%;height:22%;background:rgba(255,255,255,.85);border-radius:3px"></div></div></div><div style="width:20%;background:{'#252525' if dark else '#fff'}"></div></div>'''
    elif kind == 'sheet':
        cells = ''.join(f'<div style="border:0.5px solid {ln};height:11px;{"background:#107c41;opacity:.5;" if (i%9==0) else ""}"></div>' for i in range(8*14))
        body = f'<div style="height:20px;background:#107c41"></div><div style="display:grid;grid-template-columns:repeat(8,1fr);padding:6px;background:{bg}">{cells}</div>'
    elif kind == 'photo':
        body = '<div style="height:100%;background:url(img/wall-b.jpg) center/cover"></div>'
    elif kind == 'refmac':
        body = '<div style="height:100%;background:url(img/ref-mac.png) top left/cover"></div>'
    elif kind == 'refwin':
        body = '<div style="height:100%;background:url(img/ref-win.png) top left/cover"></div>'
    else:
        body = ''
    return f'<div style="width:{w}px;height:{h}px;background:{bg};overflow:hidden">{body}</div>'
