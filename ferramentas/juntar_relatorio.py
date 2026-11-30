"""Junta o relatório da equipe (seções 1 a 5) com o capítulo 6, a seção 7 e as referências.
Uso: python3 merge.py equipe.docx capitulo6_completo.docx saida.docx
"""
import copy, re, sys
import docx
from docx.oxml.ns import qn
from docxcompose.composer import Composer

src, ch6, out = sys.argv[1:4]
d = docx.Document(src)
body = d.element.body
W = lambda t: qn('w:' + t)
log = []

def text_of(el):
    return ''.join(t.text or '' for t in el.iter(W('t')))

def paras():
    return d.paragraphs

def find_para(start=None, contains=None, nth=0):
    hits = [p for p in paras() if (start and p.text.lstrip().startswith(start)) or (contains and contains in p.text)]
    return hits[nth] if len(hits) > nth else None

def replace_in_para(p, old, new):
    """Troca texto mesmo quando ele está quebrado em vários runs."""
    runs = [r for r in p.runs]
    full = ''.join(r.text for r in runs)
    i = full.find(old)
    if i < 0:
        return False
    pos = 0; first = None
    for r in runs:
        a, b = pos, pos + len(r.text); pos = b
        if b <= i or a >= i + len(old):
            continue
        s, e = max(i, a) - a, min(i + len(old), b) - a
        if first is None:
            r.text = r.text[:s] + new + r.text[e:]; first = r
        else:
            r.text = r.text[:s] + r.text[e:]
    return True

def fix_text(old, new, nth=0, why=''):
    hits = [p for p in paras() if old in p.text]
    if len(hits) <= nth:
        log.append(f'NÃO ENCONTRADO: {old!r}'); return
    replace_in_para(hits[nth], old, new); log.append(why or f'{old!r} -> {new!r}')

ref_body = find_para(start='Para uma melhor organização do projeto')   # parágrafo de corpo de referência

def body_para_after(anchor_el, txt):
    """Novo parágrafo de corpo (mesma formatação do texto normal) logo depois de anchor_el."""
    newp = copy.deepcopy(ref_body._p)
    for r in newp.findall(W('r'))[1:]:
        newp.remove(r)
    r0 = newp.find(W('r'))
    for t in r0.findall(W('t')):
        r0.remove(t)
    t = copy.deepcopy(ref_body._p.find(W('r')).find(W('t'))); t.text = txt; t.set(qn('xml:space'), 'preserve'); r0.append(t)
    anchor_el.addnext(newp)
    return newp

def split_at_break(p, make_heading_from=None):
    """Separa o que vem depois do <w:br/> do parágrafo p. Retorna o texto removido."""
    el = p._p; seen = False; moved = []
    for r in list(el.findall(W('r'))):
        if seen:
            moved.append(text_of(r)); el.remove(r); continue
        br = r.find(W('br'))
        if br is not None:
            seen = True
            # o que estiver depois do br no mesmo run
            after = False; tail = []
            for ch in list(r):
                if ch is br:
                    after = True; r.remove(ch); continue
                if after:
                    if ch.tag == W('t'):
                        tail.append(ch.text or '')
                    r.remove(ch)
            moved.insert(0, ''.join(tail))
    return ''.join(moved).replace('\t', '').strip()

# ---------------------------------------------------------------- 1. retirar o modelo do capítulo 6 em diante
els = list(body)
cut = next(i for i, e in enumerate(els) if text_of(e).startswith('6. Projeto Detalhado'))
for e in els[cut:]:
    if e.tag == W('sectPr'):
        continue
    body.remove(e)
log.append('Removidos o modelo do capítulo 6, o modelo da seção 7, as orientações de formatação, as referências de exemplo e o Anexo A do modelo.')

# ---------------------------------------------------------------- 2. correções estruturais
p = find_para(start='Para o desenvolvimento deste projeto, optou-se')
if p is not None:
    newp = body_para_after(p._p, p.text.strip()); p._p.getparent().remove(p._p)
    log.append('3.5: texto que estava formatado como título passou a texto normal.')

p = find_para(start='3.10. Definir indicadores de desempenho')
if p is not None:
    rest = split_at_break(p)
    body_para_after(p._p, rest)
    log.append('3.10: título separado do primeiro parágrafo (estavam no mesmo parágrafo).')

p = find_para(contains='a meta de 3 modelos implica um molde')
if p is not None:
    rest = split_at_break(p)
    h = copy.deepcopy(find_para(start='4.4. Definir especificações-meta')._p)
    for r in h.findall(W('r'))[1:]:
        h.remove(r)
    r0 = h.find(W('r'))
    for t in r0.findall(W('t'))[1:]:
        r0.remove(t)
    r0.find(W('t')).text = rest
    p._p.addnext(h)
    log.append('4.5: título separado do último item da lista da seção 4.4.')

