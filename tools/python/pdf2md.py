#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = [
#   "pymupdf",
# ]
# ///
"""pdf2md.py - TeX/Computer-Modern PDF -> Markdown with LaTeX math.
Rebuilds Hungarian accents, sub/superscripts, fractions, roots, sums, matrices
from per-glyph geometry (PyMuPDF). Usage: pdf2md.py in.pdf out.md [first last]"""
import pymupdf, unicodedata, re, sys, collections, statistics, os

# ----------------------------------------------------------------- tables
ACC = {'´':'\u0301','¨':'\u0308','˝':'\u030B','`':'\u0300','ˆ':'\u0302','ˇ':'\u030C','˜':'\u0303','˙':'\u0307'}
SY = {'−':'-','·':'\\cdot ','∈':'\\in ','|':'|','√':'\\checkmark ','⇒':'\\Rightarrow ','≤':'\\le ','}':'\\}','{':'\\{',
 '∀':'\\forall ','⇐':'\\Leftarrow ','∞':'\\infty ','⟨':'\\langle ','⟩':'\\rangle ','∥':'\\| ','≥':'\\ge ',
 '∃':'\\exists ','→':'\\to ','∧':'\\wedge ','\\':'\\setminus ','×':'\\times ','⊆':'\\subseteq ','∋':'\\ni ',
 '•':'\\bullet ','∨':'\\vee ','∅':'\\emptyset ','◦':'\\circ ','¬':'\\neg ','∩':'\\cap ','±':'\\pm ','⊂':'\\subset ',
 '∪':'\\cup ','⊥':'\\perp ','∼':'\\sim ','⇔':'\\Leftrightarrow ','′':"'",'∗':'*','⊤':'\\top ','≠':'\\ne ','∉':'\\notin '}
MI = {'λ':'\\lambda ','π':'\\pi ','α':'\\alpha ','φ':'\\varphi ','β':'\\beta ','ξ':'\\xi ','µ':'\\mu ','μ':'\\mu ',
 'ε':'\\varepsilon ','η':'\\eta ','δ':'\\delta ','ψ':'\\psi ','ζ':'\\zeta ','γ':'\\gamma ','⋆':'\\star ','θ':'\\theta ',
 'σ':'\\sigma ','ω':'\\omega ','ρ':'\\rho ','τ':'\\tau ','κ':'\\kappa ','ν':'\\nu ','χ':'\\chi ','ϕ':'\\phi ','ϑ':'\\vartheta '}
EX = {'∑':'\\sum ','∏':'\\prod ','∪':'\\bigcup ','∩':'\\bigcap ','{':'\\{','}':'\\}','√':'\\checkmark ','|':'|','(':'(',')':')','[':'[',']':']'}
MSAM = {'□':'\\square '}
MSBM = {'∄':'\\nexists ','∦':'\\nparallel ','∅':'\\varnothing '}
RM = {'Ω':'\\Omega ','Ω':'\\Omega ','Δ':'\\Delta ','Σ':'\\Sigma ','Π':'\\Pi ','Φ':'\\Phi ','Ψ':'\\Psi ','Γ':'\\Gamma ','Λ':'\\Lambda ',
      '–':'-','−':'-','—':'-','”':"''",'“':'``','’':"'", '˜':'\\tilde{}'}
NEG = {'=':'\\ne ','\\in ':'\\notin ','|':'\\nmid ','\\| ':'\\nparallel ','\\subseteq ':'\\nsubseteq ','<':'\\nless ','>':'\\ngtr ',
       '\\le ':'\\nleq ','\\ge ':'\\ngeq ','\\subset ':'\\not\\subset ','\\ni ':'\\not\\ni ','\\sim ':'\\nsim '}
FUNCS = {'sin':'\\sin ','cos':'\\cos ','tan':'\\tan ','tg':'\\operatorname{tg}','ctg':'\\operatorname{ctg}','cot':'\\cot ',
 'log':'\\log ','lg':'\\lg ','ln':'\\ln ','exp':'\\exp ','lim':'\\lim ','max':'\\max ','min':'\\min ','sup':'\\sup ','inf':'\\inf ',
 'det':'\\det ','dim':'\\dim ','ker':'\\ker ','mod':'\\bmod ','arg':'\\arg ','sgn':'\\operatorname{sgn}','sign':'\\operatorname{sign}',
 'Re':'\\operatorname{Re}','Im':'\\operatorname{Im}','rang':'\\operatorname{rang}','sh':'\\operatorname{sh}','ch':'\\operatorname{ch}',
 'th':'\\operatorname{th}','arcsin':'\\arcsin ','arccos':'\\arccos ','arctg':'\\operatorname{arctg}','arcctg':'\\operatorname{arcctg}',
 'sin':'\\sin ','gcd':'\\gcd ','lnko':'\\operatorname{lnko}','lkkt':'\\operatorname{lkkt}','tr':'\\operatorname{tr}','span':'\\operatorname{span}',
 'Im':'\\operatorname{Im}','def':'\\operatorname{def}','id':'\\operatorname{id}','ord':'\\operatorname{ord}',
 'Sign':'\\operatorname{Sign}','Sgn':'\\operatorname{Sgn}'}
PAREN_L={'\uf8eb','\uf8ec','\uf8ed'}; PAREN_R={'\uf8f6','\uf8f7','\uf8f8'}
BRK_L={'\uf8ee','\uf8ef','\uf8f0'};   BRK_R={'\uf8f9','\uf8fa','\uf8fb'}
BRACE_L={'\uf8f1','\uf8f2','\uf8f3','\uf8f4'}
SPACE_GAP = 1.8

def fam(f): return f.split('+')[-1]

# ----------------------------------------------------------------- items
class It:
    __slots__=('c','x0','x1','y0','y1','oy','size','font','atom','dead','mathfont')
    def __init__(s,c,x0,x1,y0,y1,oy,size,font,atom=None):
        s.c=c;s.x0=x0;s.x1=x1;s.y0=y0;s.y1=y1;s.oy=oy;s.size=size;s.font=font;s.atom=atom;s.dead=False
    @property
    def cx(s): return (s.x0+s.x1)/2
class Rule:
    __slots__=('x0','x1','y','dead')
    def __init__(s,x0,x1,y): s.x0=x0;s.x1=x1;s.y=y;s.dead=False

