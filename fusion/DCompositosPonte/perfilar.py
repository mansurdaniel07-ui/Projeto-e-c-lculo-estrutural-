# D. Compósitos — Perfilar linhas no Fusion (rápido)
# Marca as linhas do esboço, escolhe o tubo da nossa lista e cria todos os perfis de uma vez,
# com meia-esquadria 45° ou 90°, sem um passo da linha do tempo por peça (corpo base único).
# Tudo aqui em CENTÍMETROS (unidade interna do Fusion); medidas da lista em mm.
import adsk.core, adsk.fusion, math, traceback, time

POL = [('3/4"', 19.05), ('1"', 25.4), ('1 1/4"', 31.75), ('1 1/2"', 38.1), ('2"', 50.8), ('3"', 76.2)]
TIPOS = [
    ('quad', 'Metalon quadrado', [('%d×%d' % (v, v), v, v) for v in (20, 25, 30, 40, 50, 60, 80, 100)]),
    ('ret', 'Metalon retangular', [('%d×%d' % (a, b), a, b) for a, b in ((30, 20), (40, 20), (50, 20), (50, 30), (60, 40), (80, 40), (100, 40), (100, 50))]),
    ('red', 'Tubo redondo', [('Ø ' + t, v, v) for t, v in POL]),
    ('cant', 'Cantoneira', [(t + ' × ' + t, v, v) for t, v in POL]),
    ('chata', 'Barra chata', [(t, v, v) for t, v in POL]),
]
BITOLAS = [('Chapa 20 (0,90 mm)', .90), ('Chapa 18 (1,20 mm)', 1.20), ('Chapa 16 (1,50 mm)', 1.50), ('Chapa 14 (1,90 mm)', 1.90),
           ('Chapa 13 (2,25 mm)', 2.25), ('Chapa 12 (2,65 mm)', 2.65), ('Chapa 11 (3,00 mm)', 3.00), ('3/16" (4,75 mm)', 4.75), ('1/4" (6,35 mm)', 6.35)]
POS = ['Por FORA (a linha é a medida de fora)', 'No MEIO (linha no centro do tubo)', 'Por DENTRO (a linha é a medida de dentro)']
CANTOS = ['Meia-esquadria 45°', '90° (a mais comprida passa)']


# ---------------------------------------------------------------- vetores simples (listas de 3)
def sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def add(a, b): return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
def mul(a, k): return [a[0] * k, a[1] * k, a[2] * k]
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def norm(a): return math.sqrt(dot(a, a))
def unit(a):
    n = norm(a) or 1.0
    return [a[0] / n, a[1] / n, a[2] / n]


def eixos(d, up):
    """e1 = largura (deitada), e2 = altura; para linha em pé, e1/e2 nos eixos de baixo"""
    if abs(dot(d, up)) > 0.95:
        ref = [1, 0, 0] if abs(d[0]) < 0.9 else [0, 1, 0]
        e1 = unit(sub(ref, mul(d, dot(ref, d))))
        e2 = unit(cross(d, e1))
    else:
        e2 = unit(sub(up, mul(d, dot(up, d))))
        e1 = unit(cross(e2, d))
    return e1, e2


class Barra:
    def __init__(s, i, A, B, ln):
        s.i, s.A, s.B, s.ln = i, A, B, ln
        s.L = norm(sub(B, A))
        s.d = unit(sub(B, A))


def meia(b, u):
    """meia largura da seção da barra b medida na direção u"""
    if b.tipo == 'red':
        return b.a / 2 * math.sqrt(max(0.0, 1 - dot(b.d, u) ** 2))
    return abs(dot(b.e1, u)) * b.a / 2 + abs(dot(b.e2, u)) * b.b / 2


def faces(b, u, os, P):
    """ponta da barra b (u = para dentro dela) que topa nos ferros os: corta no plano da FACE de cada um
    (diagonal sai com o corte inclinado, encostando certinho); quase paralela = corte reto como antes"""
    pls = []
    for o in os:
        if o.tipo == 'red':
            w = sub(u, mul(o.d, dot(u, o.d)))
            cs = [(unit(w), o.a / 2)] if norm(w) > 1e-6 else []
        else:
            cs = [(o.e1, o.a / 2), (mul(o.e1, -1), o.a / 2), (o.e2, o.b / 2), (mul(o.e2, -1), o.b / 2)]
        n, h = max(cs, key=lambda c: dot(c[0], u)) if cs else (u, 0.0)
        if dot(n, u) > 0.2:
            Pf = add(add(P, o.D), mul(n, h))
        else:
            n = u
            Pf = add(add(P, b.D), mul(u, dot(o.D, u) + meia(o, u)))
        if not any(dot(n, q[1]) > 0.999 and abs(dot(sub(Pf, q[0]), n)) < 0.01 for q in pls):
            pls.append((Pf, n))
    return ('f', pls)