# lista da seção 5.9 recomeçando em 1
items = [find_para(start='Aba de acionamento até a borda lateral'), find_para(start='Trilhos fechados nas duas pontas')]
if all(items):
    numbering = d.part.numbering_part.element
    old_id = items[0]._p.pPr.numPr.numId.val
    absid = [n for n in numbering.findall(W('num')) if n.get(W('numId')) == str(old_id)][0].find(W('abstractNumId')).get(W('val'))
    new_id = str(max(int(n.get(W('numId'))) for n in numbering.findall(W('num'))) + 1)
    num = numbering.makeelement(W('num'), {W('numId'): new_id})
    a = num.makeelement(W('abstractNumId'), {W('val'): absid}); num.append(a)
    o = num.makeelement(W('lvlOverride'), {W('ilvl'): '0'}); so = o.makeelement(W('startOverride'), {W('val'): '1'}); o.append(so); num.append(o)
    numbering.append(num)
    for it in items:
        it._p.pPr.numPr.numId.val = int(new_id)
    log.append('5.9: lista das duas melhorias recomeça em 1 (aparecia como 10 e 11).')

# ---------------------------------------------------------------- 3. correções de texto
fix_text('A Tabela 6 detalha o fluxo', 'A Tabela 3 detalha o fluxo', why='3.11: referência à tabela do plano de comunicação corrigida (Tabela 6 -> Tabela 3).')
fix_text('orçado em R$ 15.000,00', 'orçado em R$ 25.000,00', why='3.12.2: valor do molde alinhado com as seções 3.8 e 3.14 (R$ 15.000,00 -> R$ 25.000,00).')
fix_text('Gantt. Custo por unidade: os autores (2026).', 'Custo por unidade. FONTE: os autores (2026).', why='3.8: legenda da Figura 7 corrigida (dizia "Gantt").')
fix_text('Figura 8: Fluxo de caixa', 'Figura 11: Fluxo de caixa', why='3.9: Figura 8 estava repetida; o fluxo de caixa passou a Figura 11 (número que faltava).')
fix_text('Tabela 1:Riscos', 'Tabela 1: Riscos', why='3.7: espaço na legenda da Tabela 1.')
fix_text('com 3 respostas externas', 'com 9 respostas externas', why='4.5: número de respostas atualizado para a pesquisa nova (3 -> 9).')
p = find_para(start='A ideia de distribuir o desgaste da microfibra')
if p is not None and not p.text.rstrip().endswith('.'):
    p.runs[-1].text = p.runs[-1].text.rstrip() + '.'; log.append('5.9: ponto final no último parágrafo.')

# ---------------------------------------------------------------- 4. legendas de tabela acima das tabelas (modelo da disciplina / ABNT)
moved = 0
for tbl in list(body.iter(W('tbl'))):
    nxt = tbl.getnext()
    while nxt is not None and nxt.tag == W('p') and not text_of(nxt).strip():
        nxt = nxt.getnext()
    if nxt is not None and nxt.tag == W('p') and re.match(r'\s*Tabela \d+', text_of(nxt)):
        tbl.addprevious(nxt)
        pPr = nxt.find(W('pPr'))
        if pPr is None:
            pPr = nxt.makeelement(W('pPr'), {}); nxt.insert(0, pPr)
        jc = pPr.find(W('jc'))
        if jc is None:
            jc = pPr.makeelement(W('jc'), {})
            after = [pPr.find(W(t)) for t in ('textDirection', 'textAlignment', 'outlineLvl', 'rPr', 'sectPr')]
            after = [x for x in after if x is not None]
            after[0].addprevious(jc) if after else pPr.append(jc)
        jc.set(W('val'), 'center'); moved += 1
        if pPr.find(W('keepNext')) is None:
            ps = pPr.find(W('pStyle'))
            kn = pPr.makeelement(W('keepNext'), {})
            ps.addnext(kn) if ps is not None else pPr.insert(0, kn)
log.append(f'Legendas de {moved} tabelas movidas para cima das tabelas e centralizadas, como pede o modelo da disciplina.')

# ---------------------------------------------------------------- 5. anexar capítulo 6, seção 7, referências e apêndice
comp = Composer(d)
comp.append(docx.Document(ch6))
comp.save(out)

# ---------------------------------------------------------------- 6. apêndice em paisagem; numeração de páginas contínua
d2 = docx.Document(out); b2 = d2.element.body
for sp in b2.iter(W('sectPr')):
    pn = sp.find(W('pgNumType'))
    if pn is not None and sp is not b2[-1]:
        sp.remove(pn)
last = b2[-1]
pg = last.find(W('pgSz')); pg.set(W('w'), '16840'); pg.set(W('h'), '11907'); pg.set(W('orient'), 'landscape')
mar = last.find(W('pgMar'))
for k in ('top', 'bottom', 'left', 'right'):
    mar.set(W(k), '1134')
d2.save(out)
print('\n'.join('- ' + l for l in log))