def page_chars(page):
    out=[]
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines",[]):
            for s in l["spans"]:
                f=fam(s["font"]); sz=s["size"]
                for c in s["chars"]:
                    x0,y0,x1,y1=c["bbox"]
                    out.append(It(c["c"],x0,x1,y0,y1,c["origin"][1],sz,f))
    return out

def compose_accents(chars):
    used=set()
    letters=[i for i,c in enumerate(chars) if c.c.isalpha() or c.c=='ı']
    for i,c in enumerate(chars):
        if c.c in ACC and c.font.startswith("CM") and not c.font.startswith(("CMSY","CMEX","CMMI")):
            cx=c.cx; best=None; bd=1e9
            for j in letters:
                if j in used: continue
                b=chars[j]
                if abs(b.oy-c.oy)>c.size*0.5: continue
                d=abs(b.cx-cx)
                if d<bd: bd=d;best=j
            if best is not None and bd<c.size*0.45:
                used.add(i); b=chars[best]
                base='i' if b.c=='ı' else b.c
                if b.font.startswith('CMMI') or c.c in '˜ˆ˙':
                    # math accent (\tilde{A}), not a composed text letter (Ã)
                    cmd={'˜':'\\tilde','ˆ':'\\hat','˙':'\\dot','¨':'\\ddot',
                         '´':'\\acute','`':'\\grave','ˇ':'\\check'}.get(c.c,'\\tilde')
                    b.atom='%s{%s}'%(cmd,base)
                else:
                    b.c=unicodedata.normalize("NFC",base+ACC[c.c])
    return [c for i,c in enumerate(chars) if i not in used]

def fix_quotes(chars):
    """Hungarian opening quote „ is the ” glyph shifted down ~0.59em, so it
    extracts with an origin below the baseline and lands on the next line.
    Detect it against neighbouring baselines and lift it back."""
    for c in chars:
        if c.c!='”': continue
        want=c.oy-0.592*c.size
        near=[b.oy for b in chars if b is not c and b.size>=0.85*c.size
              and abs(b.oy-want)<1.6 and abs(b.cx-c.cx)<90]
        if near:
            dy=c.oy-statistics.median(near)
            c.c='„'; c.oy-=dy; c.y0-=dy; c.y1-=dy
    return chars

def get_rules(page, figboxes):
    rules=[]
    for d in page.get_drawings():
        r=d["rect"]
        if r.height<1.3 and r.width>2.5:
            y=(r.y0+r.y1)/2
            if any(fb.x0-1<=r.x0 and r.x1<=fb.x1+1 and fb.y0-1<=y<=fb.y1+1 for fb in figboxes): continue
            rules.append(Rule(r.x0,r.x1,y))
    return rules

# ----------------------------------------------------------------- char -> tex
def char_tex(it):
    f=it.font; c=it.c
    if it.atom is not None: return it.atom
    if f.startswith('MSBM'):
        return '\\mathbb{%s}'%c if c.isalpha() else MSBM.get(c,c)
    if f.startswith('MSAM'): return MSAM.get(c,c)
    if f.startswith('CMSY'): return SY.get(c,c)
    if f.startswith('CMEX'): return EX.get(c,c)
    if f.startswith('CMMI'): return MI.get(c,c)
    if c in RM: return RM[c]
    if c=='ﬁ': return 'fi'
    if c=='ﬂ': return 'fl'
    return c

def char_kind(it):
    if it.atom is not None: return 'M'
    f=it.font; c=it.c
    if f.startswith('CMMI'):
        return 'M' if (c.isalpha()) else 'N'
    if f.startswith(('CMSY','MSAM')):
        if c in '−·|′∗\u0338': return 'N'
        return 'M'
    if f.startswith(('CMEX','MSBM')): return 'M'
    if c.isalpha() or c in 'ﬁﬂﬀ': return 'T'
    return 'N'

def char_style(it):
    f=it.font
    if f.startswith('CMBX'): return 'b'
    if f.startswith(('CMTI','CMSL')): return 'i'
    return ''

class El:
    __slots__=('kind','tex','txt','x0','x1','style','c','size','oy','scripted')
    def __init__(s,kind,tex,txt,x0,x1,style,c,size,oy,scripted=False):
        s.kind=kind;s.tex=tex;s.txt=txt;s.x0=x0;s.x1=x1;s.style=style;s.c=c;s.size=size;s.oy=oy;s.scripted=scripted

def esc_text(s):
    s=s.replace('\\','\\\\')
    for ch in '*_#$<>|~`[]':
        s=s.replace(ch,'\\'+ch)
    return s

# ----------------------------------------------------------------- element building
def build_elements(items):
    items=sorted(items,key=lambda i:(i.x0,0 if i.c=='\u0338' else 1))
    items=[i for i in items if i.atom is not None or i.c.strip()!='' or i.c=='\u0338']
    if not items: return []
    S=max(i.size for i in items)
    mains=[i for i in items if i.size>=0.85*S]
    base=statistics.median(sorted(i.oy for i in mains))
    elems=[]; sup=[]; sub=[]; neg=False
    def flush():
        nonlocal sup,sub
        if not (sup or sub): return
        if not elems:
            elems.append(El('M','{}','',sup[0].x0 if sup else sub[0].x0,0,'','',S,base))
        e=elems[-1]
        t=e.tex if not (e.tex.startswith('\\frac') or e.tex.startswith('\\begin') or e.tex.startswith('\\sum') or e.tex.startswith('\\prod') or e.tex.startswith('\\sqrt') or e.tex.startswith('\\left') ) else '{%s}'%e.tex
        if e.scripted: t='{%s}'%e.tex
        if sup: t+='^{%s}'%math_only(sup)
        if sub: t+='_{%s}'%math_only(sub)
        e.tex=t; e.kind='M'; e.scripted=True
        e.x1=max([e.x1]+[i.x1 for i in sup+sub])
        sup=[];sub=[]
    for it in items:
        shifted = it.size<0.85*S and abs(it.oy-base)>0.1*S
        if shifted and elems and (it.x0-elems[-1].x1)<4.0 or (shifted and (sup or sub)):
            (sup if it.oy<base else sub).append(it); continue
        flush()
        if it.c=='\u0338':
            # negation slash overlays the previous glyph (e.g. = -> \ne);
            # only if it does not overlap it does it negate the next one
            if elems and elems[-1].x0-2<=it.x0<elems[-1].x1:
                e=elems[-1]; e.tex=NEG.get(e.tex.strip(),'\\not '+e.tex); e.kind='M'
            else: neg=True
            continue
        t=char_tex(it); k=char_kind(it)
        if neg:
            t=NEG.get(t, '\\not '+t); neg=False; k='M'
        elems.append(El(k,t,it.c if it.atom is None else '',it.x0,it.x1,char_style(it),it.c,it.size,it.oy))
    flush()
    # function names; the last letter may carry a script (cos^3, tg^2),
    # which flush() already turned into a math element like s^{3}
    i=0
    while i<len(elems):
        if elems[i].kind=='T' and elems[i].c.isalpha():
            j=i
            while j+1<len(elems) and elems[j+1].x0-elems[j].x1<SPACE_GAP and (
                    (elems[j+1].kind=='T' and elems[j+1].c.isalpha()) or
                    (elems[j+1].kind=='M' and elems[j+1].c.isalpha()
                     and re.match(re.escape(elems[j+1].c)+r'[\^_]',elems[j+1].tex))):
                j+=1
            word=''.join(e.c for e in elems[i:j+1])
            nxt=elems[j+1] if j+1<len(elems) else None; prv=elems[i-1] if i>0 else None
            scripted=elems[j].kind=='M'
            ctx=scripted or (nxt is not None and (nxt.kind in 'MN' or nxt.c=='(') and nxt.x0-elems[j].x1<8) or (prv is not None and prv.kind=='M' and elems[i].x0-prv.x1<8)
            if word in FUNCS and ctx:
                e=elems[i]; e.kind='M'
                suffix=elems[j].tex[len(elems[j].c):] if scripted else ''
                e.tex=FUNCS[word].rstrip()+suffix+' '
                e.x1=elems[j].x1; e.scripted=bool(suffix)
                del elems[i+1:j+1]
                i+=1
            else: i=j+1
        else: i+=1
    return elems