def junta(barras, tol=0.02):
    """linhas seguidas na mesma reta viram uma peça só (o tubo passa inteiro)"""
    pai = list(range(len(barras)))

    def acha(x):
        while pai[x] != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x
    for x in range(len(barras)):
        for y in range(x + 1, len(barras)):
            bx, by = barras[x], barras[y]
            if abs(dot(bx.d, by.d)) < 0.9999:
                continue
            if any(norm(sub(p, q)) < tol for p in (bx.A, bx.B) for q in (by.A, by.B)):
                pai[acha(x)] = acha(y)
    grupos = {}
    for k in range(len(barras)):
        grupos.setdefault(acha(k), []).append(barras[k])
    out = []
    for g in grupos.values():
        if len(g) == 1:
            out.append(g[0])
            continue
        d = g[0].d
        pts = [p for b in g for p in (b.A, b.B)]
        ts = [dot(p, d) for p in pts]
        A, B = pts[ts.index(min(ts))], pts[ts.index(max(ts))]
        nb = Barra(g[0].i, A, B, [b.ln for b in g])
        out.append(nb)
    return out


def calcula(barras, cfg, up):
    """seção, deslocamento (por fora/dentro) e o que fazer em cada ponta"""
    tol = 0.02   # cm
    nos = []

    def no_de(p):
        for k, q in enumerate(nos):
            if norm(sub(p, q)) < tol:
                return k
        nos.append(p)
        return len(nos) - 1
    for b in barras:
        b.na, b.nb = no_de(b.A), no_de(b.B)
    cen = [sum(p[i] for p in nos) / len(nos) for i in range(3)]
    # barras que passam por um nó (o nó fica no meio delas)
    passa = {}
    for k, P in enumerate(nos):
        for b in barras:
            t = dot(sub(P, b.A), b.d)
            if tol < t < b.L - tol and norm(sub(sub(P, b.A), mul(b.d, t))) < tol:
                passa.setdefault(k, []).append(b)
    viz = {}
    for b in barras:
        for k in (b.na, b.nb):
            for o in barras:
                if o is not b and (k in (o.na, o.nb)):
                    viz.setdefault(b.i, []).append(o)
            for o in passa.get(k, []):
                if o is not b:
                    viz.setdefault(b.i, []).append(o)
        for k, lst in passa.items():
            if b in lst:
                for o in barras:
                    if o is not b and k in (o.na, o.nb):
                        viz.setdefault(b.i, []).append(o)
    for b in barras:
        b.tipo, b.a, b.b, b.t = cfg['tipo'], cfg['a'], cfg['b'], cfg['t']
        # plano do quadro: normal que mais vizinhos dão (empate: o mais deitado)
        cands = []
        for o in viz.get(b.i, []):
            n = cross(b.d, o.d)
            if norm(n) > 1e-3:
                n = unit(n)
                if dot(n, up) < -1e-9 or (abs(dot(n, up)) <= 1e-9 and sum(n) < 0):
                    n = mul(n, -1)
                for c in cands:
                    if abs(dot(c[1], n)) > 0.999:
                        c[0] += 1
                        break
                else:
                    cands.append([1, n])
        AX = ([1, 0, 0], [0, 1, 0], [0, 0, 1])
        perp = [e for e in AX if abs(dot(e, b.d)) < 0.02]
        b.inc = len(perp) == 0          # fora de todo plano no esquadro (diagonal de face torta)
        b.eixo = len(perp) == 2         # peça no eixo X/Y/Z
        if len(perp) == 2:
            # peça no eixo: tubo no esquadro (deitada = de pé no chão; em pé = lados em X e Y)
            if abs(dot(b.d, up)) < 0.05:
                b.e2 = list(up)
                b.e1 = unit(cross(b.e2, b.d))
            else:
                b.e1, b.e2 = eixos(b.d, up)
        elif len(perp) == 1:
            # inclinada num plano no esquadro (perna do triângulo): lado do tubo rente a esse plano
            b.e2 = list(perp[0])
            b.e1 = unit(cross(b.e2, b.d))
        elif cands:
            cands.sort(key=lambda c: (c[0], abs(dot(c[1], up))), reverse=True)
            b.e2 = cands[0][1]
            b.e1 = unit(cross(b.e2, b.d))
        else:
            b.e1, b.e2 = eixos(b.d, up)
        if cfg.get('girar'):
            b.e1, b.e2 = b.e2, b.e1
        b.D = [0.0, 0.0, 0.0]
        if cfg['pos'] != 1:
            meio = mul(add(b.A, b.B), 0.5)
            c = sub(cen, meio)
            c = sub(c, mul(b.d, dot(c, b.d)))
            s = 1 if cfg['pos'] == 0 else -1
            for e, h, o in (((b.e2, b.b / 2, b.e1),) if b.inc else ((b.e1, b.a / 2, b.e2), (b.e2, b.b / 2, b.e1))):
                v = dot(c, e)
                # só anda se a peça é BEIRA do quadro (os pontos do mesmo plano ficam todos de um lado);
                # diagonal/reforço no meio do quadro fica centrada na linha
                lados = [dot(sub(q, b.A), e) for q in nos if abs(dot(sub(q, b.A), o)) < 0.05]
                if any(x > 0.05 for x in lados) and any(x < -0.05 for x in lados):
                    continue
                if abs(v) > 0.5:      # o centro do projeto está para esse lado (mais de 5 mm)
                    b.D = add(b.D, mul(e, s * h * (1 if v > 0 else -1)))
        b.ponta = {}
    # cada nó: quem passa, quem faz meia-esquadria, quem topa
    por_no = {}
    for b in barras:
        por_no.setdefault(b.na, []).append((b, 'a'))
        por_no.setdefault(b.nb, []).append((b, 'b'))
    for k, lst in por_no.items():
        P = nos[k]
        us = {}
        for b, p in lst:
            us[(b.i, p)] = b.d if p == 'a' else mul(b.d, -1)   # direção para dentro da barra
        if passa.get(k):
            topam(lst, us, passa[k], P)
            continue
        if len(lst) == 1:
            b, p = lst[0]
            lst[0][0].ponta[p] = ('t', 0.0)
            continue
        # par principal
        par = None
        for x in range(len(lst)):
            for y in range(x + 1, len(lst)):
                ux, uy = us[(lst[x][0].i, lst[x][1])], us[(lst[y][0].i, lst[y][1])]
                if dot(ux, uy) < -0.999:
                    par = ('col', x, y)
        if par is None:
            best = None
            for x in range(len(lst)):
                for y in range(x + 1, len(lst)):
                    ux, uy = us[(lst[x][0].i, lst[x][1])], us[(lst[y][0].i, lst[y][1])]
                    n = cross(ux, uy)
                    if norm(n) < 1e-6:
                        continue
                    nu = unit(n)
                    sc = max(abs(v) for v in nu) + (0.5 if abs(dot(ux, uy)) < 0.05 else 0) + 0.1 * abs(dot(nu, up))
                    if best is None or sc > best[0]:
                        best = (sc, x, y)
            par = ('can', best[1], best[2]) if best else ('col', 0, 1)
        _, x, y = par
        prin = [lst[x], lst[y]]
        outros = [z for j, z in enumerate(lst) if j not in (x, y)]
        bx, px = lst[x]
        by, py = lst[y]
        ux, uy = us[(bx.i, px)], us[(by.i, py)]
        if par[0] == 'col':
            bx.ponta[px] = ('t', 0.0)
            by.ponta[py] = ('t', 0.0)
        elif cfg['cantos'] == 0:
            # meia-esquadria: plano pelo encontro das linhas deslocadas, normal ux − uy
            p1, p2 = add(P, bx.D), add(P, by.D)
            w = sub(p1, p2)
            a_, b_, c_ = dot(ux, ux), dot(ux, uy), dot(uy, uy)
            d_, e_ = dot(ux, w), dot(uy, w)
            den = a_ * c_ - b_ * b_ or 1e-9
            s1 = (b_ * e_ - c_ * d_) / den
            s2 = (a_ * e_ - b_ * d_) / den
            Pc = mul(add(add(p1, mul(ux, s1)), add(p2, mul(uy, s2))), 0.5)
            nrm = unit(sub(ux, uy))
            bx.ponta[px] = ('p', Pc, nrm)              # fica o lado +nrm
            by.ponta[py] = ('p', Pc, mul(nrm, -1))
        else:
            lx = bx.L
            ly = by.L
            pas, top = ((bx, px, ux), (by, py, uy)) if lx >= ly else ((by, py, uy), (bx, px, ux))
            bp, pp, up_ = pas
            bt, pt, ut = top
            bp.ponta[pp] = ('t', dot(bt.D, up_) - meia(bt, up_))
            bt.ponta[pt] = faces(bt, ut, [bp], P)
        if outros:
            topam(outros, us, [o for o, _ in prin], P)
    return nos


