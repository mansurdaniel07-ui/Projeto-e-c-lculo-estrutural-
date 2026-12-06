/* ☁ Nuvem dos projetos do Rascunho 3D (Cloudflare Pages Function + banco D1 ligado como "DB", o mesmo da ponte do Fusion).
   Conta = os aparelhos do Daniel. O 1º aparelho cria a conta e ganha uma chave; outro aparelho entra com um código de 6 números (15 min)
   mostrado num aparelho que já está ligado. Projeto = JSON comprimido (gzip, base64) dividido em partes de até ~900 KB. */
const json=(o,s=200)=>new Response(JSON.stringify(o),{status:s,headers:{'content-type':'application/json; charset=utf-8','cache-control':'no-store'}});
const aleat=n=>{const b=new Uint8Array(n);crypto.getRandomValues(b);return[...b].map(x=>x.toString(16).padStart(2,'0')).join('')};
const agora=()=>Date.now();
let pronto=false;
async function prepara(DB){if(pronto)return;await DB.batch([
  DB.prepare('CREATE TABLE IF NOT EXISTS nv_toks (tok TEXT PRIMARY KEY, conta TEXT, aparelho TEXT, criado INTEGER, visto INTEGER)'),
  DB.prepare('CREATE TABLE IF NOT EXISTS nv_cods (codigo TEXT PRIMARY KEY, conta TEXT, criado INTEGER)'),
  DB.prepare('CREATE TABLE IF NOT EXISTS nv_projs (conta TEXT, id TEXT, nome TEXT, quando TEXT, n INTEGER, tam INTEGER, partes INTEGER, t INTEGER, PRIMARY KEY (conta,id))'),
  DB.prepare('CREATE TABLE IF NOT EXISTS nv_partes (conta TEXT, id TEXT, i INTEGER, dado TEXT, PRIMARY KEY (conta,id,i))')]);pronto=true}

export async function onRequest({request,env}){
  if(request.method!=='POST')return json({pronto:!!env.DB});
  const DB=env.DB;if(!DB)return json({erro:'sem_banco',msg:'O banco da nuvem ainda não foi ligado no Cloudflare (D1 com o nome DB).'},503);
  /* só aceita pedidos do próprio site */
  const og=request.headers.get('origin');if(og&&new URL(og).host!==new URL(request.url).host)return json({erro:'origem'},403);
  try{await prepara(DB)}catch(e){return json({erro:'banco',msg:String(e&&e.message||e)},500)}
  let b={};try{b=await request.json()}catch(e){return json({erro:'invalido'},400)}
  const a=b.a,ap=String(b.aparelho||'').slice(0,60);
  if(a==='nova'){const conta=aleat(10),tok=aleat(20);await DB.prepare('INSERT INTO nv_toks (tok,conta,aparelho,criado,visto) VALUES (?,?,?,?,?)').bind(tok,conta,ap,agora(),agora()).run();return json({tok})}
  if(a==='entrar'){const codigo=String(b.codigo||'').replace(/\D/g,'');if(codigo.length!==6)return json({erro:'codigo',msg:'O código tem 6 números.'},400);
    const c=await DB.prepare('SELECT * FROM nv_cods WHERE codigo=?').bind(codigo).first();if(!c||agora()-c.criado>15*60e3)return json({erro:'codigo',msg:'Código não encontrado ou vencido. Gere outro no aparelho que já tem a nuvem.'},404);
    const tok=aleat(20);await DB.batch([DB.prepare('INSERT INTO nv_toks (tok,conta,aparelho,criado,visto) VALUES (?,?,?,?,?)').bind(tok,c.conta,ap,agora(),agora()),DB.prepare('DELETE FROM nv_cods WHERE codigo=?').bind(codigo)]);return json({tok})}
  const T=b.tok?await DB.prepare('SELECT * FROM nv_toks WHERE tok=?').bind(String(b.tok)).first():null;if(!T)return json({erro:'chave',msg:'Este aparelho saiu da nuvem. Ligue de novo.'},401);
  const conta=T.conta;
  if(a==='codigo'){let codigo;for(let i=0;i<20;i++){codigo=String(100000+Math.floor(Math.random()*900000));const x=await DB.prepare('SELECT codigo FROM nv_cods WHERE codigo=?').bind(codigo).first();if(!x)break}
    await DB.batch([DB.prepare('DELETE FROM nv_cods WHERE criado<?').bind(agora()-15*60e3),DB.prepare('INSERT INTO nv_cods (codigo,conta,criado) VALUES (?,?,?)').bind(codigo,conta,agora())]);return json({codigo})}
  if(a==='lista'){await DB.prepare('UPDATE nv_toks SET visto=? WHERE tok=?').bind(agora(),T.tok).run();const r=await DB.prepare('SELECT id,nome,quando,n,tam,t FROM nv_projs WHERE conta=? ORDER BY t DESC').bind(conta).all();
    const ap2=await DB.prepare('SELECT COUNT(*) c FROM nv_toks WHERE conta=?').bind(conta).first();return json({projs:r.results||[],aparelhos:ap2&&ap2.c||1})}
  if(a==='salva'){const id=String(b.id||'').slice(0,60),P=Array.isArray(b.partes)?b.partes.map(String):[];if(!id||!P.length)return json({erro:'invalido'},400);
    if(P.some(x=>x.length>950000))return json({erro:'parte',msg:'Parte grande demais.'},413);const tam=P.reduce((s,x)=>s+x.length,0);if(tam>40e6)return json({erro:'grande',msg:'Projeto grande demais para a nuvem.'},413);
    const st=[DB.prepare('DELETE FROM nv_partes WHERE conta=? AND id=?').bind(conta,id)];P.forEach((d,i)=>st.push(DB.prepare('INSERT INTO nv_partes (conta,id,i,dado) VALUES (?,?,?,?)').bind(conta,id,i,d)));
    st.push(DB.prepare('INSERT OR REPLACE INTO nv_projs (conta,id,nome,quando,n,tam,partes,t) VALUES (?,?,?,?,?,?,?,?)').bind(conta,id,String(b.nome||'Rascunho').slice(0,120),String(b.quando||'').slice(0,40),+b.n||0,tam,P.length,+b.t||agora()));
    await DB.batch(st);return json({ok:true,tam})}
  /* 📡 ao vivo: o app pergunta só a hora da última gravação do projeto aberto (barato) */
  if(a==='versao'){const p=await DB.prepare('SELECT t,n FROM nv_projs WHERE conta=? AND id=?').bind(conta,String(b.id||'')).first();return json(p?{t:p.t,n:p.n}:{t:0})}
  if(a==='abre'){const id=String(b.id||'');const p=await DB.prepare('SELECT * FROM nv_projs WHERE conta=? AND id=?').bind(conta,id).first();if(!p)return json({erro:'nao',msg:'Projeto não está na nuvem.'},404);
    const r=await DB.prepare('SELECT dado FROM nv_partes WHERE conta=? AND id=? ORDER BY i').bind(conta,id).all();return json({proj:p,partes:(r.results||[]).map(x=>x.dado)})}
  if(a==='apaga'){const id=String(b.id||'');await DB.batch([DB.prepare('DELETE FROM nv_partes WHERE conta=? AND id=?').bind(conta,id),DB.prepare('DELETE FROM nv_projs WHERE conta=? AND id=?').bind(conta,id)]);return json({ok:true})}
  if(a==='sair'){await DB.prepare('DELETE FROM nv_toks WHERE tok=?').bind(T.tok).run();return json({ok:true})}
  return json({erro:'acao'},400)}
