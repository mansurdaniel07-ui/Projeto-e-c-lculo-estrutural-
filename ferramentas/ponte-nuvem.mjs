#!/usr/bin/env node
/* 📡 Ponte do assistente com a NUVEM do D. Compósitos 3D (mesma nuvem do app).
   Ligar (uma vez por sessão): no app, Novo → ☁ Nuvem → 🔑 Código para ligar outro aparelho → passe o código.
     node ferramentas/ponte-nuvem.mjs entrar 123456
     node ferramentas/ponte-nuvem.mjs lista
     node ferramentas/ponte-nuvem.mjs baixa <id> [arquivo.json]
     node ferramentas/ponte-nuvem.mjs sobe arquivo.json [--novo]   (--novo = projeto novo com id novo)
   O app com o projeto aberto se atualiza sozinho em ~4 s (📡 ao vivo). A chave fica em ~/.dc-nuvem-ponte.json (fora do repositório). */
import{execFileSync}from'node:child_process';import{readFileSync,writeFileSync,existsSync}from'node:fs';import{gzipSync,gunzipSync}from'node:zlib';import{homedir}from'node:os';
const SITE=process.env.DC_SITE||'https://dcompositos-projetos.pages.dev',CFG=homedir()+'/.dc-nuvem-ponte.json';
const cfg=existsSync(CFG)?JSON.parse(readFileSync(CFG,'utf8')):{};
function pede(o){const out=execFileSync('curl',['-sS','-m','60','-X','POST','-H','content-type: application/json','--data-binary','@-',SITE+'/api/nuvem'],{input:JSON.stringify(Object.assign({tok:cfg.tok},o)),maxBuffer:200e6}).toString();
  let j;try{j=JSON.parse(out)}catch(e){throw new Error('resposta estranha: '+out.slice(0,200))}if(j.erro)throw new Error(j.msg||j.erro);return j}
const gz=t=>'g:'+gzipSync(Buffer.from(t,'utf8')).toString('base64'),ungz=t=>t.startsWith('j:')?t.slice(2):gunzipSync(Buffer.from(t.slice(2),'base64')).toString('utf8');
const[cmd,...a]=process.argv.slice(2);
if(cmd==='entrar'){const j=pede({a:'entrar',codigo:a[0],aparelho:'assistente'});writeFileSync(CFG,JSON.stringify({tok:j.tok}));console.log('ligado na nuvem ✔')}
else if(cmd==='lista'){const j=pede({a:'lista'});for(const p of j.projs)console.log(p.id,'|',p.nome,'|',p.n,'barras |',new Date(p.t).toLocaleString('pt-BR'))}
else if(cmd==='baixa'){const j=pede({a:'abre',id:a[0]}),txt=ungz(j.partes.join(''));const f=a[1]||(a[0]+'.json');writeFileSync(f,JSON.stringify(JSON.parse(txt),null,1));console.log('baixado em',f,'·',j.proj.nome)}
else if(cmd==='sobe'){const p=JSON.parse(readFileSync(a[0],'utf8'));if(a.includes('--novo')||!p.id)p.id='r'+Date.now().toString(36);p.nome=p.nome||'Projeto do assistente';const dado=gz(JSON.stringify(p)),partes=[];for(let i=0;i<dado.length;i+=900000)partes.push(dado.slice(i,i+900000));
  pede({a:'salva',id:p.id,nome:p.nome,quando:new Date().toLocaleString('pt-BR'),n:(p.barras||[]).length,t:Date.now(),partes});if(a.includes('--novo'))writeFileSync(a[0],JSON.stringify(p,null,1));console.log('na nuvem ✔',p.id,p.nome)}
else console.log('uso: entrar CODIGO | lista | baixa ID [arq] | sobe ARQ [--novo]')
