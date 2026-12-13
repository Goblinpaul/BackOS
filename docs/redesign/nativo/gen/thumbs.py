# Conteudo ficticio (sem dados pessoais) que imita a area de conteudo REAL de janelas,
# para as miniaturas de Janelas/Captura. Sem barra de titulo vazia (recorte de conteudo).
import sys, os, html
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
F = "font-family:'IBM Plex Sans',sans-serif"
M = "font-family:'Fira Code','IBM Plex Mono',monospace"
def page(body, bg='#fff'):
    return f'<!doctype html><meta charset=utf-8><style>*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:1280px;height:800px;overflow:hidden;background:{bg}}}</style><body style="{F}">{body}</body>'
code_lines = '''from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class Captura:
    """Uma captura guardada no historico local."""
    caminho: str
    criada_em: datetime
    largura: int
    altura: int
    origem: str = "este computador"
    marcacoes: list = field(default_factory=list)

    def proporcao(self) -> float:
        return self.largura / max(1, self.altura)


class Historico:
    def __init__(self, limite: int = 200):
        self.limite = limite
        self._itens: list[Captura] = []

    def adicionar(self, cap: Captura) -> None:
        self._itens.insert(0, cap)
        del self._itens[self.limite:]

    def recentes(self, n: int = 12) -> list[Captura]:
        if n <= 0:
            return []
        return self._itens[:n]
'''.split('\n')
import re
KW = r'\b(from|import|class|def|return|if|self|None|del|for|in|int|str|float|list)\b'
def hl(l):
    l = html.escape(l)
    l = re.sub(r'(&quot;.*?&quot;)', r'<span style="color:#ce9178">\1</span>', l)
    l = re.sub(KW, r'<span style="color:#c586c0">\1</span>', l)
    l = re.sub(r'(@\w+)', r'<span style="color:#dcdcaa">\1</span>', l)
    l = re.sub(r'\b(\d+)\b', r'<span style="color:#b5cea8">\1</span>', l)
    return l
