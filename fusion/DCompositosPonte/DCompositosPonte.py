# D. Compósitos — Ponte iPad ⇄ Fusion 360 (suplemento / add-in)
# Instalação: Utilitários → Suplementos (Shift+S) → aba Suplementos → "+" → escolher esta pasta → Executar
#             (marque "Executar na inicialização" para ficar sempre ligado).
# O Fusion trabalha em CENTÍMETROS: tudo que vem do app em mm é dividido por 10.
import adsk.core, adsk.fusion, traceback, json, os, sys, queue, math

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)
import importlib  # noqa: E402
import atualiza  # noqa: E402
_trocou = atualiza.atualiza()      # busca a versão nova no site antes de carregar o resto
import ponte_rede  # noqa: E402
import perfilar  # noqa: E402
if 'ponte_rede.py' in _trocou:
    importlib.reload(ponte_rede)
if 'perfilar.py' in _trocou:
    importlib.reload(perfilar)

app = adsk.core.Application.get()
ui = app.userInterface
EVENTO = 'dcPonteEvento'
BOTAO = 'dcPonteBotao'
_h = []            # guarda os handlers vivos
_fila = queue.Queue()
_ev = None
ponte = None
NS = 'DC'          # grupo dos atributos gravados nas peças


# ---------------------------------------------------------------- utilidades
def aviso(t):
    try:
        ui.messageBox(t, 'D. Compósitos — Ponte iPad')
    except Exception:
        pass


def zcima():
    try:
        return app.preferences.generalPreferences.defaultModelingOrientation == adsk.core.DefaultModelingOrientations.ZUpModelingOrientation
    except Exception:
        return True


def P3(v, zup=True):
    """mm do app (Z para cima) → ponto do Fusion em cm"""
    x, y, z = v[0] / 10.0, v[1] / 10.0, v[2] / 10.0
    return adsk.core.Point3D.create(x, y, z) if zup else adsk.core.Point3D.create(x, z, -y)


def mm_de(p, zup=True):
    return [round(p.x * 10, 3), round(p.y * 10, 3), round(p.z * 10, 3)] if zup else [round(p.x * 10, 3), round(-p.z * 10, 3), round(p.y * 10, 3)]


def design_do(projeto, ativar=True):
    """acha o arquivo aberto que veio deste projeto do app"""
    for i in range(app.documents.count):
        d = app.documents.item(i)
        try:
            des = adsk.fusion.Design.cast(d.products.itemByProductType('DesignProductType'))
            a = des.attributes.itemByName(NS, 'projeto') if des else None
            if a and a.value == projeto:
                if ativar and app.activeDocument != d:
                    d.activate()
                return des
        except Exception:
            pass
    return None


def mapa(des, nome):
    """id → ponto/linha do esboço (pelos atributos gravados; corpos ficam de fora)"""
    M = {}
    for a in des.findAttributes(NS, nome):
        try:
            if a.parent and a.parent.isValid and not isinstance(a.parent, adsk.fusion.BRepBody):
                M[a.value] = a.parent
        except Exception:
            pass
    return M


# ---------------------------------------------------------------- montar o projeto
def perfil_no_plano(sk, b, A, zup):
    """desenha a seção do perfil (laços em mm no plano e1/e2, centro A + D) no esboço sk"""
    e1, e2, D = b.get('e1') or [1, 0, 0], b.get('e2') or [0, 1, 0], b.get('D') or [0, 0, 0]

    def pt(u, v):
        q = [A[i] + D[i] + u * e1[i] + v * e2[i] for i in range(3)]
        return sk.modelToSketchSpace(P3(q, zup))
    lin = sk.sketchCurves.sketchLines
    for laco in b.get('secao', []):
        if laco.get('r'):
            sk.sketchCurves.sketchCircles.addByCenterRadius(pt(0, 0), laco['r'] / 10.0)
        else:
            ps = [pt(u, v) for u, v in laco['p']]
            for i in range(len(ps)):
                lin.addByTwoPoints(ps[i], ps[(i + 1) % len(ps)])