def tex_join(elems):
    out='';prev=None
    for e in elems:
        t=e.tex if e.kind!='T' else e.txt
        if prev is not None and (e.x0-prev.x1>1.0) \
           and not (e.c and e.c in ',.;:!?)]') \
           and not (prev.c and prev.c in '(['): out+=' '
        out+=t; prev=e
    out=re.sub(r'\s+',' ',out).strip()
    out=re.sub(r' ([,.;:!?)\]])',r'\1',out)
    out=re.sub(r'([(\[]) ',r'\1',out)
    out=re.sub(r'(?<![\w.])\. \. \.(?![\w.])',lambda m:'\\ldots ',out)
    return out.strip()

def math_only(items):
    """items -> tex, everything forced to math mode"""
    elems=build_elements(items)
    # upright letter runs -> \mathrm
    out=[];i=0
    while i<len(elems):
        e=elems[i]
        if e.kind=='T':
            j=i
            while j+1<len(elems) and elems[j+1].kind=='T' and elems[j+1].x0-elems[j].x1<SPACE_GAP: j+=1
            word=''.join(x.c for x in elems[i:j+1])
            tex=FUNCS.get(word) or (word if len(word)==1 else '\\text{%s}'%word)
            out.append(El('M',tex,'',e.x0,elems[j].x1,'','',e.size,e.oy)); i=j+1
        else:
            out.append(e); i+=1
    return tex_join(out)

# ----------------------------------------------------------------- structure collapse
def is_rad(it): return it.font.startswith(('CMSY','CMEX')) and (it.c=='√' or (it.font.startswith('CMEX') and it.c in 'tuv'))

def inside(it,x0,x1,tol=1.2):
    return it.x0>=x0-tol and it.x1<=x1+tol

def mk_atom(tex,x0,x1,oy,size,items):
    a=It('',x0,x1,min(i.y0 for i in items),max(i.y1 for i in items),oy,size,'ATOM',atom=tex)
    return a

def rows_cols(items,col_gap):
    """cluster items into rows (by oy) and cells (by x gap). returns list of rows of tex cells"""
    if not items: return []
    # delimiter glyph origins sit above the baseline; never let an
    # unpaired one (half-open interval) form its own row
    mains=sorted([i for i in items if (i.size>=8.5 or i.atom)
                  and not (i.font.startswith('CMEX') and i.c in '()[]{}|')],key=lambda i:i.oy)
    rows=[]
    for i in mains:
        if rows and abs(i.oy-rows[-1]['oy'])<3.2:
            rows[-1]['its'].append(i); rows[-1]['oy']=statistics.mean(x.oy for x in rows[-1]['its'])
        else: rows.append({'oy':i.oy,'its':[i]})
    for i in items:
        if i in mains: continue
        r=min(rows,key=lambda r:abs(r['oy']-i.oy)) if rows else None
        if r is None: rows.append({'oy':i.oy,'its':[i]})
        else: r['its'].append(i)
    out=[]
    for r in rows:
        its=sorted(r['its'],key=lambda i:i.x0)
        cells=[];cur=[];mx=-1e9
        for i in its:
            if cur and i.x0-mx>=col_gap: cells.append(cur);cur=[]
            cur.append(i); mx=max(mx,i.x1)
        if cur: cells.append(cur)
        out.append([math_only(c) for c in cells])
    merged=[]
    for r in out:
        if r==['.'] and merged and merged[-1] in (['\\vdots'],['.']): merged[-1]=['\\vdots']; continue
        merged.append(r)
    return merged

TEXT_FONTS=('CMR','CMTI','CMSL','CMBX','CMCSC')
def text_words(items):
    """(word count, letter count) of upright/italic text in items.
    A rule with prose on either side is a heading underline, box border or
    table rule -- not a fraction bar or overline.  Function names (sin,
    tg, ...) are math, not prose: (tg^2 x - sin^2 x)/(ctg^2 x - cos^2 x)
    is a fraction."""
    words=letters=0; run=''; prev=None
    def flush():
        nonlocal words,letters,run
        if len(run)>=2 and run not in FUNCS:
            words+=1; letters+=len(run)
        run=''
    for i in sorted(items,key=lambda i:i.x0):
        if i.atom is None and i.c.isalpha() and i.font.startswith(TEXT_FONTS):
            if prev is None or i.x0-prev.x1>=SPACE_GAP: flush()
            run+=i.c; prev=i
        else:
            flush(); prev=None
    flush()
    return words,letters

def prose(items):
    w,l=text_words(items)
    return w>=2 or l>=14