files = ['core', '  history.py', '  timeline.py', '  capture.py', 'win_app', '  main.py', '  ui_nativo.py', 'mac_app', '  app.py', 'tests', '  test_history.py']
side = ''.join(f'<div style="padding:5px 16px;color:{"#fff" if "history" in f else "#bbb"};{"background:#37373d;" if "history" in f else ""}white-space:pre">{f}</div>' for f in files)
code = ''.join(f'<div style="display:flex;white-space:pre"><span style="width:46px;text-align:right;color:#6e7681;padding-right:16px">{i+1}</span><span>{hl(l)}</span></div>' for i,l in enumerate(code_lines))
open(f'{OUT}/code.html','w').write(page(f'''<div style="display:flex;height:800px;font-size:15px">
<div style="width:250px;background:#252526;padding-top:12px;font-size:14px">{side}</div>
<div style="flex:1;background:#1e1e1e;color:#d4d4d4;{M};font-size:15.5px;line-height:25px">
<div style="height:38px;background:#2d2d2d;display:flex;font-size:13px;{F}"><span style="padding:10px 18px;background:#1e1e1e;color:#fff">history.py</span><span style="padding:10px 18px;color:#999">timeline.py</span></div>
<div style="padding-top:8px">{code}</div></div></div>''','#1e1e1e'))
open(f'{OUT}/browser.html','w').write(page(f'''<div style="height:52px;background:#f3f3f3;display:flex;align-items:center;gap:12px;padding:0 20px;border-bottom:1px solid #ddd">
<span style="flex:1;height:32px;border-radius:16px;background:#fff;border:1px solid #ddd;display:flex;align-items:center;padding:0 16px;color:#555;font-size:14px">noticias.exemplo.com/ciencia/telescopio</span></div>
<div style="display:flex;gap:40px;padding:36px 80px">
<div style="flex:1"><div style="color:#b3261e;font-weight:700;font-size:14px;letter-spacing:.06em">CIÊNCIA</div>
<h1 style="font-family:'IBM Plex Serif',serif;font-size:44px;line-height:1.12;margin:12px 0 16px;color:#111">Telescópio registra a imagem mais nítida já feita de uma nebulosa próxima</h1>
<div style="color:#666;font-size:15px;margin-bottom:20px">Por Redação · 22 de novembro · 4 min de leitura</div>
<div style="height:300px;border-radius:10px;background:radial-gradient(circle at 40% 45%,#ffd27a 0,#ff7a59 18%,#7b2ff7 42%,#14143a 75%)"></div>
<p style="font-size:18px;line-height:1.6;color:#222;margin-top:20px">As novas observações mostram filamentos de gás e poeira com detalhes inéditos, segundo a equipe responsável pelo instrumento.</p></div>
<div style="width:300px;font-size:15px;color:#333"><div style="font-weight:700;margin-bottom:12px">Mais lidas</div>
{''.join(f'<div style="padding:12px 0;border-top:1px solid #e5e5e5"><b style="color:#b3261e;margin-right:8px">{i}</b>{t}</div>' for i,t in enumerate(['Como a chuva desta semana afeta as represas','Seis receitas rápidas para o fim de semana','Por que os satélites ficaram mais baratos','O que muda no calendário escolar de 2027','Guia: trilhas fáceis perto da capital'],1))}</div></div>'''))
hdr = ['Mês','Receita','Custos','Resultado','Meta','%']
rows = [('Jan',42100,31800),('Fev',39850,30900),('Mar',45300,32750),('Abr',47120,33010),('Mai',44980,32600),('Jun',51240,34880),('Jul',49870,35120),('Ago',53400,36250),('Set',52110,35990),('Out',55780,37400),('Nov',57020,38110),('Dez',61400,40250)]
def br(n): return f'{n:,.0f}'.replace(',','.')
trs = ''.join(f'<tr><td>{m}</td><td>R$ {br(a)}</td><td>R$ {br(b)}</td><td style="color:{"#107c41"}">R$ {br(a-b)}</td><td>R$ {br(12000)}</td><td>{(a-b)/120:.0f}%</td></tr>' for m,a,b in rows)
bars = ''.join(f'<div style="flex:1;background:#107c41;opacity:.85;height:{(a-b)/230:.0f}px;border-radius:3px 3px 0 0"></div>' for m,a,b in rows)
open(f'{OUT}/sheet.html','w').write(page(f'''<div style="height:46px;background:#107c41;color:#fff;display:flex;align-items:center;gap:28px;padding:0 20px;font-size:14px"><b>Página Inicial</b><span>Inserir</span><span>Fórmulas</span><span>Dados</span><span>Exibir</span></div>
<div style="height:34px;border-bottom:1px solid #ddd;display:flex;align-items:center;padding:0 12px;font-size:14px;color:#444;{M}">D14 &nbsp; fx &nbsp; =B14-C14</div>
<div style="display:flex;gap:24px;padding:16px">
<table style="border-collapse:collapse;font-size:14.5px;width:760px">{"<tr>"+"".join(f'<th style="background:#e9f3ed;border:1px solid #d0d7d2;padding:7px 10px;text-align:left">{h}</th>' for h in hdr)+"</tr>"}{trs}</table>
<div style="flex:1;border:1px solid #ddd;border-radius:8px;padding:16px"><div style="font-weight:600;font-size:15px;margin-bottom:12px">Resultado mensal 2027</div><div style="display:flex;align-items:flex-end;gap:8px;height:420px;border-bottom:1px solid #ccc">{bars}</div></div></div>
<style>td{{border:1px solid #e1e1e1;padding:7px 10px}}</style>'''))
notes = ['Roteiro do vídeo','Lista de compras','Ideias para o app','Viagem de dezembro','Livros para ler']
nl = ''.join(f'<div style="padding:14px 18px;border-radius:8px;{"background:#f5d36b;" if i==0 else ""}margin:0 8px 4px"><b style="font-size:15px">{t}</b><div style="color:#6b6b6b;font-size:13px;margin-top:4px">{d}</div></div>' for i,(t,d) in enumerate(zip(notes,['Hoje 14:02','Ontem','Sexta','12/11','03/11'])))
open(f'{OUT}/notes.html','w').write(page(f'''<div style="display:flex;height:800px">
<div style="width:330px;background:#f2f2f0;padding-top:20px">{nl}</div>
<div style="flex:1;padding:40px 60px;color:#222"><div style="color:#999;font-size:13px;text-align:center;margin-bottom:20px">22 de novembro de 2026 às 14:02</div>
<h1 style="font-size:32px;margin-bottom:18px">Roteiro do vídeo</h1>
<div style="font-size:18px;line-height:1.7">1. Abertura: mostrar o mouse passando do PC para o Mac<br>2. Copiar um texto no PC e colar no Mac<br>3. Abrir a tela Janelas e achar a captura de ontem<br>4. Marcação: seta, retângulo e texto<br>5. Fechamento com o atalho de teclado<br><br><b>Duração alvo:</b> 3 minutos<br><b>Trilha:</b> instrumental leve</div></div></div>'''))
lay = ''.join(f'<div style="padding:8px 16px;color:#ccc;font-size:14px;{"background:#3a3a3a;" if i==2 else ""}">{t}</div>' for i,t in enumerate(['Capa 12','  Fundo','  Título','  Subtítulo','  Logo','Capa 11','Capa 10']))
open(f'{OUT}/design.html','w').write(page(f'''<div style="display:flex;height:800px;background:#1e1e1e">
<div style="width:220px;background:#2c2c2c;padding-top:16px">{lay}</div>
<div style="flex:1;display:grid;place-items:center"><div style="width:620px;height:350px;border-radius:6px;background:linear-gradient(135deg,#ff6b6b,#845ef7);box-shadow:0 0 0 2px #0d99ff;position:relative;padding:40px;color:#fff">
<div style="font-size:16px;font-weight:600;opacity:.85">EPISÓDIO 12</div><div style="font-size:54px;font-weight:800;line-height:1.05;margin-top:12px">Um teclado,<br>dois computadores</div>
<div style="position:absolute;right:40px;bottom:36px;font-size:15px;opacity:.9">WindowsOS</div></div></div>
<div style="width:250px;background:#2c2c2c;color:#ddd;font-size:13px;padding:16px">{''.join(f'<div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #3a3a3a"><span style="color:#999">{a}</span><span>{b}</span></div>' for a,b in [('X','320'),('Y','180'),('L','1280'),('A','720'),('Raio','12'),('Fonte','Inter 54'),('Peso','ExtraBold')])}</div></div>''','#1e1e1e'))
print('ok')
