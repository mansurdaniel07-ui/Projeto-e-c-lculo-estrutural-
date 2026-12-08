/* Ponte iPad ⇄ Fusion 360 (Cloudflare Pages Function + banco D1 ligado como "DB").
   Os dois lados só SAEM para a internet: o add-in do Fusion e o app abrem pedidos para cá.
   Canal = par Fusion+app. O add-in cria o canal e mostra um código de 6 números; o app digita o código e ganha a chave dele.
   Mensagens ficam na tabela até o outro lado buscar (busca "longa": espera até ~20 s chegar algo). */
const json=(o,s=200)=>new Response(JSON.stringify(o),{status:s,headers:{'content-type':'application/json; charset=utf-8','cache-control':'no-store','access-control-allow-origin':'*'}});
const espera=ms=>new Promise(r=>setTimeout(r,ms));
const aleat=n=>{const b=new Uint8Array(n);crypto.getRandomValues(b);return[...b].map(x=>x.toString(16).padStart(2,'0')).join('')};
const agora=()=>Date.now();
let pronto=false;
async function prepara(DB){if(pronto)return;await DB.batch([
  DB.prepare('CREATE TABLE IF NOT EXISTS canais (id TEXT PRIMARY KEY, codigo TEXT, tok_f TEXT, tok_a TEXT, criado INTEGER, visto_f INTEGER, visto_a INTEGER)'),
  DB.prepare('CREATE TABLE IF NOT EXISTS msgs (n INTEGER PRIMARY KEY AUTOINCREMENT, canal TEXT, para TEXT, corpo TEXT, criado INTEGER)'),
  DB.prepare('CREATE INDEX IF NOT EXISTS msgs_i ON msgs (canal, para, n)'),
  DB.prepare('CREATE INDEX IF NOT EXISTS canais_c ON canais (codigo)'),
  DB.prepare('CREATE TABLE IF NOT EXISTS diag (cod TEXT PRIMARY KEY, corpo TEXT, criado INTEGER)')]);pronto=true}
/* quem: 'fusion' ou 'app' — confere a chave */
async function quem(DB,canal,tok){if(!canal||!tok)return null;const c=await DB.prepare('SELECT * FROM canais WHERE id=?').bind(canal).first();if(!c)return null;
  if(tok===c.tok_f)return{c,lado:'fusion',outro:'app'};if(c.tok_a&&tok===c.tok_a)return{c,lado:'app',outro:'fusion'};return null}

export async function onRequestOptions(){return new Response(null,{headers:{'access-control-allow-origin':'*','access-control-allow-methods':'GET,POST,OPTIONS','access-control-allow-headers':'content-type'}})}