def collapse(items,rules):
    live=lambda: [i for i in items if not i.dead]
    # ---- build structure list
    events=[]
    for r in rules: events.append((r.x1-r.x0,'rule',r))
    # sums
    for i in items:
        if i.font.startswith('CMEX') and i.c in '∑∏∪∩': events.append((i.x1-i.x0,'sum',i))
    # delimiter stacks (stacked pieces) and single-glyph CMEX delimiters
    # (\big( ... \big), \{ ... \}, and the lone \{ of a cases environment)
    SINGLE={'(' :('paren','L'),')':('paren','R'),'[':('brk','L'),']':('brk','R'),
            '{':('brace','L'),'}':('brace','R'),'|':('bar','B')}
    cm=[i for i in items if i.font.startswith('CMEX') and (i.c in PAREN_L|PAREN_R|BRK_L|BRK_R|BRACE_L|{'\x0c','\r'} or i.c in SINGLE)]
    def kind_of(c):
        if c in PAREN_L: return ('paren','L')
        if c in PAREN_R: return ('paren','R')
        if c in BRK_L: return ('brk','L')
        if c in BRK_R: return ('brk','R')
        if c in BRACE_L: return ('brace','L')
        if c=='\x0c': return ('bar','B')
        if c=='\r': return ('dbar','B')
        return SINGLE[c]
    stacks=[]
    for c in sorted(cm,key=lambda c:(kind_of(c.c),round(c.x0*2),c.oy)):
        k=kind_of(c.c)
        if c.c in SINGLE:
            stacks.append({'k':k,'x0':c.x0,'x1':c.x1,'top':c.oy-0.8*c.size,
                           'bot':c.oy+0.05*c.size,'its':[c],'single':True})
        elif stacks and stacks[-1]['k']==k and not stacks[-1].get('single') and abs(stacks[-1]['x0']-c.x0)<0.8 and c.oy-stacks[-1]["bot"]<24:
            s=stacks[-1]; s['bot']=c.oy; s['its'].append(c); s['x1']=max(s['x1'],c.x1)
        else: stacks.append({'k':k,'x0':c.x0,'x1':c.x1,'top':c.oy,'bot':c.oy,'its':[c]})
    used=set()
    Ls=[s for s in stacks if s['k'][1]=='L']; Rs=[s for s in stacks if s['k'][1]=='R']
    for L in Ls:
        cand=[R for R in Rs if R['k'][0]==L['k'][0] and id(R) not in used and R['x0']>L['x1'] and abs(R['top']-L['top'])<2.5 and abs(R['bot']-L['bot'])<2.5]
        if cand:
            R=min(cand,key=lambda R:R['x0']); used.add(id(R)); events.append((R['x1']-L['x0'],'delim',(L,R)))
        elif L['k'][0]=='brace':
            events.append((1e4,'delim',(L,None)))
    for kd in ('bar','dbar'):
        B=sorted([s for s in stacks if s['k'][0]==kd],key=lambda s:(round(s['top']),s['x0']))
        i=0
        while i+1<len(B):
            if abs(B[i]['top']-B[i+1]['top'])<2.5 and abs(B[i]['bot']-B[i+1]['bot'])<2.5:
                events.append((B[i+1]['x1']-B[i]['x0'],'delim',(B[i],B[i+1]))); i+=2
            else: i+=1
    # only glyphs of delimiters that actually paired (or cases braces) are
    # structural; an unpaired [ of a half-open interval is content
    delim_chars=set()
    for _,kind,obj in events:
        if kind=='delim':
            for s in obj:
                if s:
                    for c in s['its']: delim_chars.add(id(c))
    events.sort(key=lambda e:e[0])
    for _,kind,obj in events:
        L=live()
        if kind=='rule':
            r=obj
            if r.dead: continue
            span=[i for i in L if i.atom is None or True]
            # radical?
            cands=[g for g in L if is_rad(g) and abs(r.x0-g.x1)<4.5 and g.y0-3<=r.y<=g.y1+3]
            if cands:
                g=min(cands,key=lambda g:abs(r.x0-g.x1))
                col=sorted([p for p in L if is_rad(p) and p.font==g.font and abs(p.x0-g.x0)<1.5],key=lambda p:p.oy)
                pieces=[g]; 
                for p in col:
                    if p is g: continue
                    if p.oy>pieces[-1].oy and p.oy-pieces[-1].oy<=12.6 and p.oy>=g.oy: pieces.append(p)
                ymax=max(p.y1 for p in pieces)
                # the wide bound is for tall bodies (a fraction under the
                # vinculum); if it swallows prose from the next text line,
                # fall back to the tight bound
                body=[]
                for bound in (r.y+16,max(ymax+11,r.y+(30 if g.font.startswith('CMEX') else 0))):
                    cand=[i for i in L if not is_rad(i) and i.x0>=r.x0-1.2 and i.x1<=r.x1+1.2 and r.y<i.oy<=bound and id(i) not in delim_chars]
                    # a tight bound that catches only a superscript fragment
                    # (baseline just below it) is not the body
                    if cand and not prose(cand) and any(i.size>=9.4 or i.atom for i in cand):
                        body=cand; break
                    if cand and not body: body=cand
                if not body: continue
                for p in pieces: p.dead=True
                for b in body: b.dead=True
                S=max(b.size for b in body); oy=statistics.median(b.oy for b in body if b.size>=0.85*S)
                items.append(mk_atom('\\sqrt{%s}'%math_only(body),g.x0,r.x1,oy,S,body+pieces)); r.dead=True; continue
            cin=[i for i in L if inside(i,r.x0,r.x1) and id(i) not in delim_chars]
            # 21pt above: a superscript in the numerator (sin^2 ...) sits
            # higher than the numerator baseline itself.  Below stays 16:
            # the next text line's baseline is ~19pt under a display
            # fraction bar and must not become the denominator
            num=[i for i in cin if i.oy<r.y+0.3 and r.y-i.oy<21]
            den=[i for i in cin if i.oy>r.y+0.3 and i.oy-r.y<16]
            if num and den:
                if prose(num) or prose(den):
                    r.dead=True; continue
                # a fraction bar hugs its wider side; a separator/heading
                # rule is far wider than the content above/below it
                cw=max(max(i.x1 for i in s)-min(i.x0 for i in s) for s in (num,den))
                if r.x1-r.x0>1.7*cw+12:
                    r.dead=True; continue
                for b in num+den: b.dead=True
                S=max(b.size for b in num+den)
                items.append(mk_atom('\\frac{%s}{%s}'%(math_only(num),math_only(den)),r.x0,r.x1,r.y+0.25*S,S,num+den)); r.dead=True; continue
            ov=[i for i in cin if 0.5<i.oy-r.y<13 and not num]
            if ov and prose(ov):
                r.dead=True; continue
            if ov and not den.__len__()>len(ov):
                S=max(b.size for b in ov)
                for b in ov: b.dead=True
                items.append(mk_atom('\\overline{%s}'%math_only(ov),r.x0,r.x1,statistics.median(b.oy for b in ov),S,ov)); r.dead=True
            continue
        if kind=='sum':
            g=obj
            if g.dead: continue
            cand=[i for i in L if i is not g and i.size<=9.2 and g.x0-5<=i.cx<=g.x1+5]
            above=[i for i in cand if g.oy-24<i.oy<g.oy+1.5]
            below=[i for i in cand if g.oy+10<i.oy<g.oy+45]
            # keep nearest row only
            def nearest(lst,rev):
                if not lst: return []
                ref=(max if rev else min)(i.oy for i in lst)
                return [i for i in lst if abs(i.oy-ref)<4.5 or i.size<7]
            above=nearest(above,True); below=nearest(below,False)
            for b in above+below: b.dead=True
            g.dead=True
            tex=EX[g.c].strip()+('_{%s}'%math_only(below) if below else '')+('^{%s}'%math_only(above) if above else '')
            items.append(mk_atom(tex+' ',g.x0,max([g.x1]+[b.x1 for b in above+below]),g.oy+11.4*g.size/12,g.size,[g]+above+below))
            continue
        if kind=='delim':
            Ls,Rs_=obj
            if any(c.dead for c in Ls['its']) : continue
            kd=Ls['k'][0]
            top=Ls['top']-3; bot=Ls['bot']+22
            if kd=='brace' and not Rs_ and Ls.get('single'):
                # lone \{ of cases: its origin sits near the top row, the
                # rows run below it; stop the body at the first wide gutter
                # so side text on the centre line is not swallowed
                bot=Ls['bot']+42
            x_lo=Ls['x1']-0.5; x_hi=Rs_['x0']+0.5 if Rs_ else 1e9
            body=[i for i in L if id(i) not in delim_chars and i.x0>=x_lo and i.x1<=x_hi and top<=i.oy<=bot]
            if kd=='brace' and not Rs_ and Ls.get('single') and body:
                cut=1e9; mx=x_lo
                for i in sorted(body,key=lambda i:i.x0):
                    if i.x0-mx>20 and mx>x_lo+30: cut=i.x0; break
                    mx=max(mx,i.x1)
                body=[i for i in body if i.x0<cut]
            if not body: continue
            if kd=='brace' and not Rs_ and not Ls.get('single'):
                nx=[o['x0'] for o in stacks if o['k'][0]=='brace' and o is not Ls and o['x0']>Ls['x1'] and abs(o['top']-Ls['top'])<3]
                xh=min(nx) if nx else 1e9
                body=[i for i in body if i.x1<=xh+0.5]
            rows=rows_cols(body,12 if kd=='brace' else 6.2)
            if not rows: continue
            if kd=='brace' and not Rs_ and len(rows)<2: continue
            ncols=max(len(r) for r in rows)
            for b in body: b.dead=True
            for c in Ls['its']: c.dead=True
            if Rs_:
                for c in Rs_['its']: c.dead=True
            if kd=='brace' and not Rs_:
                tex='\\begin{cases} '+' \\\\ '.join(' & '.join(r) for r in rows)+' \\end{cases}'
            elif len(rows)==1:
                # one row is a parenthesised expression / interval, not a
                # matrix, however many column gaps it contains
                l,r_={'paren':('(',')'),'brk':('[',']'),'bar':('|','|'),'dbar':('\\|','\\|'),'brace':('\\{','\\}')}[kd]
                tex='\\left%s %s \\right%s'%(l,' '.join(rows[0]),r_)
            elif kd=='brace':
                if len(rows)==1:
                    tex='\\left\\{ '+' '.join(rows[0])+' \\right\\}'
                else:
                    tex='\\left\\{ \\begin{matrix} '+' \\\\ '.join(' & '.join(r) for r in rows)+' \\end{matrix} \\right\\}'
            else:
                env={'paren':'pmatrix','brk':'bmatrix','bar':'vmatrix','dbar':'Vmatrix'}[kd]
                tex='\\begin{%s} '%env+' \\\\ '.join(' & '.join(r) for r in rows)+' \\end{%s}'%env
            cy=(Ls['top']+Ls['bot']+7.2)/2+3
            if kd=='brace' and not Rs_: cy=statistics.median(b.oy for b in body)
            # baseline of the surrounding line; a tall delimiter's centre
            # can sit well above it, hence the generous tolerance
            near=[i for i in L if not i.dead and id(i) not in delim_chars and i.size>=9 and abs(i.oy-cy)<18 and (i.x1<=Ls['x0']+0.5 or (Rs_ and i.x0>=Rs_['x1']-0.5))]
            if near:
                ref=min(near,key=lambda i:(abs(i.oy-cy),min(abs(i.x1-Ls['x0']),abs(i.x0-(Rs_['x1'] if Rs_ else 1e9))))); oy=ref.oy
            else: oy=cy
            items.append(mk_atom(tex,Ls['x0'],(Rs_['x1'] if Rs_ else max(b.x1 for b in body)),oy,12.0,body))
    # remove delimiter glyphs that were never collapsed (stray) -> keep as chars
    return [i for i in items if not i.dead]