def escolhe_perfil(sk, n_lacos):
    best, area = None, -1
    for i in range(sk.profiles.count):
        pr = sk.profiles.item(i)
        if n_lacos >= 2 and pr.profileLoops.count >= 2:
            return pr
        a = pr.areaProperties().area
        if a > area:
            best, area = pr, a
    return best

ERRO1 = ['']
CORTE = [0, 0]   # pontas cortadas, pontas que o Fusion não dividiu


def corta_ponta(root, sk, corpo, vs, zup, antes):
    """corta o corpo no plano das 4 quinas da ponta (vs, mm) e fica com o pedaço maior"""
    pts = [sk.sketchPoints.add(sk.modelToSketchSpace(P3(v, zup))) for v in vs[:3]]
    pin = root.constructionPlanes.createInput()
    pin.setByThreePoints(pts[0], pts[1], pts[2])
    pl = root.constructionPlanes.add(pin)
    pl.isLightBulbOn = False
    si = root.features.splitBodyFeatures.createInput(corpo, pl, True)
    root.features.splitBodyFeatures.add(si)
    # pedaços = corpos que não existiam antes deste perfil
    bs = [root.bRepBodies.item(i) for i in range(root.bRepBodies.count)]
    bs = [x for x in bs if x.entityToken not in antes]
    if len(bs) < 2:
        CORTE[1] += 1
        return bs[0] if bs else corpo
    bs.sort(key=lambda x: x.volume, reverse=True)
    for x in bs[1:]:
        root.features.removeFeatures.add(x)
    CORTE[0] += 1
    return bs[0]


def assinatura(b, nos):
    """texto que muda quando a peça muda (pontas, seção, cortes, nome)"""
    r = lambda v: [round(float(x), 1) for x in v] if isinstance(v, (list, tuple)) else v
    q = {'a': r(nos.get(b['a'], [])), 'b': r(nos.get(b['b'], [])), 'n': b.get('nome', ''),
         's': b.get('secao'), 'e1': r(b.get('e1') or []), 'e2': r(b.get('e2') or []), 'D': r(b.get('D') or []),
         'va': [r(v) for v in (b.get('va') or [])], 'vb': [r(v) for v in (b.get('vb') or [])]}
    return json.dumps(q, sort_keys=True, separators=(',', ':'))