def topam(lst, us, base, P):
    """pontas que topam num nó: cada uma corta na face dos ferros de base (os que passam / o par do canto),
    a inclinada também na face das peças no esquadro que chegam ali, e duas inclinadas que chegam juntas
    se encontram no plano do MEIO entre elas (V) — não entram uma na outra"""
    for b, p in lst:
        u = us[(b.i, p)]
        os = list(base)
        if not b.eixo:
            os += [o for o, q in lst if o is not b and o.eixo]
        tipo, pls = faces(b, u, os, P)
        if not b.eixo:
            for o, q in lst:
                uo = us[(o.i, q)]
                if o is b or o.eixo or dot(u, uo) < -0.2:
                    continue
                n = sub(u, uo)
                if norm(n) < 1e-6:
                    continue
                pls.append((add(P, mul(add(b.D, o.D), 0.5)), unit(n)))
        b.ponta[p] = (tipo, pls)


def caixa(tbm, c, l, w, L, W, H):
    obb = adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*c), adsk.core.Vector3D.create(*l), adsk.core.Vector3D.create(*w), L, W, H)
    return tbm.createBox(obb)


def corpo_de(tbm, b, ext):
    """corpo temporário da barra b, comprido além das pontas (ext em cm)"""
    O = add(b.A, b.D)
    t0, t1 = -ext, b.L + ext
    meio = add(O, mul(b.d, (t0 + t1) / 2))
    Lc = t1 - t0
    a, bb, t = b.a, b.b, b.t
    if b.tipo == 'red':
        p0, p1 = add(O, mul(b.d, t0)), add(O, mul(b.d, t1))
        P0, P1 = adsk.core.Point3D.create(*p0), adsk.core.Point3D.create(*p1)
        out = tbm.createCylinderOrCone(P0, a / 2, P1, a / 2)
        if t * 2 < a:
            inn = tbm.createCylinderOrCone(P0, a / 2 - t, P1, a / 2 - t)
            tbm.booleanOperation(out, inn, adsk.fusion.BooleanTypes.DifferenceBooleanType)
        return out
    if b.tipo in ('quad', 'ret'):
        out = caixa(tbm, meio, b.d, b.e1, Lc, a, bb)
        if t * 2 < min(a, bb):
            inn = caixa(tbm, meio, b.d, b.e1, Lc + 1, a - 2 * t, bb - 2 * t)
            tbm.booleanOperation(out, inn, adsk.fusion.BooleanTypes.DifferenceBooleanType)
        return out
    if b.tipo == 'cant':
        # L com o canto para fora (lado −e1/−e2 do retângulo a×b)
        c1 = add(meio, mul(b.e2, -bb / 2 + t / 2))
        out = caixa(tbm, c1, b.d, b.e1, Lc, a, t)
        c2 = add(meio, mul(b.e1, -a / 2 + t / 2))
        aba = caixa(tbm, c2, b.d, b.e1, Lc, t, bb)
        tbm.booleanOperation(out, aba, adsk.fusion.BooleanTypes.UnionBooleanType)
        return out
    # barra chata: largura a, espessura t
    return caixa(tbm, meio, b.d, b.e1, Lc, a, t)


