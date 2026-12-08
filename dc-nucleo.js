/* D. Compósitos – núcleo comum dos projetos (index.html e filamentadora.html).
   Tudo que é igual em qualquer tipo de projeto fica aqui, para existir em todos automaticamente:
   perfis e peso do aço, plano de corte das varas, catálogo de tipos de projeto (menu inicial),
   carimbo da folha A4, PDF, salvar arquivo, gravação de vídeo, anexos (foto/PDF), voz, Claude.
   Cada tipo de projeto só traz a sua "configuração" + "gerador de peças". */
(function(){
  'use strict';
  const DC={versao:'nucleo-1'};

  /* ===== aço: perfis, peso e corte ===== */
  const AÇO=7.85; // kg/dm³
  const vg=v=>String(v).replace('.',',');
  DC.kgm=function(p){ // kg por metro de barra (placa: a × b, o "comprimento" da peça é a espessura)
    let A;
    if(p.tipo==='placa')return p.a*p.b*AÇO/1000;
    if(p.tipo==='red')A=Math.PI*(p.a-p.t)*p.t;
    else if(p.tipo==='cant')A=p.t*(2*p.a-p.t);
    else if(p.tipo==='chapa')A=p.a*p.t;
    else if(p.tipo==='macico')A=Math.PI*p.a*p.a/4;
    else A=2*p.t*(p.a+p.b)-4*p.t*p.t;
    return A*AÇO/1000;
  };
  DC.perfNome=function(p){
    if(p.tipo==='placa')return 'Chapa '+p.a+'×'+p.b+' · esp. '+vg(p.t);
    if(p.tipo==='red')return 'Tubo redondo Ø'+vg(p.a)+'×'+vg(p.t);
    if(p.tipo==='cant')return 'Cantoneira '+vg(p.a)+'×'+vg(p.a)+'×'+vg(p.t);
    if(p.tipo==='chapa')return 'Barra chata '+vg(p.a)+'×'+vg(p.t);
    if(p.tipo==='macico')return 'Ferro redondo Ø'+vg(p.a);
    return (p.a===p.b?'Tubo quadrado ':'Tubo retangular ')+vg(p.a)+'×'+vg(p.b)+'×'+vg(p.t);
  };
  /* plano de corte: peças em varas de "barra" mm com perda "kerf" mm → {bars:[{livre,pcs}], emendas} */
  DC.cortar=function(lens,barra,kerf){
    const pcs=[];let emendas=0;
    for(const l of lens){if(l>barra){const n=Math.floor(l/barra);emendas++;for(let i=0;i<n;i++)pcs.push(barra);const r=l-n*barra;if(r>0)pcs.push(r);}else pcs.push(l);}
    pcs.sort((a,b)=>b-a);const bars=[];
    for(const p of pcs){let ok=false;for(const b of bars){const k=b.pcs.length?kerf:0;if(b.livre>=p+k){b.livre-=p+k;b.pcs.push(p);ok=true;break;}}if(!ok)bars.push({livre:barra-p,pcs:[p]});}
    return{bars,emendas};
  };
  /* chapa: kg de uma chapa de área (mm²) e espessura (mm) */
  DC.kgChapa=(areaMM2,esp)=>areaMM2*esp*AÇO/1e6;
  /* seções da lista de material universal (mesma ordem em tela, pedido e PDF) */
  DC.SECOES=['Estrutura','Chapas','Mecânicos','Acionamento','Comando e elétrica','Compósito'];

  /* ===== texto e nomes de arquivo ===== */
  DC.norm=t=>String(t).normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
  DC.slug=s=>DC.norm(s||'').replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'');
  DC.hoje=()=>new Date().toISOString().slice(0,10);
  DC.nomeArquivo=nome=>(DC.slug(nome)||'projeto')+'_'+DC.hoje();
  DC.esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  DC.lerJSON=t=>{const raw=String(t).trim().replace(/^```(json)?/,'').replace(/```$/,'').trim();return JSON.parse(raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1));};

  /* ===== catálogo de tipos de projeto (tela inicial) =====
     pagina: onde abre · preset: configuração pronta · emBreve: aparece no menu, ainda não abre */
  DC.TIPOS=[
    {id:'livre',nome:'+ Projeto novo',desc:'Fale, escreva ou mande foto/PDF e o assistente monta',destaque:true},
    {id:'rascunho',nome:'✏️ D. Compósitos 3D',desc:'iPad + Pencil: desenhe a estrutura em 3D, plano automático',pagina:'rascunho.html',destaque:true},
    {id:'scan',nome:'📡 Scanner 3D (LiDAR)',desc:'Escaneie com o iPhone e meça/desenhe em cima',pagina:'rascunho.html?scan=1',destaque:true},
    {id:'anim',nome:'🎬 Animações de máquinas',desc:'Simuladores 3D feitos conversando com o assistente (texto, foto e voz)',pagina:'animacoes.html',destaque:true},
    {id:'branco',nome:'Em branco (desenhar)',desc:'Desenhar à mão',preset:'branco'},
    {id:'piscina',nome:'Piscina',desc:'Gabarito',preset:'piscina'},
    {id:'tanque',nome:'Tanque retangular',desc:'Gabarito',preset:'tanque'},
    {id:'cilindro',nome:'Tanque cilíndrico',desc:'Gabarito · mandril que gira',preset:'cilindro'},
    {id:'mesa',nome:'Mesa',desc:'Estrutura',preset:'mesa'},
    {id:'molde',nome:'Berço de molde',desc:'Estrutura',preset:'molde'},
    {id:'escada',nome:'Escada',desc:'Estrutura',preset:'escada'},
    {id:'corrimao',nome:'Corrimão',desc:'Estrutura',preset:'corrimao'},
    {id:'capota',nome:'Capota em arco',desc:'Estrutura',preset:'capota'},
    {id:'gradeamento',nome:'Gradeamento de molde',desc:'Rodízios, reforço e virador',emBreve:true},
    {id:'moldeTrilho',nome:'Molde escalável sobre trilho',desc:'Molde que corre em trilho',emBreve:true},
    {id:'bercoBarco',nome:'Berço de barco',desc:'Apoio do casco',emBreve:true},
    {id:'palco',nome:'Palco',desc:'Estrutura modular',emBreve:true},
    {id:'torre',nome:'Torre',desc:'Estrutura treliçada',emBreve:true},
    {id:'grade',nome:'Grade',desc:'Grade e portão',emBreve:true},
    {id:'motorizacao',nome:'Motorização',desc:'Pulsos/mm, velocidades',emBreve:true},
    {id:'cnc',nome:'CNC router',desc:'Máquina',emBreve:true},
    {id:'laminadora',nome:'Mesa laminadora',desc:'Máquina',emBreve:true},
    {id:'tubo',nome:'Máquina de tubo',desc:'Máquina',emBreve:true},
    {id:'calcMat',nome:'Cálculo de material',desc:'Resina, manta e tecido (dcompositos.pages.dev)',emBreve:true}
  ];
  /* monta os cartões da tela inicial; abrir(tipo) é chamado ao tocar num tipo pronto */
  DC.cartoesInicio=function(el,abrir){
    const prontos=DC.TIPOS.filter(t=>!t.emBreve),breve=DC.TIPOS.filter(t=>t.emBreve);
    const card=t=>`<div class="it${t.destaque?' dest':''}${t.emBreve?' breve':''}" data-k="${t.id}"><b>${DC.esc(t.nome)}</b><span>${DC.esc(t.desc)}</span>${t.emBreve?'<i class="emb">em breve</i>':''}</div>`;
    el.innerHTML=prontos.map(card).join('')+'<div class="iniSep">Próximos módulos</div>'+breve.map(card).join('');
    el.querySelectorAll('.it').forEach(e=>e.onclick=()=>{const t=DC.TIPOS.find(x=>x.id===e.dataset.k);
      if(t.emBreve){e.classList.add('pisca');setTimeout(()=>e.classList.remove('pisca'),900);return;}
      if(t.pagina&&!location.pathname.endsWith(t.pagina)){location.href=t.pagina;return;}abrir(t);});
  };

  /* ===== folha A4 deitada (300 dpi) e carimbo ===== */
  DC.FW=3508;DC.FH=2480;DC.MG=70;
  DC.txt=function(c,t,x,y,sz,cor,al,b){c.font=(b?'700 ':'')+sz+"px 'IBM Plex Sans',Barlow,Arial,sans-serif";c.fillStyle=cor||'#222';c.textAlign=al||'left';c.fillText(t,x,y);};
  /* op: {empresa, projeto, cliente, folha, total, titulo} */
  DC.carimbo=function(c,op){
    const FW=DC.FW,FH=DC.FH,MG=DC.MG;
    c.fillStyle='#fff';c.fillRect(0,0,FW,FH);c.strokeStyle='#222';c.lineWidth=4;c.strokeRect(MG,MG,FW-2*MG,FH-2*MG);
    if(op.titulo)DC.txt(c,op.titulo,MG+40,MG+80,42,'#222','left',true);
    const TW=1050,x=FW-MG-TW,y=FH-MG-260;c.lineWidth=3;c.strokeStyle='#222';c.strokeRect(x,y,TW,260);c.fillStyle='#F98202';c.fillRect(x,y,22,260);
    DC.txt(c,String(op.empresa||'D. Compósitos').toUpperCase().slice(0,30),x+50,y+62,44,'#2C2A2E','left',true);
    DC.txt(c,String(op.projeto||'Projeto').slice(0,50),x+50,y+118,32,'#222','left',true);
    DC.txt(c,((op.cliente?'Cliente: '+op.cliente+' · ':'')+'Medidas em mm · sem escala').slice(0,64),x+50,y+168,26,'#555');
    DC.txt(c,'Data: '+new Date().toLocaleDateString('pt-BR'),x+50,y+218,26,'#555');
    DC.txt(c,'Folha '+op.folha+'/'+op.total,x+TW-30,y+218,28,'#222','right',true);
  };
  /* folha nova com carimbo → contexto 2D (o canvas fica em c.canvas) */
  DC.folha=function(op){const cv=document.createElement('canvas');cv.width=DC.FW;cv.height=DC.FH;const c=cv.getContext('2d');DC.carimbo(c,op);return c;};
  /* cota alinhada entre dois pontos da folha */
  DC.cota=function(c,A,B,t,lado){const o=lado||40;c.strokeStyle='#c05a10';c.fillStyle='#c05a10';c.lineWidth=2;
    const dx=B[0]-A[0],dy=B[1]-A[1],L=Math.hypot(dx,dy)||1,nx=-dy/L*o,ny=dx/L*o,a=[A[0]+nx,A[1]+ny],b=[B[0]+nx,B[1]+ny];
    c.beginPath();c.moveTo(A[0],A[1]);c.lineTo(a[0]+nx*.2,a[1]+ny*.2);c.moveTo(B[0],B[1]);c.lineTo(b[0]+nx*.2,b[1]+ny*.2);c.moveTo(a[0],a[1]);c.lineTo(b[0],b[1]);c.stroke();
    const ar=(p,q)=>{const ux=(q[0]-p[0])/L,uy=(q[1]-p[1])/L;c.beginPath();c.moveTo(p[0],p[1]);c.lineTo(p[0]+ux*16-uy*6,p[1]+uy*16+ux*6);c.lineTo(p[0]+ux*16+uy*6,p[1]+uy*16-ux*6);c.closePath();c.fill();};
    ar(a,b);ar(b,a);c.save();c.translate((a[0]+b[0])/2+nx*.35,(a[1]+b[1])/2+ny*.35);let ang=Math.atan2(dy,dx);if(ang>Math.PI/2||ang<-Math.PI/2)ang+=Math.PI;c.rotate(ang);
    c.font="700 26px 'IBM Plex Sans',Arial";c.textAlign='center';c.fillText(t,0,8);c.restore();};

  /* ===== planificação de chapa =====
     pts: polígono 3D plano (mm) → {pts2:[[u,v]], lados:[mm], area:mm², larg, alt}
     (a chapa é girada para o próprio plano e encostada em 0,0, maior lado deitado) */
  DC.planificar=function(pts){
    const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],crs=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],nr=v=>{const l=Math.hypot(...v)||1;return v.map(x=>x/l);};
    let n=[0,0,0];for(let i=0;i<pts.length;i++){const a=pts[i],b=pts[(i+1)%pts.length];n[0]+=(a[1]-b[1])*(a[2]+b[2]);n[1]+=(a[2]-b[2])*(a[0]+b[0]);n[2]+=(a[0]-b[0])*(a[1]+b[1]);}
    n=nr(n);let im=0,lm=0;for(let i=0;i<pts.length;i++){const l=Math.hypot(...sub(pts[(i+1)%pts.length],pts[i]));if(l>lm){lm=l;im=i;}}
    const u=nr(sub(pts[(im+1)%pts.length],pts[im])),v=nr(crs(n,u));
    let p2=pts.map(p=>{const d=sub(p,pts[im]);return[dot(d,u),dot(d,v)];});
    const mnx=Math.min(...p2.map(p=>p[0])),mny=Math.min(...p2.map(p=>p[1]));p2=p2.map(p=>[p[0]-mnx,p[1]-mny]);
    const lados=p2.map((p,i)=>{const q=p2[(i+1)%p2.length];return Math.round(Math.hypot(q[0]-p[0],q[1]-p[1]));});
    let A=0;for(let i=0;i<p2.length;i++){const a=p2[i],b=p2[(i+1)%p2.length];A+=a[0]*b[1]-b[0]*a[1];}
    return{pts2:p2,lados,area:Math.abs(A)/2,larg:Math.round(Math.max(...p2.map(p=>p[0]))),alt:Math.round(Math.max(...p2.map(p=>p[1])))};
  };
  /* casca curva feita de faixas (cilindro, capota): desenvolve num retângulo comprimento × soma das larguras */
  DC.desenvolver=function(faixas){
    if(faixas.length<2||!faixas.every(p=>p.length===4))return null;
    const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],len=v=>Math.hypot(...v);let L=null,dir=null,W=0;
    for(const p of faixas){const e=[0,1,2,3].map(i=>sub(p[(i+1)%4],p[i])),l=e.map(len),k=l[0]>=l[1]?0:1;
      if(Math.abs(l[k]-l[k+2])>2)return null;const d=e[k].map(v=>v/l[k]);
      if(L==null){L=l[k];dir=d;}else if(Math.abs(l[k]-L)>2||Math.abs(d[0]*dir[0]+d[1]*dir[1]+d[2]*dir[2])<0.999)return null;
      W+=(l[k+1]+l[(k+3)%4])/2;}
    L=Math.round(L);W=Math.round(W);
    return{pts2:[[0,0],[L,0],[L,W],[0,W]],lados:[L,W,L,W],area:L*W,larg:L,alt:W,desenvolvida:true};
  };
  /* assinatura para juntar chapas iguais na lista */
  DC.assinaturaChapa=pl=>pl.lados.slice().sort((a,b)=>a-b).join('x')+'|'+Math.round(pl.area/100);
  /* desenha a chapa planificada cotada dentro da caixa x,y,w,h */
  DC.desenhaChapa=function(c,pl,x,y,w,h){
    const k=Math.min((w-160)/(pl.larg||1),(h-160)/(pl.alt||1)),ox=x+(w-pl.larg*k)/2,oy=y+(h+pl.alt*k)/2,P=p=>[ox+p[0]*k,oy-p[1]*k];
    c.fillStyle='rgba(180,184,188,.35)';c.strokeStyle='#2C2A2E';c.lineWidth=3;c.beginPath();pl.pts2.forEach((p,i)=>{const q=P(p);i?c.lineTo(...q):c.moveTo(...q);});c.closePath();c.fill();c.stroke();
    const cx=pl.pts2.reduce((s,p)=>s+p[0],0)/pl.pts2.length,cy=pl.pts2.reduce((s,p)=>s+p[1],0)/pl.pts2.length;
    if(pl.pts2.length>8){const A=P([0,0]),B=P([pl.larg,0]),C2=P([pl.larg,pl.alt]);DC.cota(c,A,B,pl.larg+'',36);DC.cota(c,B,C2,pl.alt+'',36);return;}
    pl.pts2.forEach((p,i)=>{const q=pl.pts2[(i+1)%pl.pts2.length],A=P(p),B=P(q),m=P([(p[0]+q[0])/2,(p[1]+q[1])/2]),C=P([cx,cy]);
      const nx=-(B[1]-A[1]),ny=B[0]-A[0],fora=(m[0]-C[0])*nx+(m[1]-C[1])*ny>0?1:-1;
      const ret=pl.pts2.length===4&&pl.lados[0]===pl.lados[2]&&pl.lados[1]===pl.lados[3];if(ret&&i>1)return;
      if(pl.lados[i]>=5)DC.cota(c,A,B,pl.lados[i]+'',fora*50);});
  };

  /* ===== bibliotecas por CDN (carregadas só quando precisa) ===== */
  const carregadas={};
  DC.script=src=>carregadas[src]=carregadas[src]||new Promise((ok,err)=>{const s=document.createElement('script');s.src=src;s.onload=ok;s.onerror=()=>{delete carregadas[src];err(new Error('não carregou '+src.split('/').pop()));};document.head.appendChild(s);});
  const PDFJS='https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/';
  DC.libPDF=async()=>{if(window.pdfjsLib)return window.pdfjsLib;await DC.script(PDFJS+'pdf.min.js');window.pdfjsLib.GlobalWorkerOptions.workerSrc=PDFJS+'pdf.worker.min.js';return window.pdfjsLib;};
  DC.canvasBlob=(c,t,q)=>new Promise(r=>c.toBlob(r,t||'image/jpeg',q||0.85));
  /* folhas (canvas A4) → PDF (Blob) */
  DC.pdf=async function(folhas){
    if(!window.jspdf)await DC.script('https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js');
    const pdf=new window.jspdf.jsPDF({orientation:'landscape',unit:'mm',format:'a4'});
    folhas.forEach((cv,i)=>{if(i)pdf.addPage('a4','landscape');pdf.addImage(cv.toDataURL('image/jpeg',0.9),'JPEG',0,0,297,210);});
    return pdf.output('blob');
  };

  /* ===== anexos: fotos e páginas de PDF viram JPEG (máx. 1600 px) ===== */
  DC.reduzir=async function(blob){const img=await createImageBitmap(blob),k=Math.min(1,1600/Math.max(img.width,img.height)),c=document.createElement('canvas');
    c.width=img.width*k;c.height=img.height*k;c.getContext('2d').drawImage(img,0,0,c.width,c.height);return DC.canvasBlob(c);};
  /* files → [{nome,blob}]; aviso(txt) mostra andamento */
  DC.lerAnexos=async function(files,aviso){
    const out=[];aviso=aviso||(()=>{});
    for(const f of files){
      if(f.type==='application/pdf'||/\.pdf$/i.test(f.name)){aviso('Lendo PDF…');
        const lib=await DC.libPDF(),doc=await lib.getDocument({data:await f.arrayBuffer()}).promise,n=Math.min(doc.numPages,4);
        for(let i=1;i<=n;i++){const pg=await doc.getPage(i),v0=pg.getViewport({scale:1}),vp=pg.getViewport({scale:Math.min(3,1600/Math.max(v0.width,v0.height))});
          const c=document.createElement('canvas');c.width=vp.width;c.height=vp.height;const cx=c.getContext('2d');cx.fillStyle='#fff';cx.fillRect(0,0,c.width,c.height);
          await pg.render({canvasContext:cx,viewport:vp}).promise;out.push({nome:f.name+' p.'+i,blob:await DC.canvasBlob(c)});}
        if(doc.numPages>4)aviso('PDF com '+doc.numPages+' páginas: vou mandar as 4 primeiras.');
      }else if(f.type.startsWith('image/'))out.push({nome:f.name,blob:await DC.reduzir(f)});
      else throw new Error('mande PDF ou foto ('+f.name+')');
    }
    return out;
  };

  /* ===== recursos: Claude, voz, leitura em voz alta, downloads =====
     dentro do claude.ai vêm da página; fora, da ponte (dc-ponte.js) */
  let REC=null;
  DC.recursos=()=>REC=REC||(async()=>{const r={};for(const k of['sample','dictation','tts','downloads']){try{r[k]=await (window.claude&&window.claude.use(k));}catch(e){r[k]=null;}}return r;})();
  /* salva um arquivo; devolve o texto para mostrar ao usuário */
  DC.salvar=async function(nome,blob){
    const{downloads}=await DC.recursos();
    if(downloads){try{await downloads.save({filename:nome,data:blob});return{ok:true,msg:'Salvo: '+nome};}
      catch(e){return{ok:false,msg:e&&e.code==='declined'?'Cancelado.':'Não salvou ('+((e&&(e.code||e.message))||'erro')+').'};}}
    const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=nome;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),10000);
    return{ok:true,msg:'Salvo: '+nome};
  };
  /* ditado ligado a um campo de texto: liga(campo,{mic,onFim}) */
  DC.ditado=async function(campo,op){
    const{dictation}=await DC.recursos();op=op||{};const mic=op.mic;let REC_=false,base='';
    const teclado=()=>{campo.focus();op.aviso&&op.aviso('Toque no microfone do teclado do celular e fale.');};
    if(!dictation){mic.onclick=teclado;return null;}
    dictation.onPartial(({text})=>{campo.value=base+text;});
    dictation.onFinal(({text})=>{base=base+text+' ';campo.value=base;});
    let ini='';
    dictation.onPartial(({text})=>{campo.value=base+text;op.ouvindo&&op.ouvindo(text);});
    dictation.onState(({state,error})=>{const era=REC_;REC_=state==='listening';mic.classList.toggle('rec',REC_);if(op.rotulo)mic.textContent=REC_?op.rotulo[1]:op.rotulo[0];
      if(REC_){op.ouvindo&&op.ouvindo('');return;}
      if(era){op.parou&&op.parou();const novo=campo.value.trim()!==ini.trim();
        if(!novo){DC.aviso(error==='not-allowed'||error==='service-not-allowed'?'Microfone bloqueado: libere o microfone para este site nas configurações do navegador.':error==='network'?'Sem internet para reconhecer a voz.':'Não ouvi nada. Toque no microfone e fale o comando.','err');DC.falar('Não ouvi. Pode repetir?');return;}
        if(op.onFim)op.onFim();}});
    mic.onclick=()=>{if(REC_){dictation.stop().catch(()=>{});return;}op.antes&&op.antes();DC.calar();base=campo.value?campo.value.replace(/\s*$/,' '):'';ini=campo.value;
      (op.continuo?dictation.start({continuous:true}):dictation.start()).catch(e=>{if(e&&e.code==='not_granted'){mic.onclick=teclado;DC.aviso('Microfone bloqueado: libere o microfone para este site nas configurações do navegador.','err');}teclado();});};
    return dictation;
  };

  /* ===== retorno ao usuário: aviso na tela (aparece também na tela cheia) e resposta falada ===== */
  let avT=null;
  DC.aviso=function(msg,tipo,ms){let el=document.getElementById('dcAviso');
    if(!el){const st=document.createElement('style');st.textContent="#dcAviso{position:fixed;left:50%;top:14px;transform:translate(-50%,-140%);z-index:9998;max-width:min(92vw,560px);padding:12px 16px;border-radius:10px;background:rgba(28,29,32,.94);color:#f3f1ec;font:500 15px/1.35 'IBM Plex Sans',Barlow,Arial,sans-serif;box-shadow:0 8px 28px rgba(0,0,0,.35);border-left:4px solid #3F7A57;transition:transform .25s}#dcAviso.on{transform:translate(-50%,0)}#dcAviso.err{border-left-color:#C62828}#dcAviso.ouv{border-left-color:#F98202}";document.head.appendChild(st);
      el=document.createElement('div');el.id='dcAviso';el.setAttribute('role','status');el.setAttribute('aria-live','polite');document.body.appendChild(el);}
    el.textContent=msg;el.className='on'+(tipo?' '+tipo:'');clearTimeout(avT);if(ms!==0)avT=setTimeout(()=>el.classList.remove('on'),ms||3800);};
  DC.vozResposta=(()=>{try{return localStorage.getItem('dc-voz-resp')!=='0'}catch(e){return true}})();
  DC.setVozResposta=v=>{DC.vozResposta=!!v;try{localStorage.setItem('dc-voz-resp',v?'1':'0')}catch(e){}if(!v)DC.calar();};
  DC.falar=async function(t){if(!DC.vozResposta||!t)return;try{const{tts}=await DC.recursos();if(tts)tts.speak(String(t).replace(/\[CONFIRMAR\]/g,''),{language:'pt-BR'}).catch(()=>{});}catch(e){}};
  DC.calar=async function(){try{const{tts}=await DC.recursos();tts&&tts.stop&&tts.stop();}catch(e){}};

  /* ===== vídeo: grava o canvas do 3D (mp4 se o navegador aceitar, senão webm) ===== */
  DC.gravador=function(canvas){
    if(!canvas.captureStream||!window.MediaRecorder)throw new Error('Este navegador não grava vídeo. Tente no Chrome.');
    const mime=['video/mp4;codecs=avc1','video/mp4','video/webm;codecs=vp9','video/webm'].find(t=>MediaRecorder.isTypeSupported(t));
    if(!mime)throw new Error('Este navegador não grava vídeo.');
    const parts=[],rec=new MediaRecorder(canvas.captureStream(30),{mimeType:mime,videoBitsPerSecond:8e6});
    rec.ondataavailable=e=>{if(e.data&&e.data.size)parts.push(e.data);};
    const fim=new Promise(r=>rec.onstop=r);rec.start(250);
    return{ext:mime.includes('mp4')?'mp4':'webm',get pausado(){return rec.state==='paused'},pausar(){if(rec.state==='recording')rec.pause();},continuar(){if(rec.state==='paused')rec.resume();},async parar(){if(rec.state==='paused')rec.resume();rec.stop();await fim;return new Blob(parts,{type:mime.split(';')[0]});}};
  };

  /* ===== peças com nome: apagar/mostrar pelo nome (usado pelo Claude e pelo toque) ===== */
  /* acha os nomes de uma lista que combinam com o pedido ("gabarito 2", "todos os raios"…) */
  DC.achaNomes=function(pedidos,nomes){
    const out=new Set();
    for(const q of[].concat(pedidos||[])){const nq=DC.norm(q).trim();if(!nq)continue;
      const ex=nomes.filter(n=>DC.norm(n)===nq);if(ex.length){ex.forEach(n=>out.add(n));continue;}
      /* frase inteira dentro do nome ("gabarito 2" → "Gabarito 2 – anel", não "Gabarito 1 – raio 2") */
      const fr=new RegExp('(^|[^a-z0-9])'+nq.replace(/[^a-z0-9 ]/g,'').trim().replace(/\s+/g,'\\s+')+'s?($|[^a-z0-9])');
      const fx=nomes.filter(n=>fr.test(DC.norm(n)));if(fx.length){fx.forEach(n=>out.add(n));continue;}
      const pal=nq.split(/[^a-z0-9]+/).filter(w=>w&&!/^(o|a|os|as|de|da|do|das|dos|e|todos?|todas?|peca|pecas)$/.test(w));
      nomes.filter(n=>{const nn=DC.norm(n);return pal.length&&pal.every(w=>/^\d+$/.test(w)?new RegExp('(^|\\D)'+w+'(\\D|$)').test(nn):nn.includes(w.replace(/s$/,'')));}).forEach(n=>out.add(n));}
    return[...out];
  };

  /* ===== tela de abertura (marca) enquanto o app carrega ===== */
  (function(){
    const st=document.createElement('style');st.textContent="#dcSplash{position:fixed;inset:0;z-index:9999;display:grid;place-items:center;background:#17181b;transition:opacity .45s}#dcSplash.fim{opacity:0;pointer-events:none}#dcSplash .m{text-align:center;font-family:'Barlow Semi Condensed','Barlow Condensed',Arial,sans-serif;color:#f2efe9}#dcSplash .m b{display:block;font-size:44px;letter-spacing:.04em;font-weight:700}#dcSplash .m b i{font-style:normal;color:#F98202}#dcSplash .m span{display:block;margin-top:6px;font:500 13px 'IBM Plex Sans',Arial,sans-serif;letter-spacing:.22em;text-transform:uppercase;color:#9a9ea4}#dcSplash .bar{width:160px;height:3px;margin:22px auto 0;background:#2c2e33;border-radius:2px;overflow:hidden}#dcSplash .bar:after{content:'';display:block;height:100%;width:40%;background:#F98202;animation:dcB 1s ease-in-out infinite}@keyframes dcB{0%{transform:translateX(-100%)}100%{transform:translateX(260%)}}";
    document.head.appendChild(st);
    const mostra=()=>{if(document.getElementById('dcSplash'))return;const d=document.createElement('div');d.id='dcSplash';d.innerHTML='<div class="m"><b><i>D.</i> Compósitos</b><span>Projetos de estruturas</span><div class="bar"></div></div>';document.body.appendChild(d);
      const t0=Date.now(),tira=()=>setTimeout(()=>{d.classList.add('fim');setTimeout(()=>d.remove(),500)},Math.max(0,700-(Date.now()-t0)));
      if(document.readyState==='complete')tira();else window.addEventListener('load',tira);setTimeout(tira,6000);};
    if(document.body)mostra();else document.addEventListener('DOMContentLoaded',mostra);
  })();
  /* ===== levar para o Rascunho 3D (editar com a caneta) ===== */
  DC.abreRascunho=function(P){const id=P.id;try{localStorage.setItem('dc-rasc-'+id,JSON.stringify(P));const L=JSON.parse(localStorage.getItem('dc-rasc-lista')||'[]');L.unshift({id,nome:P.nome,quando:new Date().toLocaleString('pt-BR'),n:P.barras.length});localStorage.setItem('dc-rasc-lista',JSON.stringify(L.slice(0,60)))}catch(e){DC.aviso&&DC.aviso('Sem espaço no aparelho para abrir no Rascunho','err');return false}
    location.href='rascunho.html?abrir='+id;return true};
  /* cena 3D (three, metros, Y para cima) → Rascunho (mm, Z para cima). Caixa comprida = perfil, caixa fina = chapa, cilindro comprido fino = tubo/eixo,
     anel extrudado = anel de perfil (círculo), cilindro grosso/curto e torneado = peça redonda (tanque, capa, roda, bobina). Depois LIGA as pontas que encostam
     em outra peça (como soldado): a ponta vai até o eixo da outra e a outra é dividida ali (ponto em comum). */
  DC.rascunhoDeCena=function(raiz,nome,pula){const T=window.THREE,seg=[],chapas=[],revs=[];let seq=1,fora=0;const id='imp'+Date.now().toString(36),r=v=>Math.round(v*10)/10;
    const mm=v=>[v.x*1000,-v.z*1000,v.y*1000],EIX=d=>{const c=[d.x,-d.z,d.y],k=[0,1,2].sort((i,j)=>Math.abs(c[j])-Math.abs(c[i]))[0];return Math.abs(c[k])>.98?{e:'xyz'[k],s:Math.sign(c[k])}:null};
    raiz.updateMatrixWorld(true);
    raiz.traverse(o=>{if(!o.isMesh||!o.geometry||!o.visible)return;let v=o;while(v){if(!v.visible||v.userData.solda)return;v=v.parent}if(pula&&pula(o))return;const g=o.geometry,pr=g.parameters||{},W=o.matrixWorld,pos=new T.Vector3(),q=new T.Quaternion(),sc=new T.Vector3();W.decompose(pos,q,sc);
      if(!g.boundingBox)g.computeBoundingBox();const cen=g.boundingBox.getCenter(new T.Vector3()).applyMatrix4(W);
      const ax=[new T.Vector3(1,0,0),new T.Vector3(0,1,0),new T.Vector3(0,0,1)].map(a=>a.applyQuaternion(q)),nm=String(o.userData.nome||o.userData.tag||'peça');
      const barra=(A,B,pf)=>seg.push({a:mm(A),b:mm(B),pf,nm});
      if(g.type==='BoxGeometry'){const d=[pr.width*sc.x,pr.height*sc.y,pr.depth*sc.z],[k0,k1,k2]=[0,1,2].sort((a,b)=>d[b]-d[a]);
        if((d[k2]<.02&&d[k1]>5*d[k2])||(d[k2]<=.05&&d[k1]>=.2)){chapas.push({pts:[[-1,-1],[1,-1],[1,1],[-1,1]].map(([s_,t])=>mm(cen.clone().add(ax[k0].clone().multiplyScalar(s_*d[k0]/2)).add(ax[k1].clone().multiplyScalar(t*d[k1]/2)))),esp:d[k2]*1000,nm});return}
        if(d[k0]>2.5*d[k1]){const A=Math.round(d[k1]*1000),B=Math.round(d[k2]*1000);barra(cen.clone().add(ax[k0].clone().multiplyScalar(-d[k0]/2)),cen.clone().add(ax[k0].clone().multiplyScalar(d[k0]/2)),{tipo:A===B?'quad':'ret',a:A,b:B,t:A>=60?3:2});return}}
      else if(g.type==='CylinderGeometry'){const R=Math.max(pr.radiusTop,pr.radiusBottom)*Math.max(sc.x,sc.z),h=pr.height*sc.y;
        if(h>3*R&&R<.25){const D=Math.round(2*R*1000);barra(cen.clone().add(ax[1].clone().multiplyScalar(-h/2)),cen.clone().add(ax[1].clone().multiplyScalar(h/2)),D<=32?{tipo:'macico',a:D,b:D,t:D}:{tipo:'red',a:D,b:D,t:3});return}
        const E=EIX(ax[1]);if(E&&R>=.015){revs.push({nome:nm,mat:/tanque|capa|casca/i.test(nm)?'prfv':'aco',esp:pr.openEnded?10:0,c:mm(cen).map(r),eixo:E.e,perfil:[[r(R*1000),r(-h*500)],[r(R*1000),r(h*500)]]});return}}
      else if(g.type==='LatheGeometry'&&pr.points){const E=EIX(ax[1]);if(E){const k=Math.max(sc.x,sc.z);revs.push({nome:nm,mat:'prfv',esp:10,c:mm(pos).map(r),eixo:E.e,perfil:pr.points.map(p=>[r(p.x*k*1000),r(p.y*sc.y*1000*E.s)])});return}}
      else if(g.type==='ExtrudeGeometry'&&pr.shapes){const sh=Array.isArray(pr.shapes)?pr.shapes[0]:pr.shapes;if(sh&&sh.holes&&sh.holes.length){const po=sh.getPoints(48),ph=sh.holes[0].getPoints(48),ro=Math.max(...po.map(p=>Math.hypot(p.x,p.y))),ri=Math.max(...ph.map(p=>Math.hypot(p.x,p.y))),dep=(pr.options&&pr.options.depth||0)*sc.z,Rm=(ro+ri)/2*sc.x;
          const pts=[];for(let i=0;i<24;i++){const t=i*Math.PI/12;pts.push(cen.clone().add(ax[0].clone().multiplyScalar(Rm*Math.cos(t))).add(ax[1].clone().multiplyScalar(Rm*Math.sin(t))))}const A=Math.round((ro-ri)*sc.x*1000),B=Math.round(dep*1000)||A,cid='k'+(seq++);
          for(let i=0;i<24;i++)seg.push({a:mm(pts[i]),b:mm(pts[(i+1)%24]),pf:{tipo:A===B?'quad':'ret',a:A,b:B,t:2},nm,curva:cid,curvaR:r(Rm*1000)});return}}
      fora++});
    /* liga as pontas (soldado): cada ponta procura a peça que ela encosta */
    const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],len=a=>Math.hypot(...a),add=(a,b,k)=>[a[0]+b[0]*k,a[1]+b[1]*k,a[2]+b[2]*k];
    const larg=x=>x.pf?Math.max(x.pf.a||0,x.pf.b||0):0,cortes=seg.map(()=>[]);
    /* peças que se cruzam (travessa em cima da longarina, régua por fora do anel): a reta encosta na outra e as duas ganham o ponto do cruzamento */
    const perto=(S,O)=>{const L=len(sub(S.b,S.a)),Lo=len(sub(O.b,O.a));if(L<1||Lo<1)return null;const u=sub(S.b,S.a).map(v=>v/L),w=sub(O.b,O.a).map(v=>v/Lo),c=dot(u,w);if(Math.abs(c)>.97)return null;
      const w0=sub(S.a,O.a),dd=dot(u,w0),e=dot(w,w0),den=1-c*c,t=(c*e-dd)/den,so=(e-c*dd)/den;return{t,so,L,Lo,pS:add(S.a,u,t),pO:add(O.a,w,so)}};
    const vert=(O,p)=>len(sub(p,O.a))<len(sub(p,O.b))?O.a:O.b;
    const feito=new Set(),presa=new Set(),pontas=()=>seg.forEach((S,i)=>{if(S.curva)return;for(const pn of['a','b']){if(feito.has(i+pn))continue;const P=S[pn],Q=S[pn==='a'?'b':'a'],L=len(sub(P,Q));if(L<1)continue;const u=sub(P,Q).map(v=>v/L);let best=null;
      seg.forEach((O,j)=>{if(j===i)return;const Lo=len(sub(O.b,O.a));if(Lo<1)return;const w=sub(O.b,O.a).map(v=>v/Lo),tol=larg(S)/2+larg(O)/2+15,c=dot(u,w);
        if(Math.abs(c)>.97){for(const E of[O.a,O.b]){const d=len(sub(E,P));if(d<Math.max(15,larg(S)*.6)&&(!best||d<best.d))best={d,pt:E,j:-1}}return}
        /* ponto mais perto entre a reta da peça e a reta da outra */
        const w0=sub(Q,O.a),b_=c,dd=dot(u,w0),e=dot(w,w0),den=1-b_*b_,t=(b_*e-dd)/den,sO=(e-b_*dd)/den;if(Math.abs(t-L)>tol)return;if(sO<-tol||sO>Lo+tol)return;
        const pS=add(Q,u,t),so=Math.max(0,Math.min(Lo,sO)),pO=add(O.a,w,so),d=len(sub(pS,pO));if(d>tol)return;const dist=Math.abs(t-L)+d;if(!best||dist<best.d)best={d:dist,pt:pO,j,so,Lo}});
      if(best){feito.add(i+pn);presa.add(i);if(best.j>=0)presa.add(best.j);if(best.j>=0&&seg[best.j].curva)best.pt=vert(seg[best.j],best.pt);S[pn]=best.pt.slice();if(best.j>=0&&best.so>1&&best.so<best.Lo-1&&!seg[best.j].curva)cortes[best.j].push(best.pt.slice())}}});
    pontas();
    const movida=new Set();
    for(let i=0;i<seg.length;i++)for(let j=i+1;j<seg.length;j++){const S=seg[i],O=seg[j];if(S.curva&&O.curva)continue;const k=perto(S,O);if(!k)continue;const tol=larg(S)/2+larg(O)/2+15;
      const mS=S.curva?-1:Math.min(tol,k.L/3),mO=O.curva?-1:Math.min(tol,k.Lo/3);if(k.t<mS||k.t>k.L-mS||k.so<mO||k.so>k.Lo-mO)continue;const D=sub(k.pO,k.pS),d=len(D);if(d>tol||d<.5)continue;
      let mv=null,sg=1;if(presa.has(i)&&presa.has(j))continue;if(!S.curva&&!movida.has(i)&&!presa.has(i)&&(O.curva||movida.has(j)||k.L<=k.Lo))mv=S;else if(!O.curva&&!movida.has(j)&&!presa.has(j)){mv=O;sg=-1}if(!mv)continue;
      mv.a=add(mv.a,D,sg);mv.b=add(mv.b,D,sg);movida.add(mv===S?i:j);presa.add(i);presa.add(j)}
    pontas();
    for(let i=0;i<seg.length;i++)for(let j=i+1;j<seg.length;j++){const S=seg[i],O=seg[j];if(S.curva&&O.curva)continue;const k=perto(S,O);if(!k)continue;if(len(sub(k.pO,k.pS))>2)continue;
      if(k.t<1||k.t>k.L-1||k.so<1||k.so>k.Lo-1)continue;let p=k.pO;if(O.curva)p=vert(O,p);if(S.curva)p=vert(S,p);if(!S.curva)cortes[i].push(p.slice());if(!O.curva)cortes[j].push(p.slice())}
    const nos=[],barras=[],no=p=>{let n=nos.find(q=>Math.abs(q.x-p[0])<1.5&&Math.abs(q.y-p[1])<1.5&&Math.abs(q.z-p[2])<1.5);if(!n){n={id:'n'+(seq++),x:r(p[0]),y:r(p[1]),z:r(p[2])};nos.push(n)}return n};
    seg.forEach((S,i)=>{const pts=[S.a,...cortes[i].sort((p1,p2)=>len(sub(p1,S.a))-len(sub(p2,S.a))),S.b];for(let k=1;k<pts.length;k++){const A=no(pts[k-1]),B=no(pts[k]);if(A===B)continue;const q={id:'b'+(seq++),a:A.id,b:B.id,perfil:S.pf,nome:S.nm};if(S.curva){q.curva=S.curva;q.forma=S.curva;q.curvaR=S.curvaR}barras.push(q)}});
    const chs=chapas.map(c=>({id:'c'+(seq++),nos:c.pts.map(p=>{const n={id:'n'+(seq++),x:r(p[0]),y:r(p[1]),z:r(p[2])};nos.push(n);return n.id}),esp:r(c.esp),mat:'aco',lado:'cima',exata:true,nome:c.nm}));
    revs.forEach(v=>v.id='r'+(seq++));
    return{P:{id,nome:(nome||'Projeto')+' (editando)',nos,barras,chapas:chs,revs,seq,perfil:{tipo:'quad',a:40,b:40,t:2},criado:new Date().toISOString(),origem:'cena'},fora}};
  window.DC=DC;
})();
