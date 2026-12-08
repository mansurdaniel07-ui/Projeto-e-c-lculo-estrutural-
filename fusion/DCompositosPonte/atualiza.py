# D. Compósitos — o suplemento se atualiza sozinho pelo site (sem precisar baixar o zip de novo).
# Lê fusion/DCompositosPonte/versao.json do site; se a versão for mais nova, baixa os arquivos,
# confere o código de verificação (sha256) de cada um e só então troca.
import hashlib, json, os, ssl, urllib.request

SITE = 'https://dcompositos-projetos.pages.dev/fusion/DCompositosPonte/'
AQUI = os.path.dirname(os.path.abspath(__file__))
LOCAL = os.path.join(AQUI, 'versao.json')


def _ctx():
    ca = os.path.join(AQUI, 'cacert.pem')
    try:
        return ssl.create_default_context(cafile=ca) if os.path.exists(ca) else ssl.create_default_context()
    except Exception:
        return ssl.create_default_context()


def _baixa(nome, espera):
    req = urllib.request.Request(SITE + nome, headers={'user-agent': 'DCompositosPonte/1', 'cache-control': 'no-cache'})
    with urllib.request.urlopen(req, timeout=espera, context=_ctx()) as r:
        return r.read()


def versao_local():
    try:
        with open(LOCAL, 'r', encoding='utf-8') as f:
            return json.load(f).get('v', 0)
    except Exception:
        return 0


def _log(txt):
    try:
        import time
        with open(os.path.join(AQUI, 'atualiza.log'), 'a', encoding='utf-8') as f:
            f.write(time.strftime('%d/%m %H:%M:%S ') + txt + '\n')
    except Exception:
        pass


def atualiza(espera=20):
    """devolve a lista dos arquivos trocados ([] se já estava em dia ou sem internet)"""
    try:
        txt = _baixa('versao.json?t=%d' % os.getpid(), espera)
        rem = json.loads(txt.decode('utf-8'))
        if rem.get('v', 0) <= versao_local():
            return []
        novos = {}
        for nome, sha in rem.get('arquivos', {}).items():
            if '/' in nome or '\\' in nome or not nome.endswith('.py'):
                continue
            dado = _baixa(nome + '?v=%s' % rem['v'], espera)
            if hashlib.sha256(dado).hexdigest() != sha:
                _log('arquivo nao confere: ' + nome)
                return []           # arquivo não confere: não troca nada
            novos[nome] = dado
        trocou = []
        for nome, dado in novos.items():
            cam = os.path.join(AQUI, nome)
            try:
                with open(cam, 'rb') as f:
                    if f.read() == dado:
                        continue
            except Exception:
                pass
            with open(cam + '.novo', 'wb') as f:
                f.write(dado)
            os.replace(cam + '.novo', cam)
            trocou.append(nome)
        with open(LOCAL, 'wb') as f:
            f.write(txt)
        _log('versao %s: trocou %s' % (rem.get('v'), ', '.join(trocou) or 'nada'))
        return trocou
    except Exception as e:
        _log('erro: %r' % (e,))
        return []