def corta(tbm, corpo, P, nrm_tira, S):
    """tira do corpo tudo que fica do lado nrm_tira do plano por P"""
    n = unit(nrm_tira)
    ref = [1, 0, 0] if abs(n[0]) < 0.9 else [0, 1, 0]
    w = unit(cross(n, ref))
    c = add(P, mul(n, S / 2))
    tbm.booleanOperation(corpo, caixa(tbm, c, n, w, S, S, S), adsk.fusion.BooleanTypes.DifferenceBooleanType)


def angulos(b, fs):
    """ângulo de cada ponta (0 = reto, 45 = meia-esquadria…) pelas faces planas do corpo pronto"""
    out = {'a': set(), 'b': set()}
    for n, p, ar in fs:
        c = abs(dot(unit(n), b.d))
        if c < 0.02 or ar < 0.05 * b.a * b.b:      # lateral do tubo ou lasquinha
            continue      # lateral do tubo
        t = dot(sub(p, b.A), b.d)
        g = round(math.degrees(math.acos(min(1.0, c))) * 2) / 2
        out['a' if t < b.L / 2 else 'b'].add(g)
    return {k: sorted(v) for k, v in out.items()}


def txt_ang(v):
    if not v or v == [0.0]:
        return 'reto 90°'
    v = [x for x in v if x > 0.4] or v
    f = lambda x: ('%g' % x).replace('.', ',') + '°'
    return f(v[0]) if len(v) == 1 else 'em V ' + ' / '.join(f(x) for x in v)