def faz_corpo(root, b, nos, zup, cam):
    """um perfil = caminho próprio no esboço cam + seção + sweep (+ corte das pontas)"""
    feats = root.features
    A, B = nos[b['a']], nos[b['b']]
    D = b.get('D') or [0, 0, 0]
    va, vb = b.get('va'), b.get('vb')
    dv = [B[i] - A[i] for i in range(3)]
    L = math.sqrt(sum(x * x for x in dv)) or 1.0
    d = [x / L for x in dv]
    corta = bool(va and vb and len(va) >= 3 and len(vb) >= 3)
    if corta:
        O = [A[i] + D[i] for i in range(3)]
        tt = lambda v: sum((v[i] - O[i]) * d[i] for i in range(3))
        t0 = min(tt(v) for v in va) - 3.0
        t1 = max(tt(v) for v in vb) + 3.0
    else:
        t0, t1 = 0.0, L
    p0 = [A[i] + d[i] * t0 for i in range(3)]
    p1 = [A[i] + d[i] * t1 for i in range(3)]
    cl = cam.sketchCurves.sketchLines.addByTwoPoints(cam.modelToSketchSpace(P3(p0, zup)), cam.modelToSketchSpace(P3(p1, zup)))
    path = feats.createPath(cl, False)
    pin = root.constructionPlanes.createInput()
    pin.setByDistanceOnPath(cl, adsk.core.ValueInput.createByReal(0))
    pl = root.constructionPlanes.add(pin)
    pl.isLightBulbOn = False
    s2 = root.sketches.add(pl)
    s2.name = 'Seção ' + b['id']
    perfil_no_plano(s2, b, p0, zup)
    pr = escolhe_perfil(s2, len(b['secao']))
    antes = set(root.bRepBodies.item(i).entityToken for i in range(root.bRepBodies.count))
    si = feats.sweepFeatures.createInput(pr, path, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    sw = feats.sweepFeatures.add(si)
    s2.isVisible = False
    corpo = sw.bodies.item(0)
    if corta:
        for vs in (va, vb):
            corpo = corta_ponta(root, cam, corpo, vs, zup, antes) or corpo
    nome = (b.get('nome') or b['id'])[:60]
    corpo.name = nome
    corpo.attributes.add(NS, 'barra', b['id'])
    corpo.attributes.add(NS, 'sig', assinatura(b, nos))
    sw.name = nome
    return corpo


def linhas(root, m, zup, nome, so=None):
    """esboço com os pontos e linhas do app (só as barras 'so', se dado); tira a marca das antigas"""
    des = adsk.fusion.Design.cast(root.parentDesign)
    velhos_n, velhos_b = mapa(des, 'no'), mapa(des, 'barra')
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.name = nome
    sk.isComputeDeferred = True
    pts, lins = {}, {}
    usa = None
    if so is not None:
        usa = set()
        for b in m.get('barras', []):
            if b['id'] in so:
                usa.add(b['a'])
                usa.add(b['b'])
    for n in m.get('nos', []):
        if usa is not None and n['id'] not in usa:
            continue
        o = velhos_n.get(n['id'])
        if o:
            try:
                o.attributes.itemByName(NS, 'no').deleteMe()
            except Exception:
                pass
        sp = sk.sketchPoints.add(sk.modelToSketchSpace(P3([n['x'], n['y'], n['z']], zup)))
        sp.attributes.add(NS, 'no', n['id'])
        pts[n['id']] = sp
    for b in m.get('barras', []):
        if so is not None and b['id'] not in so:
            continue
        o = velhos_b.get(b['id'])
        if o:
            try:
                o.attributes.itemByName(NS, 'barra').deleteMe()
            except Exception:
                pass
        if b['a'] in pts and b['b'] in pts:
            ln = sk.sketchCurves.sketchLines.addByTwoPoints(pts[b['a']], pts[b['b']])
            ln.attributes.add(NS, 'barra', b['id'])
            lins[b['id']] = ln
    sk.isComputeDeferred = False
    return sk, pts, lins


def montar(m):
    zup = zcima()
    nos = {n['id']: [n['x'], n['y'], n['z']] for n in m.get('nos', [])}
    CORTE[0] = CORTE[1] = 0
    ERRO1[0] = ''
    des = None if m.get('novo') else design_do(str(m.get('projeto', '')))
    if des:
        return atualizar(des, m, nos) if m.get('corpo', True) else atualizar_linhas(des, m)
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    adsk.doEvents()
    try:
        des = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
    except Exception:
        des = None
    if not des:
        des = adsk.fusion.Design.cast(app.activeProduct)
    try:
        des.designType = adsk.fusion.DesignTypes.ParametricDesignType
    except Exception:
        pass
    root = des.rootComponent
    try:
        doc.name = (m.get('nome') or 'Projeto do iPad')[:60]
    except Exception:
        pass
    des.attributes.add(NS, 'projeto', str(m.get('projeto', '')))
    des.attributes.add(NS, 'zup', '1' if zup else '0')
    sk, pts, lins = linhas(root, m, zup, 'Linhas do app (não apague)')
    corpos, erros = 0, 0
    if m.get('corpo', True):
        cam = None
        for k, b in enumerate(m.get('barras', [])):
            if b['id'] not in lins or not b.get('secao'):
                continue
            try:
                if cam is None:
                    cam = root.sketches.add(root.xYConstructionPlane)
                    cam.name = 'Caminhos dos perfis'
                faz_corpo(root, b, nos, zup, cam)
                corpos += 1
            except Exception:
                erros += 1
                if erros == 1:
                    ERRO1[0] = traceback.format_exc().strip().splitlines()[-1]
            if k % 8 == 0:
                adsk.doEvents()
        if cam is not None:
            cam.isVisible = False
        avisos(erros)
    try:
        app.activeViewport.fit()
    except Exception:
        pass
    return {'cmd': 'montado', 'projeto': m.get('projeto'), 'nos': len(pts), 'barras': len(lins), 'corpos': corpos, 'erros': erros}


def avisos(erros):
    if CORTE[1]:
        aviso('%d ponta(s) não foram cortadas pelo Fusion (cortadas: %d).' % (CORTE[1], CORTE[0]))
    if erros and ERRO1[0]:
        aviso('%d perfil(is) não saíram no Fusion.\n%s' % (erros, ERRO1[0]))


def atualizar_linhas(des, m):
    """só linhas: mexe no próprio esboço (move pontos, põe as novas, tira as apagadas). Os perfis feitos
    com o Perfilar não dependem do esboço, então nada mais é recalculado."""
    zz = des.attributes.itemByName(NS, 'zup')
    zup = (zz.value == '1') if zz else True
    root = des.rootComponent
    P, L = mapa(des, 'no'), mapa(des, 'barra')
    sk = None
    for sp in P.values():
        try:
            sk = sp.parentSketch
            break
        except Exception:
            pass
    if sk is None:
        sk = root.sketches.add(root.xYConstructionPlane)
        sk.name = 'Linhas do app (não apague)'
    sk.isComputeDeferred = True
    movidos, novos_n, novas, tiradas = 0, 0, 0, 0
    try:
        for n in m.get('nos', []):
            alvo = sk.modelToSketchSpace(P3([n['x'], n['y'], n['z']], zup))
            sp = P.get(n['id'])
            if sp:
                g = sp.geometry
                if alvo.distanceTo(g) > 0.001:
                    sp.move(adsk.core.Vector3D.create(alvo.x - g.x, alvo.y - g.y, alvo.z - g.z))
                    movidos += 1
            else:
                sp = sk.sketchPoints.add(alvo)
                sp.attributes.add(NS, 'no', n['id'])
                P[n['id']] = sp
                novos_n += 1
        ids = set()
        for b in m.get('barras', []):
            ids.add(b['id'])
            if b['id'] in L or b['a'] not in P or b['b'] not in P:
                continue
            pa, pb = P[b['a']], P[b['b']]
            try:
                if pa.parentSketch != sk:
                    pa = sk.modelToSketchSpace(pa.worldGeometry)
                if pb.parentSketch != sk:
                    pb = sk.modelToSketchSpace(pb.worldGeometry)
            except Exception:
                pass
            ln = sk.sketchCurves.sketchLines.addByTwoPoints(pa, pb)
            ln.attributes.add(NS, 'barra', b['id'])
            novas += 1
        for bid, ln in L.items():
            if bid not in ids:
                try:
                    ln.deleteMe()
                    tiradas += 1
                except Exception:
                    pass
    finally:
        sk.isComputeDeferred = False
    sk.isVisible = True
    return {'cmd': 'montado', 'projeto': m.get('projeto'), 'nos': novos_n, 'barras': novas, 'corpos': 0, 'erros': 0,
            'atualizado': True, 'novas': novas, 'mudadas': movidos, 'tiradas': tiradas, 'linhas': True, 'igual': not (movidos or novas or tiradas or novos_n)}


def atualizar(des, m, nos):
    """o arquivo deste projeto já está aberto: mexe só no que mudou (o resto fica parado na tela)"""
    zz = des.attributes.itemByName(NS, 'zup')
    zup = (zz.value == '1') if zz else True
    root = des.rootComponent
    corpos = {}
    vivos = set(root.bRepBodies.item(i).entityToken for i in range(root.bRepBodies.count))
    for a in des.findAttributes(NS, 'barra'):
        try:
            if a.parent and a.parent.isValid and isinstance(a.parent, adsk.fusion.BRepBody) and a.parent.entityToken in vivos:
                corpos.setdefault(a.value, []).append(a.parent)
        except Exception:
            pass
    quer = {b['id']: b for b in m.get('barras', []) if b.get('secao') and b['a'] in nos and b['b'] in nos} if m.get('corpo', True) else {}
    todas = set(b['id'] for b in m.get('barras', []))
    mudou, novas, tira = [], [], []
    for bid, bs in corpos.items():
        b = quer.get(bid)
        sig = None
        try:
            sa = bs[0].attributes.itemByName(NS, 'sig')
            sig = sa.value if sa else None
        except Exception:
            pass
        if not b:
            tira += bs
        elif sig != assinatura(b, nos) or len(bs) > 1:
            tira += bs
            mudou.append(bid)
    for bid in quer:
        if bid not in corpos:
            novas.append(bid)
    # linhas: só as das peças novas/mudadas e das linhas sem perfil que mudaram
    L = mapa(des, 'barra')
    P = mapa(des, 'no')
    so = set(mudou + novas)
    for b in m.get('barras', []):
        ln = L.get(b['id'])
        if not ln:
            so.add(b['id'])
            continue
        try:
            ga, gb = ln.startSketchPoint.worldGeometry, ln.endSketchPoint.worldGeometry
            ea, eb = P3(nos[b['a']], zup), P3(nos[b['b']], zup)
            if min(ga.distanceTo(ea) + gb.distanceTo(eb), ga.distanceTo(eb) + gb.distanceTo(ea)) > 0.01:
                so.add(b['id'])
        except Exception:
            so.add(b['id'])
    for bid, ln in L.items():          # linha apagada no iPad: some a marca (a linha velha fica no esboço antigo, escondida)
        if bid not in todas:
            try:
                ln.attributes.itemByName(NS, 'barra').deleteMe()
            except Exception:
                pass
    if not so and not tira:
        return {'cmd': 'montado', 'projeto': m.get('projeto'), 'nos': 0, 'barras': 0, 'corpos': 0, 'erros': 0, 'igual': True}
    for x in tira:
        try:
            if x.isValid:
                root.features.removeFeatures.add(x)
        except Exception:
            pass
    n_esb = sum(1 for i in range(root.sketches.count) if root.sketches.item(i).name.startswith('Linhas'))
    for i in range(root.sketches.count):
        s = root.sketches.item(i)
        if s.name.startswith('Linhas'):
            s.isVisible = False
    sk, pts, lins = linhas(root, m, zup, 'Linhas do app (mudança %d)' % n_esb, so) if so else (None, {}, {})
    if sk is not None:
        sk.isVisible = False
    feitos, erros, cam = 0, 0, None
    for k, bid in enumerate(mudou + novas):
        try:
            if cam is None:
                cam = root.sketches.add(root.xYConstructionPlane)
                cam.name = 'Caminhos (mudança %d)' % n_esb
            faz_corpo(root, quer[bid], nos, zup, cam)
            feitos += 1
        except Exception:
            erros += 1
            if erros == 1:
                ERRO1[0] = traceback.format_exc().strip().splitlines()[-1]
        if k % 8 == 0:
            adsk.doEvents()
    if cam is not None:
        cam.isVisible = False
    avisos(erros)
    return {'cmd': 'montado', 'projeto': m.get('projeto'), 'nos': len(pts), 'barras': len(lins), 'corpos': feitos, 'erros': erros,
            'atualizado': True, 'novas': len(novas), 'mudadas': len(mudou), 'tiradas': len(tira) - len(mudou)}


# ---------------------------------------------------------------- mudanças
def mover_nos(m):
    des = design_do(m.get('projeto'))
    if not des:
        return {'cmd': 'erro', 'msg': 'O arquivo deste projeto não está aberto no Fusion. Mande o projeto de novo.'}
    zup = des.attributes.itemByName(NS, 'zup')
    zup = (zup.value == '1') if zup else True
    P = mapa(des, 'no')
    n, falta, esbs = 0, [], {}
    for sp in P.values():
        try:
            esbs[sp.parentSketch.entityToken] = sp.parentSketch
        except Exception:
            pass
    for sk in esbs.values():
        sk.isComputeDeferred = True      # recalcula uma vez só no fim
    for q in m.get('nos', []):
        sp = P.get(q['id'])
        if not sp:
            falta.append(q['id'])
            continue
        sk = sp.parentSketch
        alvo = sk.modelToSketchSpace(P3([q['x'], q['y'], q['z']], zup))
        g = sp.geometry
        sp.move(adsk.core.Vector3D.create(alvo.x - g.x, alvo.y - g.y, alvo.z - g.z))
        n += 1
    for sk in esbs.values():
        sk.isComputeDeferred = False
    L = mapa(des, 'barra')
    med = {}
    for bid in m.get('medir', []):
        ln = L.get(bid)
        if ln and hasattr(ln, 'length'):
            med[bid] = round(ln.length * 10, 1)
    return {'cmd': 'movidos', 'projeto': m.get('projeto'), 'n': n, 'falta': falta, 'medidas': med, 'ref': m.get('ref')}


def alterar_comprimento(m):
    """barra fica com 'mm' de comprimento: anda a ponta 'ponta' ('b' padrão) na direção da linha"""
    des = design_do(m.get('projeto'))
    if not des:
        return {'cmd': 'erro', 'msg': 'O arquivo deste projeto não está aberto no Fusion.'}
    ln = mapa(des, 'barra').get(m.get('barra'))
    if not ln or not hasattr(ln, 'startSketchPoint'):
        return {'cmd': 'erro', 'msg': 'Não achei a peça %s no Fusion.' % m.get('barra')}
    a, b = ln.startSketchPoint, ln.endSketchPoint
    if m.get('ponta') == 'a':
        a, b = b, a
    ga, gb = a.geometry, b.geometry
    L = ga.distanceTo(gb) or 1
    novo = m['mm'] / 10.0
    k = novo / L
    alvo = adsk.core.Point3D.create(ga.x + (gb.x - ga.x) * k, ga.y + (gb.y - ga.y) * k, ga.z + (gb.z - ga.z) * k)
    b.move(adsk.core.Vector3D.create(alvo.x - gb.x, alvo.y - gb.y, alvo.z - gb.z))
    return {'cmd': 'comprimento', 'projeto': m.get('projeto'), 'barra': m.get('barra'), 'mm': round(ln.length * 10, 1), 'ref': m.get('ref')}


ACOES = {'montar': montar, 'mover_nos': mover_nos, 'alterar_comprimento': alterar_comprimento}


# ---------------------------------------------------------------- eventos
class Evento(adsk.core.CustomEventHandler):
    def notify(self, args):
        while not _fila.empty():
            m = _fila.get_nowait()
            try:
                c = m.get('cmd')
                if c == 'pareado':
                    aviso('iPad conectado! Agora é só mandar o projeto pelo app (botão ⇄ Fusion).')
                elif c == 'estado':
                    e = m.get('e', {})
                    if e.get('erro') == 'desfeito':
                        aviso('A conexão com o iPad foi desfeita. Clique em "Ponte iPad" para gerar um código novo.')
                elif c == 'ping':
                    ponte.manda({'cmd': 'pong', 'ref': m.get('ref')})
                elif c in ACOES:
                    r = ACOES[c](m)
                    r['ref'] = m.get('ref')
                    ponte.manda(r)
            except Exception:
                tb = traceback.format_exc()
                ponte.manda({'cmd': 'erro', 'ref': m.get('ref'), 'msg': 'Erro no Fusion: ' + tb.splitlines()[-1]})
                aviso('Erro ao receber do iPad:\n' + '\n'.join(tb.splitlines()[-4:]))


def chegou(m):            # chamado pela linha de rede → passa para a linha principal do Fusion
    _fila.put(m)
    app.fireCustomEvent(EVENTO, '')


def estado(e):
    _fila.put({'cmd': 'estado', 'e': e})
    app.fireCustomEvent(EVENTO, '')


class Botao(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            if ponte.pareado():
                r = ui.messageBox('Conectado ao iPad' + (' (iPad online agora)' if ponte.ipad_online else ' (iPad fora agora)') +
                                  '.\n\nQuer conectar OUTRO iPad (gera um código novo)?', 'D. Compósitos — Ponte iPad',
                                  adsk.core.MessageBoxButtonTypes.YesNoButtonType)
                if r != adsk.core.DialogResults.DialogYes:
                    return
            r = ponte.novo_codigo()
            if r.get('codigo'):
                aviso('Código para o iPad:\n\n        %s %s\n\nNo app: Rascunho 3D → botão ⇄ Fusion → digite o código.\n(vale 15 minutos)' % (r['codigo'][:3], r['codigo'][3:]))
            else:
                aviso('Não consegui falar com o servidor: %s' % (r.get('msg') or r.get('erro')))
        except Exception:
            aviso('Erro: ' + traceback.format_exc())


def run(context):
    global ponte, _ev
    try:
        _ev = app.registerCustomEvent(EVENTO)
        h = Evento()
        _ev.add(h)
        _h.append(h)
        ponte = ponte_rede.Ponte(chegou, estado)
        cd = ui.commandDefinitions.itemById(BOTAO) or ui.commandDefinitions.addButtonDefinition(
            BOTAO, 'Ponte iPad', 'Conecta o app D. Compósitos (iPad) a este Fusion', '')
        hb = Botao()
        cd.commandCreated.add(hb)
        _h.append(hb)
        painel = ui.allToolbarPanels.itemById('SolidScriptsAddinsPanel')
        if painel and not painel.controls.itemById(BOTAO):
            painel.controls.addCommand(cd)
        try:
            perfilar.liga(app, ui)
        except Exception:
            aviso('Botão Perfilar não ligou:\n' + traceback.format_exc())
        ponte.inicia()
        if 'DCompositosPonte.py' in _trocou:
            aviso('Ponte iPad atualizada pelo site. Feche e abra o Fusion uma vez para valer tudo.')
        if not ponte.pareado():
            r = ponte.novo_codigo()
            if r.get('codigo'):
                aviso('Ponte iPad ligada.\n\nCódigo para o iPad:\n\n        %s %s\n\nNo app: Rascunho 3D → ⇄ Fusion → digite o código.\n(vale 15 minutos; depois é só clicar em Utilitários → Ponte iPad para gerar outro)' % (r['codigo'][:3], r['codigo'][3:]))
            else:
                aviso('Ponte ligada, mas não consegui falar com o servidor agora:\n%s' % (r.get('msg') or r.get('erro')))
    except Exception:
        aviso('Erro ao ligar a ponte:\n' + traceback.format_exc())


def stop(context):
    try:
        if ponte:
            ponte.para()
        if _ev:
            app.unregisterCustomEvent(EVENTO)
        try:
            perfilar.desliga(ui)
        except Exception:
            pass
        painel = ui.allToolbarPanels.itemById('SolidScriptsAddinsPanel')
        c = painel.controls.itemById(BOTAO) if painel else None
        if c:
            c.deleteMe()
        cd = ui.commandDefinitions.itemById(BOTAO)
        if cd:
            cd.deleteMe()
    except Exception:
        pass
