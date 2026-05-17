const fs = require('fs');

const pdfLib = fs.readFileSync('pdf.min.js', 'utf8');
const workerSrc = fs.readFileSync('pdf.worker.min.js', 'utf8');

// Use JSON.stringify to safely encode worker source - handles ALL special chars
const workerJSON = JSON.stringify(workerSrc);

const appJS = `
(function(){
'use strict';

// ── Inline worker via Blob (JSON-encoded, zero escape issues) ──
const _workerSrc = ${workerJSON};
try {
  const _blob = new Blob([_workerSrc], {type:'application/javascript'});
  pdfjsLib.GlobalWorkerOptions.workerSrc = URL.createObjectURL(_blob);
} catch(e) {
  console.error('Worker blob failed:', e);
}

// ── State ──
let pdfDoc=null, currentPage=1, totalPages=0, scale=1.5, mode='sig';
const annotations={};   // {pageNum:[{canvas,x,y,w,h}]}
const undoStack=[];

const pdfCanvas=document.getElementById('pdfCanvas');
const pdfCtx=pdfCanvas.getContext('2d');
const annotLayer=document.getElementById('annotLayer');
const pageContainer=document.getElementById('pageContainer');
const thumbList=document.getElementById('thumbList');
const pageInfo=document.getElementById('pageInfo');
const empty=document.getElementById('empty');
const zoomRange=document.getElementById('zoomRange');
const zoomLabel=document.getElementById('zoomLabel');

function toast(msg){
  const t=document.getElementById('toast');
  t.textContent=msg; t.classList.add('show');
  clearTimeout(t._t); t._t=setTimeout(()=>t.classList.remove('show'),2500);
}

// ── Zoom ──
zoomRange.addEventListener('input',()=>{
  scale=parseInt(zoomRange.value)/100*1.5;
  zoomLabel.textContent=zoomRange.value+'%';
  if(pdfDoc) renderPage(currentPage);
});

// ── Mode ──
document.getElementById('btnSig').addEventListener('click',()=>{
  mode='sig';
  document.getElementById('btnSig').classList.add('active');
  document.getElementById('btnDate').classList.remove('active');
});
document.getElementById('btnDate').addEventListener('click',()=>{
  mode='date';
  document.getElementById('btnDate').classList.add('active');
  document.getElementById('btnSig').classList.remove('active');
});

// ── File open ──
document.getElementById('btnOpen').addEventListener('click',()=>document.getElementById('fileInput').click());
document.getElementById('fileInput').addEventListener('change',e=>{
  const f=e.target.files[0]; if(f) loadPDF(f); e.target.value='';
});

// ── Drag & drop ──
document.addEventListener('dragover',e=>{e.preventDefault();document.getElementById('dropOverlay').classList.add('show');});
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)document.getElementById('dropOverlay').classList.remove('show');});
document.addEventListener('drop',e=>{
  e.preventDefault(); document.getElementById('dropOverlay').classList.remove('show');
  const f=e.dataTransfer.files[0];
  if(f&&f.name.toLowerCase().endsWith('.pdf')) loadPDF(f);
  else toast('请拖入 PDF 文件');
});

async function loadPDF(file){
  empty.style.display='none';
  toast('正在加载 PDF...');
  let ab;
  try { ab=await file.arrayBuffer(); }
  catch(e){ toast('读取文件失败: '+e.message); return; }
  try {
    pdfDoc=await pdfjsLib.getDocument({data: new Uint8Array(ab)}).promise;
  } catch(e) {
    toast('PDF解析失败: '+e.message);
    console.error('PDF parse error',e);
    return;
  }
  totalPages=pdfDoc.numPages; currentPage=1;
  if(!annotations[1]) annotations[1]=[];
  await renderPage(1);
  buildThumbs();
  toast('已加载：'+file.name+'  ('+totalPages+'页)');
}

async function renderPage(num){
  if(!pdfDoc) return;
  let page;
  try { page=await pdfDoc.getPage(num); }
  catch(e){ toast('渲染页面失败: '+e.message); return; }
  const vp=page.getViewport({scale});
  pdfCanvas.width=vp.width; pdfCanvas.height=vp.height;
  annotLayer.width=vp.width; annotLayer.height=vp.height;
  pageContainer.style.width=vp.width+'px'; pageContainer.style.height=vp.height+'px';
  await page.render({canvasContext:pdfCtx,viewport:vp}).promise;
  pageInfo.textContent=num+'/'+totalPages;
  updateAnnotLayer();
  updateThumbHighlight();
}

function updateAnnotLayer(){
  const ctx=annotLayer.getContext('2d');
  ctx.clearRect(0,0,annotLayer.width,annotLayer.height);
  document.querySelectorAll('.annot-div').forEach(el=>el.remove());
  const list=annotations[currentPage]||[];
  list.forEach((a,i)=>{
    ctx.drawImage(a.canvas,a.x,a.y,a.w,a.h);
    addAnnotDiv(a,i);
  });
}

function addAnnotDiv(a,idx){
  const div=document.createElement('div');
  div.className='annot-div';
  div.style.cssText='position:absolute;left:'+a.x+'px;top:'+a.y+'px;width:'+a.w+'px;height:'+a.h+'px;cursor:move;user-select:none;touch-action:none;';
  const cvs=document.createElement('canvas');
  cvs.width=a.w; cvs.height=a.h;
  cvs.getContext('2d').drawImage(a.canvas,0,0,a.w,a.h);
  cvs.style.cssText='display:block;width:100%;height:100%;';
  div.appendChild(cvs);
  const del=document.createElement('div');
  del.textContent='×';
  del.style.cssText='position:absolute;top:-10px;right:-10px;width:20px;height:20px;background:#e94560;color:#fff;border-radius:50%;font-size:14px;line-height:20px;text-align:center;cursor:pointer;opacity:0;transition:opacity .15s;font-weight:bold;z-index:10;';
  div.addEventListener('mouseenter',()=>del.style.opacity='1');
  div.addEventListener('mouseleave',()=>del.style.opacity='0');
  del.addEventListener('click',e=>{
    e.stopPropagation();
    const list=annotations[currentPage]||[];
    const removed=list.splice(idx,1)[0];
    undoStack.push({pageNum:currentPage,annot:removed,action:'delete',idx});
    updateAnnotLayer();
  });
  div.appendChild(del);
  makeDraggable(div,a);
  pageContainer.appendChild(div);
}

function makeDraggable(div,annot){
  let ox,oy,sx,sy;
  function onDown(e){
    e.stopPropagation(); e.preventDefault();
    const pt=e.touches?e.touches[0]:e;
    ox=annot.x; oy=annot.y; sx=pt.clientX; sy=pt.clientY;
    document.addEventListener('mousemove',onMove);
    document.addEventListener('mouseup',onUp);
    document.addEventListener('touchmove',onMove,{passive:false});
    document.addEventListener('touchend',onUp);
  }
  function onMove(e){
    e.preventDefault();
    const pt=e.touches?e.touches[0]:e;
    annot.x=Math.max(0,Math.min(annotLayer.width-annot.w,ox+(pt.clientX-sx)));
    annot.y=Math.max(0,Math.min(annotLayer.height-annot.h,oy+(pt.clientY-sy)));
    div.style.left=annot.x+'px'; div.style.top=annot.y+'px';
    const ctx=annotLayer.getContext('2d');
    ctx.clearRect(0,0,annotLayer.width,annotLayer.height);
    (annotations[currentPage]||[]).forEach(a=>ctx.drawImage(a.canvas,a.x,a.y,a.w,a.h));
  }
  function onUp(){
    document.removeEventListener('mousemove',onMove);
    document.removeEventListener('mouseup',onUp);
    document.removeEventListener('touchmove',onMove);
    document.removeEventListener('touchend',onUp);
  }
  div.addEventListener('mousedown',onDown);
  div.addEventListener('touchstart',onDown,{passive:false});
}

// ── Signature Modal ──
const sigModal=document.getElementById('sigModal');
const sigCanvas=document.getElementById('sigCanvas');
const sigCtx=sigCanvas.getContext('2d');
let sigDrawing=false,sigLX=0,sigLY=0;

function openModal(){
  if(!pdfDoc){toast('请先打开 PDF 文件');return;}
  document.getElementById('sigModalTitle').textContent=mode==='sig'?'✍ 手写签名':'📅 手写日期';
  sigCtx.clearRect(0,0,sigCanvas.width,sigCanvas.height);
  sigCtx.fillStyle='#fff'; sigCtx.fillRect(0,0,sigCanvas.width,sigCanvas.height);
  sigModal.classList.add('open');
}

document.getElementById('pdfCanvas').addEventListener('click',openModal);
document.getElementById('annotLayer').addEventListener('click',openModal);

function getSigPt(e){
  const r=sigCanvas.getBoundingClientRect();
  const pt=e.touches?e.touches[0]:e;
  return{x:(pt.clientX-r.left)*(sigCanvas.width/r.width),y:(pt.clientY-r.top)*(sigCanvas.height/r.height)};
}
sigCanvas.addEventListener('mousedown',e=>{e.preventDefault();sigDrawing=true;const p=getSigPt(e);sigLX=p.x;sigLY=p.y;});
sigCanvas.addEventListener('mousemove',e=>{
  if(!sigDrawing)return;
  const p=getSigPt(e);
  sigCtx.strokeStyle=document.getElementById('colorPicker').value;
  sigCtx.lineWidth=parseInt(document.getElementById('strokeWidth').value);
  sigCtx.lineCap='round'; sigCtx.lineJoin='round';
  sigCtx.beginPath(); sigCtx.moveTo(sigLX,sigLY); sigCtx.lineTo(p.x,p.y); sigCtx.stroke();
  sigLX=p.x; sigLY=p.y;
});
sigCanvas.addEventListener('mouseup',()=>sigDrawing=false);
sigCanvas.addEventListener('mouseleave',()=>sigDrawing=false);
sigCanvas.addEventListener('touchstart',e=>{e.preventDefault();sigDrawing=true;const p=getSigPt(e);sigLX=p.x;sigLY=p.y;},{passive:false});
sigCanvas.addEventListener('touchmove',e=>{
  if(!sigDrawing)return; e.preventDefault();
  const p=getSigPt(e);
  sigCtx.strokeStyle=document.getElementById('colorPicker').value;
  sigCtx.lineWidth=parseInt(document.getElementById('strokeWidth').value);
  sigCtx.lineCap='round'; sigCtx.lineJoin='round';
  sigCtx.beginPath(); sigCtx.moveTo(sigLX,sigLY); sigCtx.lineTo(p.x,p.y); sigCtx.stroke();
  sigLX=p.x; sigLY=p.y;
},{passive:false});
sigCanvas.addEventListener('touchend',()=>sigDrawing=false);

document.getElementById('btnSigClear').addEventListener('click',()=>{
  sigCtx.clearRect(0,0,sigCanvas.width,sigCanvas.height);
  sigCtx.fillStyle='#fff'; sigCtx.fillRect(0,0,sigCanvas.width,sigCanvas.height);
});
document.getElementById('btnSigCancel').addEventListener('click',()=>sigModal.classList.remove('open'));
document.getElementById('btnSigConfirm').addEventListener('click',()=>{
  const id=sigCtx.getImageData(0,0,sigCanvas.width,sigCanvas.height),d=id.data;
  let mx=sigCanvas.width,my=sigCanvas.height,Mx=0,My=0,ok=false;
  for(let y=0;y<sigCanvas.height;y++) for(let x=0;x<sigCanvas.width;x++){
    const i=(y*sigCanvas.width+x)*4;
    if(d[i+3]>10&&!(d[i]>240&&d[i+1]>240&&d[i+2]>240)){
      ok=true; if(x<mx)mx=x; if(x>Mx)Mx=x; if(y<my)my=y; if(y>My)My=y;
    }
  }
  if(!ok){toast('请先书写内容');return;}
  const pd=10;
  mx=Math.max(0,mx-pd); my=Math.max(0,my-pd); Mx=Math.min(sigCanvas.width,Mx+pd); My=Math.min(sigCanvas.height,My+pd);
  const cw=Mx-mx,ch=My-my;
  const crop=document.createElement('canvas'); crop.width=cw; crop.height=ch;
  crop.getContext('2d').drawImage(sigCanvas,mx,my,cw,ch,0,0,cw,ch);
  const ax=Math.round((annotLayer.width-cw)/2), ay=Math.round((annotLayer.height-ch)/2);
  const annot={canvas:crop,x:ax,y:ay,w:cw,h:ch};
  if(!annotations[currentPage]) annotations[currentPage]=[];
  annotations[currentPage].push(annot);
  undoStack.push({pageNum:currentPage,annot,action:'add'});
  updateAnnotLayer();
  sigModal.classList.remove('open');
  toast('已插入中央，可拖拽调整位置');
});

// ── Undo ──
document.getElementById('btnUndo').addEventListener('click',()=>{
  if(!undoStack.length){toast('无可撤销操作');return;}
  const last=undoStack.pop();
  if(last.action==='add'){
    const l=annotations[last.pageNum]||[]; const i=l.indexOf(last.annot); if(i>=0)l.splice(i,1);
  } else if(last.action==='delete'){
    if(!annotations[last.pageNum]) annotations[last.pageNum]=[];
    annotations[last.pageNum].splice(last.idx,0,last.annot);
  }
  if(last.pageNum===currentPage) updateAnnotLayer();
  toast('已撤销');
});

// ── Clear page ──
document.getElementById('btnClear').addEventListener('click',()=>{
  if(!pdfDoc) return;
  if(!confirm('清除当前页全部标注？')) return;
  annotations[currentPage]=[]; updateAnnotLayer(); toast('已清除当前页标注');
});

// ── Navigation ──
document.getElementById('btnPrev').addEventListener('click',()=>{
  if(pdfDoc&&currentPage>1){currentPage--;renderPage(currentPage);}
});
document.getElementById('btnNext').addEventListener('click',()=>{
  if(pdfDoc&&currentPage<totalPages){currentPage++;renderPage(currentPage);}
});
document.addEventListener('keydown',e=>{
  if(e.target.tagName==='INPUT') return;
  if(sigModal.classList.contains('open')) return;
  if(e.key==='ArrowLeft'||e.key==='ArrowUp') document.getElementById('btnPrev').click();
  if(e.key==='ArrowRight'||e.key==='ArrowDown') document.getElementById('btnNext').click();
  if((e.ctrlKey||e.metaKey)&&e.key==='z'){ e.preventDefault(); document.getElementById('btnUndo').click(); }
});

// ── Thumbnails ──
async function buildThumbs(){
  thumbList.innerHTML='';
  for(let i=1;i<=totalPages;i++){
    const page=await pdfDoc.getPage(i);
    const vp=page.getViewport({scale:0.16});
    const cvs=document.createElement('canvas'); cvs.width=vp.width; cvs.height=vp.height;
    await page.render({canvasContext:cvs.getContext('2d'),viewport:vp}).promise;
    const wrap=document.createElement('div');
    wrap.className='thumbWrap'+(i===currentPage?' active':'');
    wrap.dataset.page=i; wrap.appendChild(cvs);
    wrap.addEventListener('click',()=>{currentPage=i;renderPage(i);});
    thumbList.appendChild(wrap);
  }
}
function updateThumbHighlight(){
  document.querySelectorAll('.thumbWrap').forEach(w=>{
    w.classList.toggle('active',parseInt(w.dataset.page)===currentPage);
  });
}

// ── Export high-res PDF ──
document.getElementById('btnExport').addEventListener('click',async()=>{
  if(!pdfDoc){toast('请先打开PDF');return;}
  toast('正在合成高清PDF，请稍候...');
  const exportScale=scale*2;
  const pages=[];
  for(let p=1;p<=totalPages;p++){
    const page=await pdfDoc.getPage(p);
    const vp=page.getViewport({scale:exportScale});
    const cvs=document.createElement('canvas'); cvs.width=vp.width; cvs.height=vp.height;
    const ctx=cvs.getContext('2d');
    await page.render({canvasContext:ctx,viewport:vp}).promise;
    const ratio=exportScale/scale;
    (annotations[p]||[]).forEach(a=>ctx.drawImage(a.canvas,a.x*ratio,a.y*ratio,a.w*ratio,a.h*ratio));
    pages.push({cvs,w:vp.width,h:vp.height});
  }
  const pdfBytes=buildImagePDF(pages);
  downloadBlob(pdfBytes,'signed_'+Date.now()+'.pdf','application/pdf');
  toast('导出完成！');
});

function buildImagePDF(pages){
  const enc=new TextEncoder();
  const chunks=[]; let offset=0; const offsets=[];
  function ws(s){const b=enc.encode(s);chunks.push(b);offset+=b.length;}
  function wb(b){chunks.push(b);offset+=b.length;}

  ws('%PDF-1.4\n%\xff\xff\xff\xff\n');

  const imgs=pages.map(p=>({jpeg:cvs2jpeg(p.cvs,0.93),w:p.w,h:p.h}));
  let id=1;
  const catId=id++, pgsDictId=id++;
  const pgIds=[],xoIds=[],ctIds=[];
  for(let i=0;i<pages.length;i++){pgIds.push(id++);xoIds.push(id++);ctIds.push(id++);}

  function obj(oid){offsets[oid]=offset;ws(oid+' 0 obj\n');}
  function eo(){ws('\nendobj\n');}

  obj(catId); ws('<</Type /Catalog /Pages '+pgsDictId+' 0 R>>'); eo();
  obj(pgsDictId);
  ws('<</Type /Pages /Kids [');
  pgIds.forEach(x=>ws(x+' 0 R '));
  ws('] /Count '+pages.length+'>>'); eo();

  for(let i=0;i<pages.length;i++){
    const {jpeg,w,h}=imgs[i];
    const pw=(w*72/96).toFixed(2), ph=(h*72/96).toFixed(2);
    obj(xoIds[i]);
    ws('<</Type /XObject /Subtype /Image /Width '+w+' /Height '+h+
      ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+jpeg.length+'>>\nstream\n');
    wb(jpeg); ws('\nendstream'); eo();
    const cs=enc.encode('q '+pw+' 0 0 '+ph+' 0 0 cm /Im0 Do Q');
    obj(ctIds[i]); ws('<</Length '+cs.length+'>>\nstream\n'); wb(cs); ws('\nendstream'); eo();
    obj(pgIds[i]);
    ws('<</Type /Page /Parent '+pgsDictId+' 0 R'+
      ' /MediaBox [0 0 '+pw+' '+ph+']'+
      ' /Contents '+ctIds[i]+' 0 R'+
      ' /Resources <</XObject <</Im0 '+xoIds[i]+' 0 R>>>>>>'); eo();
  }

  const xoff=offset, tot=id;
  ws('xref\n0 '+tot+'\n');
  ws('0000000000 65535 f \n');
  for(let i=1;i<tot;i++) ws(((offsets[i]||0)+'').padStart(10,'0')+' 00000 n \n');
  ws('trailer\n<</Size '+tot+' /Root '+catId+' 0 R>>\n');
  ws('startxref\n'+xoff+'\n%%EOF\n');

  const total=chunks.reduce((s,c)=>s+c.length,0);
  const out=new Uint8Array(total); let pos=0;
  chunks.forEach(c=>{out.set(c,pos);pos+=c.length;});
  return out;
}

function cvs2jpeg(cvs,q){
  const du=cvs.toDataURL('image/jpeg',q);
  const bin=atob(du.split(',')[1]);
  const a=new Uint8Array(bin.length);
  for(let i=0;i<bin.length;i++) a[i]=bin.charCodeAt(i);
  return a;
}

function downloadBlob(data,name,type){
  const url=URL.createObjectURL(new Blob([data],{type}));
  const a=document.createElement('a'); a.href=url; a.download=name; a.click();
  setTimeout(()=>URL.revokeObjectURL(url),3000);
}

})();
`;