# ----------------------------------------------------------------- lines
def make_lines(items):
    mains=sorted([i for i in items if (i.size>=9.4 or i.atom is not None)
                  and not (i.font.startswith('CMEX') and i.c in '()[]{}|')],key=lambda i:i.oy)
    lines=[]
    for i in mains:
        if lines and abs(i.oy-lines[-1]['oy'])<3.6 :
            L=lines[-1]; L['its'].append(i); L['oy']=statistics.mean(x.oy for x in L['its'])
        else: lines.append({'oy':i.oy,'its':[i]})
    for i in items:
        if (i.size>=9.4 or i.atom is not None) \
           and not (i.font.startswith('CMEX') and i.c in '()[]{}|'): continue
        if lines:
            # prefer the line whose vertical extent the glyph overlaps
            # (scripts, low quotes) over the merely nearest baseline
            def overlap(L):
                return min(i.y1,max(x.y1 for x in L['its']))-max(i.y0,min(x.y0 for x in L['its']))
            L=max(lines,key=overlap)
            if overlap(L)>0: L['its'].append(i); continue
            L=min(lines,key=lambda L:abs(L['oy']-i.oy))
            if abs(L['oy']-i.oy)<14: L['its'].append(i); continue
        lines.append({'oy':i.oy,'its':[i]}); lines.sort(key=lambda L:L['oy'])
    lines.sort(key=lambda L:L['oy'])
    return lines