export async function onRequest({request,env}){
  if(request.method==='OPTIONS')return onRequestOptions();
  const DB=env.DB;if(!DB)return json({erro:'sem_banco',msg:'O banco da ponte ainda não foi ligado no Cloudflare (D1 com o nome DB).'},503);
  try{await prepara(DB)}catch(e){return json({erro:'banco',msg:String(e&&e.message||e)},500)}
  const u=new URL(request.url);let b={};if(request.method==='POST'){try{b=await request.json()}catch(e){return json({erro:'invalido'},400)}}
  const p=k=>b[k]!==undefined?b[k]:u.searchParams.get(k);const a=p('a')||'estado';
  /* Fusion abre um canal novo (ou renova o código de um canal que já tem) */
  if(a==='novo'){let id=p('canal'),tok=p('tok'),c=null;if(id&&tok){const q=await quem(DB,id,tok);if(q&&q.lado==='fusion')c=q.c}
    let codigo;for(let i=0;i<20;i++){codigo=String(100000+Math.floor(Math.random()*900000));const x=await DB.prepare('SELECT id FROM canais WHERE codigo=?').bind(codigo).first();if(!x)break}
    if(c){await DB.prepare('UPDATE canais SET codigo=?, criado=? WHERE id=?').bind(codigo,agora(),c.id).run();return json({canal:c.id,tok:c.tok_f,codigo})}
    id=aleat(8);tok=aleat(16);await DB.prepare('INSERT INTO canais (id,codigo,tok_f,criado,visto_f) VALUES (?,?,?,?,?)').bind(id,codigo,tok,agora(),agora()).run();
    /* limpeza: mensagens com mais de 2 dias e canais nunca pareados com mais de 1 dia */
    try{await DB.batch([DB.prepare('DELETE FROM msgs WHERE criado<?').bind(agora()-2*864e5),DB.prepare('DELETE FROM canais WHERE tok_a IS NULL AND criado<?').bind(agora()-864e5)])}catch(e){}
    return json({canal:id,tok,codigo})}
  /* app digita o código (vale 15 min) */
  if(a==='parear'){const codigo=String(p('codigo')||'').replace(/\D/g,'');if(codigo.length!==6)return json({erro:'codigo',msg:'O código tem 6 números.'},400);
    const c=await DB.prepare('SELECT * FROM canais WHERE codigo=?').bind(codigo).first();if(!c||agora()-c.criado>15*60e3)return json({erro:'codigo',msg:'Código não encontrado ou vencido. Veja o código novo no Fusion.'},404);
    const tok=aleat(16);await DB.prepare('UPDATE canais SET tok_a=?, codigo=NULL, visto_a=? WHERE id=?').bind(tok,agora(),c.id).run();
    await DB.prepare('INSERT INTO msgs (canal,para,corpo,criado) VALUES (?,?,?,?)').bind(c.id,'fusion',JSON.stringify({cmd:'pareado'}),agora()).run();
    return json({canal:c.id,tok})}
  /* diagnóstico: o Perfilar manda as linhas que usou e mostra um código; o assistente lê pelo código (vale 3 dias) */
  if(a==='diag'){const t=JSON.stringify(b.dados||null);if(t.length>2e6)return json({erro:'grande'},413);
    const cod=aleat(4);await DB.prepare('INSERT INTO diag (cod,corpo,criado) VALUES (?,?,?)').bind(cod,t,agora()).run();
    try{await DB.prepare('DELETE FROM diag WHERE criado<?').bind(agora()-3*864e5).run()}catch(e){}
    return json({cod})}
  if(a==='lediag'){const r=await DB.prepare('SELECT corpo,criado FROM diag WHERE cod=?').bind(String(p('cod')||'').toLowerCase()).first();
    return r?json({dados:JSON.parse(r.corpo),criado:r.criado}):json({erro:'nao_achei'},404)}
  const q=await quem(DB,p('canal'),p('tok'));if(!q)return json({erro:'chave',msg:'Conexão desfeita. Pareie de novo.'},401);
  const marca=()=>DB.prepare(`UPDATE canais SET ${q.lado==='fusion'?'visto_f':'visto_a'}=? WHERE id=?`).bind(agora(),q.c.id).run();
  /* manda uma ou várias mensagens para o outro lado */
  if(a==='enviar'){const L=Array.isArray(b.msgs)?b.msgs:[b.msg];const ok=L.filter(m=>m&&typeof m==='object');const t=JSON.stringify(ok);if(t.length>4e6)return json({erro:'grande',msg:'Projeto grande demais para mandar de uma vez.'},413);
    const R=await DB.batch(ok.map(m=>DB.prepare('INSERT INTO msgs (canal,para,corpo,criado) VALUES (?,?,?,?)').bind(q.c.id,q.outro,JSON.stringify(m),agora())));await marca();
    return json({ok:true,n:R.map(r=>r.meta&&r.meta.last_row_id)})}
  /* busca as mensagens para mim depois do número "de" (espera até chegar algo) */
  if(a==='receber'){const de=+p('de')||0,ate=agora()+Math.min(25,Math.max(0,+p('espera')||20))*1000;let L=[];
    for(;;){await marca();const r=await DB.prepare('SELECT n,corpo FROM msgs WHERE canal=? AND para=? AND n>? ORDER BY n LIMIT 50').bind(q.c.id,q.lado,de).all();L=r.results||[];if(L.length||agora()>=ate)break;await espera(800)}
    const c=await DB.prepare('SELECT visto_f,visto_a FROM canais WHERE id=?').bind(q.c.id).first();const vo=q.lado==='fusion'?c.visto_a:c.visto_f;
    return json({msgs:L.map(x=>{let m={};try{m=JSON.parse(x.corpo)}catch(e){}m._n=x.n;return m}),outro_online:!!vo&&agora()-vo<45e3,outro_visto:vo||0})}
  if(a==='estado'){await marca();const vo=q.lado==='fusion'?q.c.visto_a:q.c.visto_f;
    const u2=await DB.prepare('SELECT MAX(n) m FROM msgs WHERE canal=? AND para=?').bind(q.c.id,q.lado).first();return json({ok:true,lado:q.lado,outro_online:!!vo&&agora()-vo<45e3,ultimo:u2&&u2.m||0})}
  if(a==='sair'){await DB.prepare('DELETE FROM canais WHERE id=?').bind(q.c.id).run();await DB.prepare('DELETE FROM msgs WHERE canal=?').bind(q.c.id).run();return json({ok:true})}
  return json({erro:'acao'},400)}