def plano_varas(pecas, vara=6000, serra=3):
    """pecas = [(mm, letra)] → varas de 6 m: maiores primeiro, cada uma na primeira vara onde cabe"""
    varas = []
    for mm, le in sorted(pecas, reverse=True):
        for v in varas:
            if v['sobra'] >= mm + (serra if v['pc'] else 0):
                v['sobra'] -= mm + (serra if v['pc'] else 0)
                v['pc'].append((mm, le))
                break
        else:
            varas.append({'pc': [(mm, le)], 'sobra': vara - mm})
    return varas


def relatorio(barras, nome_p, cfg, doc):
    """monta a lista de corte (peças com letra, ângulo de cada ponta) e o plano das varas de 6 m em HTML"""
    grupos = {}
    for b in barras:
        k = (b.corte, tuple(sorted([txt_ang(b.ang['a']), txt_ang(b.ang['b'])])))
        grupos.setdefault(k, []).append(b)
    ordem = sorted(grupos.items(), key=lambda kv: (-kv[0][0], kv[0][1]))
    letras = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    linhas, pecas = [], []
    for j, ((mm, angs), bs) in enumerate(ordem):
        le = letras[j % 26] + ('' if j < 26 else str(j // 26))
        for b in bs:
            b.letra = le
            pecas.append((mm, le))
        linhas.append((le, len(bs), mm, angs[0], angs[1]))
    varas = plano_varas(pecas)
    pos = ['POR FORA (a linha é a medida de fora)', 'NO MEIO (linha no centro do tubo)', 'POR DENTRO (a linha é a medida de dentro)'][cfg['pos']]
    esc = lambda t: str(t).replace('&', '&amp;').replace('<', '&lt;')
    h = ['<!doctype html><meta charset="utf-8"><title>Lista de corte</title><style>body{font:15px Arial;margin:24px;color:#222}'
         'h1{font-size:20px;margin:0}h2{font-size:16px;margin:22px 0 8px;color:#F98202}table{border-collapse:collapse}'
         'td,th{border:1px solid #bbb;padding:5px 10px;text-align:left}th{background:#eee}.v{margin:6px 0}'
         '.b{display:flex;height:30px;border:1px solid #555;width:100%;max-width:900px}.p{border-right:2px solid #F98202;'
         'background:#e9eef3;font-size:12px;display:flex;align-items:center;justify-content:center;overflow:hidden;white-space:nowrap}'
         '.s{background:repeating-linear-gradient(45deg,#fff,#fff 4px,#ddd 4px,#ddd 8px)}small{color:#666}</style>',
         '<h1>D. Compósitos — Lista de corte</h1><small>%s · %s · %s</small>' % (esc(doc), time.strftime('%d/%m/%Y %H:%M'), esc(nome_p)),
         '<p>Medidas pela linha do desenho: <b>%s</b>. Medida = ponta a ponta no lado mais comprido. '
         'Ângulo = quanto o corte sai do reto (45° = meia-esquadria).</p>' % pos,
         '<h2>Peças para cortar</h2><table><tr><th>Peça</th><th>Qtd</th><th>Medida</th><th>Ponta 1</th><th>Ponta 2</th></tr>']
    for le, n, mm, a1, a2 in linhas:
        h.append('<tr><td><b>%s</b></td><td>%d</td><td>%d mm</td><td>%s</td><td>%s</td></tr>' % (le, n, mm, a1, a2))
    tot = sum(mm for mm, _ in pecas)
    h.append('</table><p>Total: %d peças · %,d mm de tubo</p>'.replace(',d', 'd') % (len(pecas), tot))
    h.append('<h2>Como cortar as varas de 6 m (%d vara%s · %s)</h2><small>serra de 3 mm entre peças; listrado = sobra</small>' % (
        len(varas), '' if len(varas) == 1 else 's', esc(nome_p)))
    for i, v in enumerate(varas):
        h.append('<div class="v">Vara %d: %s · sobra %d mm<div class="b">' % (
            i + 1, ' + '.join('%s %d' % (le, mm) for mm, le in v['pc']), v['sobra']))
        for mm, le in v['pc']:
            h.append('<div class="p" style="width:%.2f%%">%s %d</div>' % (mm / 60.0, le, mm))
        h.append('<div class="s" style="width:%.2f%%"></div></div></div>' % (max(0, v['sobra']) / 60.0))
    return ''.join(h), linhas, varas


def faz_corpos(barras, cfg, up):
    tbm = adsk.fusion.TemporaryBRepManager.get()
    barras = junta(barras)
    calcula(barras, cfg, up)
    ext = max(cfg['a'], cfg['b']) * 5 + 1      # diagonal precisa de sobra para o corte inclinado
    out = []
    for b in barras:
        S = (max(cfg['a'], cfg['b']) + ext) * 6 + 10
        corpo = corpo_de(tbm, b, ext)
        for p in ('a', 'b'):
            info = b.ponta.get(p, ('t', 0.0))
            base = b.A if p == 'a' else b.B
            u = b.d if p == 'a' else mul(b.d, -1)          # para dentro da barra
            if info[0] == 'p':
                corta(tbm, corpo, info[1], mul(info[2], -1), S)
            elif info[0] == 'f':
                for Pf, n in info[1]:
                    corta(tbm, corpo, Pf, mul(n, -1), S)
            else:
                Pt = add(add(base, b.D), mul(u, info[1]))
                corta(tbm, corpo, Pt, mul(u, -1), S)
        # medida de corte = ponta mais comprida
        vs = corpo.vertices
        ts = []
        for k in range(vs.count):
            g = vs.item(k).geometry
            ts.append(dot(sub([g.x, g.y, g.z], b.A), b.d))
        b.corte = round((max(ts) - min(ts)) * 10) if ts else round(b.L * 10)
        fs = []
        for k in range(corpo.faces.count):
            fc = corpo.faces.item(k)
            pl = adsk.core.Plane.cast(fc.geometry)
            if pl:
                nn, pp = pl.normal, fc.pointOnFace
                fs.append(([nn.x, nn.y, nn.z], [pp.x, pp.y, pp.z], fc.area))
        b.ang = angulos(b, fs)
        out.append((b, corpo))
    return out


def _versao():
    try:
        import atualiza
        return time.strftime('%d/%m %H:%M', time.localtime(atualiza.versao_local()))
    except Exception:
        return '?'


def _diag(barras, cfg, up):
    """manda as linhas usadas (cm) para o servidor e devolve um código curto: o assistente lê e testa igualzinho"""
    try:
        import json, ssl, os, urllib.request
        dados = {'v': _versao(), 'cfg': cfg, 'up': up,
                 'linhas': [[[round(x, 4) for x in b.A], [round(x, 4) for x in b.B]] for b in barras]}
        ca = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cacert.pem')
        ctx = ssl.create_default_context(cafile=ca) if os.path.exists(ca) else ssl.create_default_context()
        req = urllib.request.Request('https://dcompositos-projetos.pages.dev/api/fusion', method='POST',
                                     data=json.dumps({'a': 'diag', 'dados': dados}).encode('utf-8'),
                                     headers={'content-type': 'application/json', 'user-agent': 'DCompositosPonte/1'})
        with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
            return json.loads(r.read().decode('utf-8')).get('cod') or ''
    except Exception:
        return ''


# ---------------------------------------------------------------- comando do Fusion
CMD = 'dcPerfilarCmd'
_hs = []


def _linhas_do(ent, lst):
    if isinstance(ent, adsk.fusion.SketchLine):
        lst.append(ent)
    elif isinstance(ent, adsk.fusion.Sketch):
        for i in range(ent.sketchCurves.sketchLines.count):
            ln = ent.sketchCurves.sketchLines.item(i)
            if not ln.isConstruction:
                lst.append(ln)


def _sel(inputs):
    s = adsk.core.SelectionCommandInput.cast(inputs.itemById('linhas'))
    lst = []
    for i in range(s.selectionCount):
        _linhas_do(s.selection(i).entity, lst)
    vistos, uni = set(), []
    for ln in lst:
        k = ln.entityToken
        if k not in vistos:
            vistos.add(k)
            uni.append(ln)
    return uni


def _medidas(inputs):
    tp = adsk.core.DropDownCommandInput.cast(inputs.itemById('tipo')).selectedItem.index
    md = adsk.core.DropDownCommandInput.cast(inputs.itemById('medida'))
    md.listItems.clear()
    for k, (nome, a, b) in enumerate(TIPOS[tp][2]):
        md.listItems.add(nome + ' mm' if TIPOS[tp][0] in ('quad', 'ret') else nome, k == (3 if TIPOS[tp][0] == 'quad' else 0), '')
    par = inputs.itemById('parede')
    par.isVisible = TIPOS[tp][0] not in ('chata',)


class _Criado(adsk.core.CommandCreatedEventHandler):
    def __init__(s, app):
        super().__init__()
        s.app = app

    def notify(s, args):
        try:
            try:       # versão nova no site? troca as contas antes de abrir a janela
                import atualiza, importlib, sys
                tr = atualiza.atualiza(15)
                if 'atualiza.py' in tr:
                    importlib.reload(atualiza)
                if 'perfilar.py' in tr:
                    importlib.reload(sys.modules[__name__])
            except Exception:
                pass
            cmd = args.command
            ins = cmd.commandInputs
            sel = ins.addSelectionInput('linhas', 'Linhas', 'Toque nas linhas (ou num esboço inteiro)')
            sel.addSelectionFilter('SketchLines')
            sel.addSelectionFilter('Sketches')
            sel.setSelectionLimits(1, 0)
            tp = ins.addDropDownCommandInput('tipo', 'Perfil', adsk.core.DropDownStyles.TextListDropDownStyle)
            for k, (_, nome, _l) in enumerate(TIPOS):
                tp.listItems.add(nome, k == 0, '')
            ins.addDropDownCommandInput('medida', 'Medida', adsk.core.DropDownStyles.TextListDropDownStyle)
            pa = ins.addDropDownCommandInput('parede', 'Parede', adsk.core.DropDownStyles.TextListDropDownStyle)
            for k, (nome, _v) in enumerate(BITOLAS):
                pa.listItems.add(nome, k == 3, '')
            po = ins.addDropDownCommandInput('pos', 'A linha é a medida', adsk.core.DropDownStyles.TextListDropDownStyle)
            for k, nome in enumerate(POS):
                po.listItems.add(nome, k == 0, '')
            ca = ins.addDropDownCommandInput('cantos', 'Cantos', adsk.core.DropDownStyles.TextListDropDownStyle)
            for k, nome in enumerate(CANTOS):
                ca.listItems.add(nome, k == 0, '')
            ins.addBoolValueInput('girar', 'Girar o perfil 90°', True, '', False)
            _medidas(ins)
            h1 = _Mudou()
            cmd.inputChanged.add(h1)
            h2 = _Executa(s.app)
            cmd.execute.add(h2)
            _hs.extend([h1, h2])
        except Exception:
            s.app.userInterface.messageBox('Erro: ' + traceback.format_exc())


class _Mudou(adsk.core.InputChangedEventHandler):
    def notify(s, args):
        if args.input.id == 'tipo':
            _medidas(args.inputs)


class _Executa(adsk.core.CommandEventHandler):
    def __init__(s, app):
        super().__init__()
        s.app = app

    def notify(s, args):
        app = s.app
        try:
            ins = args.command.commandInputs
            lns = _sel(ins)
            if not lns:
                return
            tp = TIPOS[ins.itemById('tipo').selectedItem.index]
            nome_m, a, b = tp[2][ins.itemById('medida').selectedItem.index]
            par = BITOLAS[ins.itemById('parede').selectedItem.index]
            t = par[1] if tp[0] != 'chata' else (4.75 if a <= 38.1 else 6.35)
            cfg = {'tipo': tp[0], 'a': a / 10.0, 'b': b / 10.0, 't': t / 10.0, 'pos': ins.itemById('pos').selectedItem.index,
                   'cantos': ins.itemById('cantos').selectedItem.index, 'girar': ins.itemById('girar').value}
            if tp[0] == 'red':
                cfg['b'] = cfg['a']
            zup = True
            try:
                zup = app.preferences.generalPreferences.defaultModelingOrientation == adsk.core.DefaultModelingOrientations.ZUpModelingOrientation
            except Exception:
                pass
            up = [0, 0, 1] if zup else [0, 1, 0]
            barras = []
            for i, ln in enumerate(lns):
                g = ln.worldGeometry
                A = [g.startPoint.x, g.startPoint.y, g.startPoint.z]
                B = [g.endPoint.x, g.endPoint.y, g.endPoint.z]
                if norm(sub(B, A)) < 0.05:
                    continue
                # de baixo para cima / da menor coordenada para a maior
                if dot(sub(B, A), up) < -1e-6 or (abs(dot(sub(B, A), up)) <= 1e-6 and sum(sub(B, A)) < 0):
                    A, B = B, A
                barras.append(Barra(i, A, B, ln))
            res = faz_corpos(barras, cfg, up)
            des = adsk.fusion.Design.cast(app.activeProduct)
            root = des.rootComponent
            nome_p = tp[1] + ' ' + nome_m + ('' if tp[0] == 'chata' else ' ' + par[0].split(' (')[0])
            bf = None
            if des.designType == adsk.fusion.DesignTypes.ParametricDesignType:
                bf = root.features.baseFeatures.add()
                bf.startEdit()
            try:
                html, linhas_l, varas = relatorio([b for b, _ in res], nome_p, cfg, app.activeDocument.name)
            except Exception:
                html, linhas_l, varas = '', [], []
            feitos = []
            for b, corpo in res:
                bd = root.bRepBodies.add(corpo, bf) if bf else root.bRepBodies.add(corpo)
                try:
                    bd.name = '%s — %s %d mm' % (getattr(b, 'letra', ''), nome_p, b.corte)
                except Exception:
                    pass
                feitos.append((b, bd))
            if bf:
                bf.finishEdit()
                bf.name = 'Perfis — ' + nome_p
            txt = '\n'.join('%s  %d × %d mm  ·  %s / %s' % (le, n, mm, a1, a2) for le, n, mm, a1, a2 in linhas_l)
            if varas:
                txt += '\n\nVaras de 6 m: %d (o plano de corte abriu no navegador)' % len(varas)
            if html:
                try:
                    import os, webbrowser
                    pasta = os.path.join(os.path.expanduser('~'), 'Documents', 'D Compositos')
                    os.makedirs(pasta, exist_ok=True)
                    arq = os.path.join(pasta, 'Lista de corte %s.html' % time.strftime('%Y-%m-%d %H-%M-%S'))
                    with open(arq, 'w', encoding='utf-8') as fh:
                        fh.write(html)
                    webbrowser.open('file:///' + arq.replace('\\', '/'))
                    txt += '\nArquivo: ' + arq
                except Exception:
                    pass
            cod = _diag(barras, cfg, up)
            app.userInterface.messageBox('%d perfil(is) %s criados.\n\nLista de corte:\n%s\n\nVersão %s%s' % (
                len(res), nome_p, txt, _versao(), ('  ·  código para o assistente: ' + cod) if cod else ''), 'D. Compósitos — Perfilar')
        except Exception:
            app.userInterface.messageBox('Erro ao perfilar:\n' + traceback.format_exc(), 'D. Compósitos — Perfilar')


def liga(app, ui):
    cd = ui.commandDefinitions.itemById(CMD) or ui.commandDefinitions.addButtonDefinition(
        CMD, 'Perfilar D. Compósitos', 'Marca as linhas e escolhe o tubo: cria os perfis com corte 45°/90° de uma vez', '')
    h = _Criado(app)
    cd.commandCreated.add(h)
    _hs.append(h)
    for pid in ('SolidScriptsAddinsPanel', 'SolidCreatePanel'):
        p = ui.allToolbarPanels.itemById(pid)
        if p and not p.controls.itemById(CMD):
            c = p.controls.addCommand(cd)
            try:
                c.isPromoted = pid == 'SolidCreatePanel'
            except Exception:
                pass
    return cd


def desliga(ui):
    for pid in ('SolidScriptsAddinsPanel', 'SolidCreatePanel'):
        p = ui.allToolbarPanels.itemById(pid)
        c = p.controls.itemById(CMD) if p else None
        if c:
            c.deleteMe()
    cd = ui.commandDefinitions.itemById(CMD)
    if cd:
        cd.deleteMe()