LABEL=re.compile(r'^(\d+\.|\d+\)|\(?[a-zA-Z0-9]\))$')

def render_line(its):
    els=build_elements(its)
    if not els: return None
    n=len(els); math=[False]*n
    gapb=lambda k:(els[k].x0-els[k-1].x1) if k>0 else 99
    punct=set('.,;:?!”„“"\'')
    # label (list numbering) at line start
    start=0
    if n>=1:
        # first token = elems until gap
        j=0
        while j+1<n and els[j+1].x0-els[j].x1<SPACE_GAP: j+=1
        tok=''.join(e.c for e in els[:j+1] if e.kind!='M')
        if all(e.kind!='M' for e in els[:j+1]) and LABEL.match(tok) and j+1<n: start=j+1
    i=start
    while i<n:
        if els[i].kind=='T': i+=1; continue
        j=i
        while j<n and els[j].kind!='T': j+=1
        if any(els[k].kind=='M' for k in range(i,j)):
            a,b=i,j-1
            def trim_left(a):
                e=els[a]
                if e.kind=='M': return False
                if e.c in punct or e.c in ')]': return True
                if a>0 and els[a-1].kind=='T' and gapb(a)<SPACE_GAP: return True
                return False
            def trim_right(b):
                e=els[b]
                if e.kind=='M': return False
                if e.c in punct or e.c in '([': return True
                if b+1<n and els[b+1].kind=='T' and els[b+1].x0-e.x1<SPACE_GAP: return True
                return False
            while a<=b and trim_left(a): a+=1
            while b>=a and trim_right(b): b-=1
            if a<=b and any(els[k].kind=='M' for k in range(a,b+1)):
                for k in range(a,b+1): math[k]=True
        i=j
    # assemble
    # quotes that fix_quotes could not lift (e.g. italic „ extracts at the
    # same height as ”): decide open vs close from the surrounding gaps
    open_q=set(); quotes=[k for k in range(n) if els[k].c=='”' and not math[k]]
    def qscores(k):
        pg=els[k].x0-els[k-1].x1 if k>0 else 99
        ng=els[k+1].x0-els[k].x1 if k+1<n else 99
        op=(pg>=1.0)+(ng<1.0 and k+1<n and els[k+1].c.isalpha())
        cl=(pg<1.0)+(ng>=1.0 or k+1>=n or not els[k+1].c.isalpha())
        return op,cl
    for k in quotes:
        op,cl=qscores(k)
        if op>cl: open_q.add(k)
    if len(quotes)>=2 and quotes[0] not in open_q:
        op,cl=qscores(quotes[0]); op2,cl2=qscores(quotes[1])
        if op==cl and cl2>op2: open_q.add(quotes[0])
    pieces=[]  # (string, style, kind)
    k=0; has_text=False; maxsize=max(e.size for e in els)
    while k<n:
        if math[k]:
            j=k
            while j+1<n and math[j+1]: j+=1
            tex=tex_join(els[k:j+1])
            pieces.append(['$'+tex+'$','','m',els[k].x0,els[j].x1,tex]); k=j+1
        else:
            e=els[k]
            ch=e.txt if e.kind!='M' else e.tex
            if k in open_q: ch='„'
            if ch=='\u0338': ch=''
            ch={'−':'–','ﬁ':'fi','ﬂ':'fl','ﬀ':'ff','ﬃ':'ffi'}.get(ch,ch)
            pieces.append([esc_text(ch),e.style,'t',e.x0,e.x1,None]); has_text=True; k+=1
    # merge text pieces into words with gaps
    out=[];cur=None;prev_x1=None;prev_kind=None;prev_s=''
    for p in pieces:
        s,st,kd,x0,x1,tex=p
        gap=(x0-prev_x1) if prev_x1 is not None else 0
        sp = prev_x1 is not None and gap>=SPACE_GAP
        if prev_x1 is not None:
            if kd=='t' and s[:1]=='„' and gap>=0.8: sp=True
            elif kd=='t' and s[:1] and s[:1] in '.,;:?!)]}”%': sp=False
            elif prev_s and prev_s[-1] in '([„“': sp=False
            elif prev_s and prev_s[-1] in ',.;:!?)' and s[:1].isalpha() and gap>=0.3: sp=True
            elif (kd=='m' or prev_kind=='m') and gap>=1.0: sp=True
        if kd=='m':
            if cur: out.append(cur);cur=None
            out.append({'s':s,'st':'','sp':sp,'m':True,'tex':tex})
        else:
            if cur and cur['st']==st and (not sp or st): cur['s']+=(' ' if sp else '')+s
            else:
                if cur: out.append(cur)
                cur={'s':s,'st':st,'sp':sp,'m':False}
        prev_x1=x1; prev_kind=kd; prev_s=s
    if cur: out.append(cur)
    # labels/punctuation/digits around math do not make it a text line
    has_text=any(not p['m'] and re.search(r'[^\W\d_]{2,}',p['s']) for p in out)
    return dict(parts=out,x0=els[0].x0,x1=els[-1].x1,size=maxsize,oy=statistics.mean(e.oy for e in els),
                has_text=has_text,
                bold=all(e.style=='b' for e in els if e.kind in 'TN' and e.c.strip()),
                first_x=(els[start].x0 if start<n else els[0].x0),label_end=(els[start-1].x1 if start>0 else None))

def parts_to_text(parts,plain=False):
    s='';i=0
    while i<len(parts):
        p=parts[i]
        if p['m'] or plain or not p['st']:
            seg=p['s']; 
            if plain and p['m']: seg=p['s']
            s+=(' ' if p['sp'] and s else '')+seg; i+=1
        else:
            # group consecutive same-style text pieces
            st=p['st']; seg=p['s']; j=i
            while j+1<len(parts) and not parts[j+1]['m'] and parts[j+1]['st']==st:
                j+=1; seg+=(' ' if parts[j]['sp'] else '')+parts[j]['s']
            mk='**' if st=='b' else '*'
            inner=seg.strip()
            s+=(' ' if p['sp'] and s else '')+mk+inner+mk; i=j+1
    return s