const html = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PDF 签名工具 · 完全离线版</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,sans-serif;background:#12122a;color:#dde;height:100vh;display:flex;flex-direction:column;overflow:hidden}
#toolbar{background:#16213e;padding:9px 14px;display:flex;align-items:center;gap:8px;flex-shrink:0;border-bottom:1px solid #1e3a6e;flex-wrap:wrap;min-height:52px}
#toolbar h1{font-size:15px;font-weight:600;color:#e94560;margin-right:6px;white-space:nowrap;letter-spacing:-.3px}
.btn{padding:5px 12px;border:1px solid #1e3a6e;background:#1e3a6e;color:#ccd;border-radius:6px;cursor:pointer;font-size:12px;transition:background .12s,border-color .12s;white-space:nowrap}
.btn:hover{background:#e94560;border-color:#e94560;color:#fff}
.btn.active{background:#e94560;border-color:#e94560;color:#fff}
.sep{width:1px;height:22px;background:#1e3a6e;flex-shrink:0}
#pageInfo{font-size:12px;color:#778;white-space:nowrap;min-width:40px}
#colorPicker{width:28px;height:28px;border:1px solid #1e3a6e;border-radius:5px;cursor:pointer;padding:2px;background:transparent}
.lbl{font-size:11px;color:#667}
input[type=range]{width:72px;accent-color:#e94560;cursor:pointer}
#mainArea{display:flex;flex:1;overflow:hidden}
#sidebar{width:160px;background:#16213e;border-right:1px solid #1e3a6e;overflow-y:auto;flex-shrink:0;padding:8px 6px}
#sidebar h3{font-size:10px;color:#556;text-transform:uppercase;letter-spacing:.08em;padding:0 0 8px}
.thumbWrap{margin-bottom:5px;cursor:pointer;border:2px solid transparent;border-radius:4px;overflow:hidden;transition:border-color .12s}
.thumbWrap:hover{border-color:#1e3a6e}
.thumbWrap.active{border-color:#e94560}
.thumbWrap canvas{width:100%;display:block;vertical-align:top}
#canvasArea{flex:1;overflow:auto;display:flex;justify-content:center;align-items:flex-start;padding:24px;background:#0e0e20}
#pageContainer{position:relative;display:inline-block;line-height:0}
#pdfCanvas{display:block;box-shadow:0 6px 32px rgba(0,0,0,.6)}
#annotLayer{position:absolute;top:0;left:0;pointer-events:none}
#sigModal{display:none;position:fixed;inset:0;background:rgba(0,0,0,.75);z-index:999;align-items:center;justify-content:center}
#sigModal.open{display:flex}
#sigModalBox{background:#16213e;border:1px solid #1e3a6e;border-radius:12px;padding:20px;width:480px;max-width:95vw;box-shadow:0 12px 48px rgba(0,0,0,.5)}
#sigModalBox h2{font-size:14px;font-weight:600;margin-bottom:12px;color:#e94560}
#sigCanvas{background:#fff;border-radius:6px;cursor:crosshair;display:block;width:100%;touch-action:none;border:1px solid #1e3a6e}
#sigModalBtns{display:flex;gap:8px;margin-top:12px;justify-content:flex-end}
#dropOverlay{display:none;position:fixed;inset:0;background:rgba(233,69,96,.12);z-index:888;align-items:center;justify-content:center;border:3px dashed #e94560;pointer-events:none}
#dropOverlay.show{display:flex}
#dropOverlay span{font-size:20px;font-weight:600;color:#e94560;text-shadow:0 2px 8px rgba(0,0,0,.5)}
#empty{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);text-align:center;pointer-events:none;padding:40px}
#empty svg{width:56px;height:56px;opacity:.2;display:block;margin:0 auto 14px}
#empty p{font-size:13px;color:#445;line-height:1.8}
.toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#e94560;color:#fff;padding:7px 18px;border-radius:8px;font-size:12px;z-index:9999;opacity:0;transition:opacity .25s;pointer-events:none;white-space:nowrap}
.toast.show{opacity:1}
</style>
</head>
<body>
<div id="toolbar">
  <h1>✍ PDF 签名</h1>
  <button class="btn" id="btnOpen">📂 打开</button>
  <input type="file" id="fileInput" accept=".pdf" style="display:none">
  <div class="sep"></div>
  <button class="btn active" id="btnSig">✍ 签名</button>
  <button class="btn" id="btnDate">📅 日期</button>
  <div class="sep"></div>
  <span class="lbl">粗细</span>
  <input type="range" id="strokeWidth" min="1" max="14" value="3">
  <input type="color" id="colorPicker" value="#000000" title="笔迹颜色">
  <div class="sep"></div>
  <button class="btn" id="btnUndo">↩ 撤销</button>
  <button class="btn" id="btnClear">🗑 清除</button>
  <div class="sep"></div>
  <button class="btn" id="btnExport" style="background:#1a7a3f;border-color:#1a7a3f;color:#fff">⬇ 导出PDF</button>
  <div class="sep"></div>
  <button class="btn" id="btnPrev">‹</button>
  <span id="pageInfo">–/–</span>
  <button class="btn" id="btnNext">›</button>
  <div class="sep"></div>
  <span class="lbl">缩放</span>
  <input type="range" id="zoomRange" min="40" max="300" value="100" style="width:80px">
  <span id="zoomLabel" style="font-size:11px;color:#667;min-width:36px">100%</span>
</div>

<div id="mainArea">
  <div id="sidebar">
    <h3>页面</h3>
    <div id="thumbList"></div>
  </div>
  <div id="canvasArea">
    <div id="pageContainer">
      <canvas id="pdfCanvas"></canvas>
      <canvas id="annotLayer"></canvas>
      <div id="empty">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.2">
          <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
          <polyline points="14 2 14 8 20 8"/>
          <line x1="16" y1="13" x2="8" y2="13"/>
          <line x1="16" y1="17" x2="8" y2="17"/>
        </svg>
        <p>将 PDF 拖拽至此<br>或点击「📂 打开」按钮<br><br>
        <span style="font-size:11px;color:#334">点击页面弹出签名板 · 拖拽定位 · Ctrl+Z 撤销</span>
        </p>
      </div>
    </div>
  </div>
</div>

<div id="sigModal">
  <div id="sigModalBox">
    <h2 id="sigModalTitle">✍ 手写签名</h2>
    <canvas id="sigCanvas" width="440" height="180"></canvas>
    <div id="sigModalBtns">
      <button class="btn" id="btnSigClear">清除</button>
      <button class="btn" id="btnSigCancel">取消</button>
      <button class="btn" id="btnSigConfirm" style="background:#e94560;border-color:#e94560;color:#fff">确认插入</button>
    </div>
  </div>
</div>

<div id="dropOverlay"><span>松开以加载 PDF</span></div>
<div class="toast" id="toast"></div>

<script>
${pdfLib}
</script>
<script>
${appJS}
</script>
</body>
</html>`;

fs.writeFileSync('pdf_signer.html', html, 'utf8');
const size = fs.statSync('pdf_signer.html').size;
console.log('Done. File size:', Math.round(size/1024)+'KB');
