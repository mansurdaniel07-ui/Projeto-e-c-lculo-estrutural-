# Rodar depois de mudar o suplemento: atualiza fusion/DCompositosPonte/versao.json e refaz o zip.
import hashlib, json, os, time, zipfile
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'DCompositosPonte')
arqs = {n: hashlib.sha256(open(os.path.join(D, n), 'rb').read()).hexdigest()
        for n in sorted(os.listdir(D)) if n.endswith('.py')}
json.dump({'v': int(time.time()), 'arquivos': arqs}, open(os.path.join(D, 'versao.json'), 'w'), indent=1)
z = os.path.join(os.path.dirname(D), 'DCompositosPonte.zip')
with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
    for n in sorted(os.listdir(D)):
        if n != '__pycache__':
            zf.write(os.path.join(D, n), 'DCompositosPonte/' + n)
print('versão', json.load(open(os.path.join(D, 'versao.json')))['v'], list(arqs))