# ----------------------------------------------------------------- page / document
def figure_boxes(page):
    dr=[d for d in page.get_drawings() if not (d["rect"].height<1.3 and d["rect"].width>2.5)]
    dr=[d for d in dr if d["rect"].width>0 or d["rect"].height>0]
    if len(dr)<8: return []
    try: cl=page.cluster_drawings(drawings=dr)
    except Exception: return []
    return [pymupdf.Rect(c) for c in cl if c.width>45 and c.height>45]


def find_tables(page,rules,items):
    """ruled tables -> markdown. returns (list of (y,md)), items without table content"""
    vl=[]
    for d in page.get_drawings():
        r=d["rect"]
        if r.width<1.3 and r.height>4: vl.append((r.x0+r.x1)/2,) if False else vl.append(((r.x0+r.x1)/2,r.y0,r.y1))
    hl=[r for r in rules if not r.dead and r.x1-r.x0>25]
    if len(hl)<1 or len(vl)<2: return [],items
    # group by connectivity
    n=len(hl)+len(vl); par=list(range(n))
    def f(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    for i,h in enumerate(hl):
        for j,v in enumerate(vl):
            if h.x0-1.5<=v[0]<=h.x1+1.5 and v[1]-1.5<=h.y<=v[2]+1.5: par[f(i)]=f(len(hl)+j)
    # verticals are often drawn as per-row segments that only touch each
    # other, not any horizontal rule (e.g. below a ruled header)
    for a in range(len(vl)):
        for b in range(a+1,len(vl)):
            va,vb=vl[a],vl[b]
            if abs(va[0]-vb[0])<1.5 and va[1]-1.5<=vb[2] and vb[1]-1.5<=va[2]:
                par[f(len(hl)+a)]=f(len(hl)+b)
    groups=collections.defaultdict(lambda:([],[]))
    for i,h in enumerate(hl): groups[f(i)][0].append(h)
    for j,v in enumerate(vl): groups[f(len(hl)+j)][1].append(v)
    out=[]
    for hs,vs in groups.values():
        if len(hs)<1 or len(vs)<2: continue
        def uniq(vals):
            vals=sorted(vals);res=[vals[0]]
            for v in vals[1:]:
                if v-res[-1]>1.5: res.append(v)
            return res
        # row boundaries: horizontal rules, plus the endpoints of the
        # per-row vertical segments (tables often rule only the header)
        ends=collections.Counter()
        for v in vs:
            ends[round(v[1])]+=1; ends[round(v[2])]+=1
        ys=uniq([h.y for h in hs]+[y for y,n in ends.items() if n>=2]
                +[min(v[1] for v in vs),max(v[2] for v in vs)])
        # outer columns may have no vertical rule: use the horizontal
        # rules' extent as the table's left/right edge
        xs=uniq([v[0] for v in vs]+[min(h.x0 for h in hs),max(h.x1 for h in hs)])
        if len(ys)<2 or len(xs)<2: continue
        # a single horizontal rule only counts as a table (basis tableau
        # style: header rule + vertical separator) with several rows
        if len(hs)==1 and not (len(ys)>=4 and len(xs)>=3): continue
        box=(xs[0]-1,ys[0]-1,xs[-1]+1,ys[-1]+1)
        inbox=[i for i in items if box[0]<=i.cx<=box[2] and box[1]<=i.oy-0.3*i.size<=box[3]]
        for i in inbox: i.dead=True
        for h in hs: h.dead=True
        grid=[[[] for _ in range(len(xs)-1)] for _ in range(len(ys)-1)]
        for i in inbox:
            cy=i.oy-0.3*i.size
            r=max(0,min(len(ys)-2,sum(1 for y in ys[1:-1] if cy>y)))
            c=max(0,min(len(xs)-2,sum(1 for x in xs[1:-1] if i.cx>x)))
            grid[r][c].append(i)
        md=[]
        for ri,row in enumerate(grid):
            cells=[]
            for c in row:
                if not c: cells.append(' '); continue
                # collapse fractions/matrices inside the cell first;
                # the table's own border rules are already dead
                cell_rules=[r for r in rules if not r.dead
                            and min(i.x0 for i in c)-2<=r.x0 and r.x1<=max(i.x1 for i in c)+2]
                for i in c: i.dead=False
                citems=collapse(list(c),cell_rules)
                citems=[i for i in citems if not (i.font.startswith('CMEX') and (i.c in PAREN_L|PAREN_R|BRK_L|BRK_R|BRACE_L|{'\x0c','\r'}))]
                txt=[]
                for L in make_lines(citems):
                    rl=render_line(L['its'])
                    if rl: txt.append(parts_to_text(rl['parts']))
                cells.append(' '.join(txt).replace('|','\\|') or ' ')
            md.append('| '+' | '.join(cells)+' |')
            if ri==0: md.append('|'+'---|'*len(row))
        for i in inbox: i.dead=True
        if len(grid)==1 and len(grid[0])==1:
            # a one-cell box is a boxed heading (short) or boxed text
            t=cells[0].strip()
            out.append((ys[0],'**'+re.sub(r'[*]','',t)+'**' if len(t)<90 else t))
        else: out.append((ys[0],'\n'.join(md)))
    return out,[i for i in items if not i.dead]

def process_page(page,pn,figdir=None):
    figs=figure_boxes(page)
    chars=fix_quotes(compose_accents(page_chars(page)))
    chars=[c for c in chars if 110<=c.oy<=800 and c.c.strip()!='']
    figtxt=[c for c in chars if any(f.x0-2<=c.cx<=f.x1+2 and f.y0-2<=c.oy<=f.y1+2 for f in figs)]
    ids={id(c) for c in figtxt}; chars=[c for c in chars if id(c) not in ids]
    rules=get_rules(page,figs)
    # tables first: collapse() would otherwise eat their rules as
    # fraction bars / overlines and their cells as numerator/denominator
    tables,chars=find_tables(page,rules,chars)
    items=collapse(chars,rules)
    # drop never-collapsed delimiter glyphs
    items=[i for i in items if not (i.font.startswith('CMEX') and (i.c in PAREN_L|PAREN_R|BRK_L|BRK_R|BRACE_L|{'\x0c','\r'}))]
    lines=[]
    for L in make_lines(items):
        r=render_line(L['its'])
        if r: r['y']=L['oy']; lines.append(r)
    blocks=[]
    for k,f in enumerate(figs):
        name=f'p{pn:03d}_{k+1}.png'
        if figdir:
            os.makedirs(figdir,exist_ok=True)
            page.get_pixmap(clip=f+(-3,-3,3,3),dpi=130).save(os.path.join(figdir,name))
        lines.append(dict(parts=[{'s':f'![ábra]({os.path.basename(figdir) if figdir else "figs"}/{name})','st':'','sp':False,'m':False}],
              x0=f.x0,x1=f.x1,size=12,oy=f.y0,y=f.y0,has_text=False,bold=False,first_x=f.x0,label_end=None,figure=True))
    for y,md in tables:
        lines.append(dict(parts=[{'s':md,'st':'','sp':False,'m':False}],x0=72,x1=520,size=12,oy=y,y=y,has_text=False,bold=False,first_x=72,label_end=None,figure=True))
    lines.sort(key=lambda l:l['y'])
    return lines

def convert(path,out,first=1,last=None,figdir=None):
    doc=pymupdf.open(path); last=last or len(doc)
    pages=[]
    for pn in range(first,last+1):
        pages.append(process_page(doc[pn-1],pn,figdir))
    # vocabulary for dehyphenation
    vocab=collections.Counter()
    for ls in pages:
        for l in ls:
            for p in l['parts']:
                if not p['m']:
                    for w in re.findall(r'[^\W\d_]+(?:-[^\W\d_]+)*',p['s']): vocab[w.lower()]+=1
    blocks=[];para=[];last_y=None;last_page=None;pitch=14.5
    def flush():
        nonlocal para
        if para: blocks.append(' '.join(para).strip()); para=[]
    def add_text(t):
        if para and para[-1].endswith('-') and re.match(r'[a-záéíóöőúüű]',t):
            m1=re.search(r'([^\W\d_]+)-$',para[-1]); m2=re.match(r'([^\W\d_]+)',t)
            if m1 and m2:
                joined=(m1.group(1)+m2.group(1)).lower(); hy=(m1.group(1)+'-'+m2.group(1)).lower()
                if vocab[hy]>vocab[joined]: para[-1]=para[-1]+t
                else: para[-1]=para[-1][:-1]+t
                return
        para.append(t)
    for ls in pages:
        prev=None
        for l in ls:
            txt=parts_to_text(l['parts'])
            if l.get('figure'):
                flush(); blocks.append(txt); prev=None; continue
            # headings
            if l['size']>=14 and l['bold'] or l['size']>=17:
                flush()
                h='#' if l['size']>=20 else ('##' if l['size']>=17 else '###')
                t=parts_to_text(l['parts'],plain=True)
                if blocks and blocks[-1].startswith(h+' ') and prev is not None and prev.get('head')==h: blocks[-1]+=' '+t
                else: blocks.append(h+' '+t)
                l['head']=h; prev=l; continue
            only_math=not l['has_text'] and any(p['m'] for p in l['parts'])
            if only_math and l['x0']>100 and len(l['parts'])==1:
                flush(); blocks.append('$$'+l['parts'][0]['tex']+'$$'); prev=l; continue
            if only_math and l['x0']>100:
                flush(); blocks.append('$$'+' '.join(p['tex'] if p['m'] else p['s'] for p in l['parts'])+'$$'); prev=l; continue
            txt=re.sub(r'(?:\s*\\?\.){4,}\s*',' … ',txt)
            toc='…' in txt
            newp=False
            if prev is None: newp=True
            else:
                dy=l['y']-prev['y']
                if dy>pitch*1.55 or dy<0: newp=True
                elif l['label_end'] is not None: newp=True
                elif 80<=l['x0']<=92 and prev['x0']<=78: newp=True
                elif prev['x1']<470 and re.search(r'[.:?!]\*?$',parts_to_text(prev['parts'])) and not l['x0']>96 : newp=True
            if toc: newp=True
            if newp: flush()
            add_text(txt); prev=l
        # page boundary: do not flush; paragraph may continue
    flush()
    md='\n\n'.join(b for b in blocks if b.strip())+'\n'
    md=md.replace('$ $',' ')
    # merge emphasis split at line breaks: *line one* *line two*
    for mk in (r'\*\*',r'\*'):
        pat=re.compile(mk+r'([^*\n$]+)'+mk+r' '+mk+r'([^*\n$]+)'+mk)
        while True:
            md2=pat.sub(lambda m:mk.replace('\\','')+m.group(1)+' '+m.group(2)+mk.replace('\\',''),md)
            if md2==md: break
            md=md2
    # TeX `` '' quotes in prose (not '' primes inside math)
    parts=re.split(r'(\$\$.*?\$\$|\$[^$\n]*\$)',md,flags=re.S)
    for i in range(0,len(parts),2):
        parts[i]=parts[i].replace('``','„').replace("''",'”')
    md=''.join(parts)
    open(out,'w',encoding='utf-8').write(md)
    return md

USAGE = """
  pdf2md - TeX/LaTeX PDF  ->  Markdown with LaTeX math ($x^{2}$, \\frac{}{}, \\sqrt{}, matrices)

  USAGE
    python3 pdf2md.py <input.pdf> <output.md> [first_page] [last_page]

  EXAMPLES
    python3 pdf2md.py book.pdf book.md          convert the whole file
    python3 pdf2md.py book.pdf part.md 20 40    convert pages 20-40 only

  REQUIRES
    pip install pymupdf        (~25 MB, nothing else)

  NOTES
    * Works best on PDFs made with LaTeX (Computer Modern fonts).
    * Output is UTF-8 (Hungarian and other accents are rebuilt).
"""

if __name__=='__main__':
    a=sys.argv
    if len(a)<3 or a[1] in ('-h','--help'):
        print(USAGE); sys.exit(0 if len(a)>1 and a[1] in ('-h','--help') else 1)
    if not os.path.isfile(a[1]):
        print("Error: file not found: "+a[1]); print(USAGE); sys.exit(1)
    try:
        first=int(a[3]) if len(a)>3 else 1
        last=int(a[4]) if len(a)>4 else None
    except ValueError:
        print("Error: page numbers must be integers."); print(USAGE); sys.exit(1)
    convert(a[1],a[2],first,last,(os.path.splitext(a[2])[0]+'_figs'))
    print("Done -> "+a[2])
