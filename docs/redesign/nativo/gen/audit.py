import json,sys,glob,os
def audit(f):
    o=json.load(open(f)); out=[]; A=out.append
    if 'win' in o:
        W=o['win']; side=o['side']; mainx=side['r']
        g=o['grp']; 
        if g:
            gx=min(x['x'] for x in g); gr=max(x['r'] for x in g)
            A(f"conteudo: margem esq {gx-mainx:.0f}px, dir {W['r']-gr:.0f}px")
            if abs((gx-mainx)-(W['r']-gr))>0.5: A("  DESALINHADO: margens esquerda/direita do conteudo diferentes")
            if (gx-mainx)%8: A(f"  FORA DA GRADE 8: margem do conteudo {gx-mainx:.0f}")
        if o['navcap'] and g: 
            d=o['navcap'][0]['x']-gx; A(f"toolbar: capsula x-{'' if d<0 else '+'}{d:.0f}px da coluna dos cartoes"); 
            if abs(d)>0.5: A("  DESALINHADO: toolbar fora da coluna do conteudo")
        if o['h1'] and g: A(f"titulo h1 x={o['h1'][0]['x']-mainx:.0f} (cartoes {gx-mainx:.0f})")
        for s in o['sec']:
            d=s['box']['x']-gx
            if abs(d-12)>0.5: A(f"  DESALINHADO: secao '{s['t']}' em +{d:.0f}px da borda do cartao (texto das linhas em +12)")
        # rows
        for rw in o['rows']:
            cy=rw['box']['cy']
            for k in rw['kids']:
                if abs(k['box']['cy']-cy)>1.0 and k['box']['h']<rw['box']['h']-4:
                    A(f"  DESALINHADO vertical: '{rw['lbl']}' filho {k['cls'][:12]} centro {k['box']['cy']-cy:+.1f}px")
            if rw['box']['h']%4: A(f"  FORA DA GRADE 4: linha '{rw['lbl']}' altura {rw['box']['h']}")
        # sidebar
        tiles=[i['tile']['cx'] for i in o['items']]
        si=o['search'][0]['icon']['cx'] if o['search'] and o['search'][0]['icon'] else None
        ac=o['acct'][0]['cx'] if o['acct'] else None
        A(f"sidebar: centro icones itens {tiles[0]-side['x']:.0f}, busca {si-side['x'] if si else 0:.0f}, app {ac-side['x'] if ac else 0:.0f}; padding lateral {o['items'][0]['box']['x']-side['x']:.0f}/{side['r']-o['items'][0]['box']['r']:.0f}")
        if si and abs(si-tiles[0])>0.5: A("  DESALINHADO: icone da busca fora da coluna dos icones da sidebar")
        if ac and abs(ac-tiles[0])>0.5: A("  DESALINHADO: icone do app (status) fora da coluna dos icones")
        if len(set(round(i['box']['h']) for i in o['items']))>1: A("  itens sidebar com alturas diferentes")
        for b in o['btnrow']:
            if g and abs(b['box']['r']-gr)>0.5: A("  DESALINHADO: botoes fora da borda direita dos cartoes")
    dm=o.get('dm',{})
    if 'wthumb' in dm:
        ws=sorted(set((x['w'],x['h']) for x in dm['wthumb'])); A(f"timeline: tamanhos das miniaturas de janela {ws}")
        if len(ws)>1: A("  DESALINHADO: miniaturas de janela em tamanhos diferentes (grade nao uniforme)")
        xs=sorted(x['x'] for x in dm['win']); rows={}
        for x in dm['win']: rows.setdefault(round(x['y']),[]).append(x)
        for y,rr in rows.items():
            rr=sorted(rr,key=lambda a:a['x']); gaps=[round(rr[i+1]['x']-rr[i]['r']) for i in range(len(rr)-1)]
            A(f"  linha y={y}: {len(rr)} itens, gaps {gaps}")
        firstx=min(x['x'] for x in dm['wthumb']); hx=dm['hdr'][0]['x']
        A(f"  cabecalho 'Janelas abertas' x={hx:.0f} vs 1a miniatura x={firstx:.0f}")
        if abs(hx-firstx)>0.5: A("  DESALINHADO: cabecalho fora da coluna da grade")
        cp=dm['cappanel'][0]; caps=dm['cap']; cr=max(c['r'] for c in caps)
        A(f"  capturas: {len(caps)} x {caps[0]['w']:.0f}x{caps[0]['h']:.0f}; sobra a direita do painel {cp['r']-cr:.0f}px, esquerda {caps[0]['x']-cp['x']:.0f}px")
        if abs((cp['r']-cr)-(caps[0]['x']-cp['x']))>1: A("  DESALINHADO: faixa de capturas nao preenche/centraliza no painel")
        tb=dm['topbar'][0]; A(f"  barra topo centro {tb['cx']:.0f} vs tela {o['W']/2:.0f}")
        if 'title' in dm:
            t=dm['title'][0]; A(f"  titulo 'Janelas' x={t['x']:.0f} vs 1a miniatura x={firstx:.0f}; centro y {t['cy']:.0f} vs barra topo {tb['cy']:.0f}")
            if abs(t['x']-firstx)>0.5: A("  DESALINHADO: titulo Janelas fora da coluna da grade")
            if abs(t['cy']-tb['cy'])>0.5: A("  DESALINHADO: titulo Janelas fora da linha da barra do topo")
            if t['r']>tb['x']-8: A("  DESALINHADO: titulo Janelas encosta na barra do topo")
        else: A("  FALTA: titulo Janelas")
        if abs(tb['cx']-o['W']/2)>1: A("  DESALINHADO: barra superior fora do centro")
        h=dm['hints'][0]; 
        if abs(h['cx']-o['W']/2)>1: A(f"  DESALINHADO: barra de teclas fora do centro ({h['cx']-o['W']/2:+.0f})")
    if 'hud' in dm:
        h=dm['hud'][0]; s=dm['sel'][0]; m=dm['markup'][0]; z=dm['size'][0]
        A(f"captura: HUD centro {h['cx']-o['W']/2:+.0f}px do centro da tela; Marcacao centro {m['cx']-s['cx']:+.0f}px do centro da selecao; etiqueta tamanho borda dir {z['r']-s['r']:+.0f}px da selecao; distancia Marcacao->selecao {s['y']-m['b']:.0f}px")
        if abs(h['cx']-o['W']/2)>1: A("  DESALINHADO: HUD fora do centro")
        if abs(m['cx']-s['cx'])>1: A("  DESALINHADO: barra de Marcacao nao centralizada na selecao")
        if abs(z['r']-s['r'])>1: A("  DESALINHADO: etiqueta de tamanho nao encostada na borda direita da selecao")
    return out
for f in sorted(glob.glob(sys.argv[1]+'/*.json')):
    print('##',os.path.basename(f)[:-5]); print('\n'.join(audit(f)))
