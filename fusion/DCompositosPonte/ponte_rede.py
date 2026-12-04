# Ponte D. Compósitos — parte de rede (não usa o Fusion, dá para testar fora dele).
# Fala com o servidor do app (https://dcompositos-projetos.pages.dev/api/fusion).
# Duas linhas de trabalho: uma fica "escutando" (busca longa) e outra manda as respostas.
import json, os, ssl, threading, queue, time, urllib.request, urllib.error

SERVIDOR = 'https://dcompositos-projetos.pages.dev/api/fusion'
AQUI = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.path.expanduser('~'), '.dcompositos_ponte.json')


def _contexto():
    ca = os.path.join(AQUI, 'cacert.pem')
    try:
        return ssl.create_default_context(cafile=ca) if os.path.exists(ca) else ssl.create_default_context()
    except Exception:
        return ssl.create_default_context()


class Ponte:
    def __init__(self, ao_receber, ao_estado=None, servidor=None, config=CONFIG):
        self.ao_receber = ao_receber          # função(msg) chamada para cada mensagem do iPad
        self.ao_estado = ao_estado or (lambda e: None)
        self.config = config
        self.cfg = self._le()
        self.servidor = servidor or self.cfg.get('servidor') or SERVIDOR
        self.ctx = _contexto()
        self.saida = queue.Queue()
        self.parar = threading.Event()
        self.ipad_online = False
        self.threads = []

    # ---------- configuração salva (canal, chave, último número lido) ----------
    def _le(self):
        try:
            with open(self.config, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}

    def _grava(self):
        try:
            with open(self.config, 'w', encoding='utf-8') as f:
                json.dump(self.cfg, f)
        except Exception:
            pass

    # ---------- pedido HTTP ----------
    def pedido(self, dados, espera=30):
        corpo = json.dumps(dados).encode('utf-8')
        req = urllib.request.Request(self.servidor, data=corpo, method='POST',
                                     headers={'content-type': 'application/json', 'user-agent': 'DCompositosPonte/1'})
        try:
            with urllib.request.urlopen(req, timeout=espera, context=self.ctx) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            try:
                return json.loads(e.read().decode('utf-8'))
            except Exception:
                return {'erro': 'http', 'msg': 'Erro %s no servidor' % e.code}

    # ---------- pareamento ----------
    def tem_canal(self):
        return bool(self.cfg.get('canal') and self.cfg.get('tok'))

    def pareado(self):          # só depois que o iPad digitou o código
        return self.tem_canal() and bool(self.cfg.get('ipad'))

    def novo_codigo(self):
        r = self.pedido({'a': 'novo', 'canal': self.cfg.get('canal'), 'tok': self.cfg.get('tok')})
        if r.get('canal'):
            if r['canal'] != self.cfg.get('canal'):
                self.cfg['de'] = 0
                self.cfg['ipad'] = False
            self.cfg.update({'canal': r['canal'], 'tok': r['tok'], 'codigo': r['codigo']})
            self._grava()
        return r

    def esquece(self):
        try:
            if self.tem_canal():
                self.pedido({'a': 'sair', 'canal': self.cfg['canal'], 'tok': self.cfg['tok']}, 10)
        except Exception:
            pass
        self.cfg = {'servidor': self.cfg.get('servidor')} if self.cfg.get('servidor') else {}
        self._grava()

    # ---------- mandar para o iPad ----------
    def manda(self, msg):
        self.saida.put(msg)

    def _laco_saida(self):
        while not self.parar.is_set():
            try:
                m = self.saida.get(timeout=1)
            except queue.Empty:
                continue
            L = [m]
            while not self.saida.empty() and len(L) < 20:
                L.append(self.saida.get_nowait())
            for t in range(5):
                try:
                    r = self.pedido({'a': 'enviar', 'canal': self.cfg.get('canal'), 'tok': self.cfg.get('tok'), 'msgs': L})
                    if r.get('ok'):
                        break
                except Exception:
                    pass
                time.sleep(1 + t)

    # ---------- escutar o iPad ----------
    def _laco_entrada(self):
        falhas = 0
        while not self.parar.is_set():
            if not self.tem_canal():
                time.sleep(2)
                continue
            try:
                r = self.pedido({'a': 'receber', 'canal': self.cfg['canal'], 'tok': self.cfg['tok'],
                                 'de': self.cfg.get('de', 0), 'espera': 20}, 40)
                if r.get('erro') == 'chave':
                    self.cfg.pop('tok', None)
                    self.cfg.pop('ipad', None)
                    self._grava()
                    self.ao_estado({'erro': 'desfeito'})
                    continue
                if r.get('erro'):
                    raise Exception(r.get('msg') or r['erro'])
                falhas = 0
                on = bool(r.get('outro_online'))
                if on != self.ipad_online:
                    self.ipad_online = on
                    self.ao_estado({'ipad': on})
                for m in r.get('msgs', []):
                    self.cfg['de'] = max(self.cfg.get('de', 0), m.get('_n', 0))
                    if m.get('cmd') == 'pareado':
                        self.cfg['ipad'] = True
                    self._grava()
                    try:
                        self.ao_receber(m)
                    except Exception:
                        pass
            except Exception as e:
                falhas += 1
                if falhas in (1, 10):
                    self.ao_estado({'erro': str(e)})
                time.sleep(min(30, 2 * falhas))

    def inicia(self):
        self.parar.clear()
        for f in (self._laco_entrada, self._laco_saida):
            t = threading.Thread(target=f, daemon=True)
            t.start()
            self.threads.append(t)

    def para(self):
        self.parar.set()
