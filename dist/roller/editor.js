'use strict';
const $ = id => document.getElementById(id);
const W=3142,H=350, palette=['#963a2a','#1a573f','#234679','#292728'];
let color=palette[0], logo, frozen, artwork;
const ids=['line1','line2','left','right','url'];
const blank=()=>Object.assign(document.createElement('canvas'),{width:W,height:H});
const raw=blank(), ctx=raw.getContext('2d',{willReadFrequently:true});
const options={heart:'Сердце',none:'Без знака',logo:'Логотип',qr:'QR-код'};
for(const side of ['left','right']) for(const [key,name] of Object.entries(options)) $(side).add(new Option(name,key));
for(const [i,tone] of palette.entries()){
  const b=document.createElement('button');
  b.className='swatch';b.style.background=tone;b.title=['Терракотовый','Зелёный','Синий','Чёрный'][i];
  b.setAttribute('aria-label',b.title);b.onclick=()=>{color=tone;refresh()};$('colors').appendChild(b);
}
function report(txt,error=false){
  $('warning').textContent=txt;$('warning').classList.toggle('error',error);
  $('action').disabled=error;
}
function reset(){
  frozen=null;logo=null;color=palette[0];
  $('line1').value='Мастерская';$('line2').value='Поли и Славика';
  $('left').value=$('right').value='heart';$('caps').checked=true;$('invert').checked=false;
  $('url').value=$('image').value=$('readQr').value='';$('contrast').value=158;
  refresh();
}
function pack(bits){
  let s='';for(let i=0;i<bits.length;i+=16000)s+=String.fromCharCode(...bits.subarray(i,i+16000));
  return btoa(s);
}
function unpack(s){
  if(typeof s!=='string'||s.length!==183284)throw Error('Неверный размер макета.');
  const bytes=Uint8Array.from(atob(s),x=>x.charCodeAt(0));
  if(bytes.length!==137463)throw Error('Неверный формат маски.');
  return bytes;
}
function restore(a){
  if(a.version!==1||a.width!==W||a.height!==H||!palette.includes(a.color))throw Error('Файл другой версии.');
  unpack(a.mask);
  for(const id of ids)$(id).value=a[id]||'';
  $('caps').checked=a.caps;logo=null;$('image').value='';color=a.color;frozen=a;refresh();
}
function display(bits){
  const c=$('preview').getContext('2d'),im=c.createImageData(W,H);
  const col=color.slice(1).match(/../g).map(x=>parseInt(x,16));
  for(let i=0;i<W*H;i++)if(bits[i>>3]&(128>>(i&7))){
    const k=4*i;im.data[k]=col[0];im.data[k+1]=col[1];im.data[k+2]=col[2];im.data[k+3]=255;
  }
  c.putImageData(im,0,0);$('zoomed').getContext('2d').putImageData(im,0,0);
}
function makeLogo(){
  if(!logo)throw Error('Выберите картинку для логотипа.');
  const {data,width:w,height:h}=logo;
  const pic=Object.assign(blank(),{width:w,height:h}),c=pic.getContext('2d'),im=c.createImageData(w,h);
  let x0=w,x1=0,y0=h,y1=0;
  for(let i=0;i<w*h;i++){
    let k=i*4, l=.299*data[k]+.587*data[k+1]+.114*data[k+2];
    if(data[k+3]>100&&($('invert').checked?255-l:l)<Number($('contrast').value)){
      im.data[k+3]=255;
      const x=i%w,y=Math.floor(i/w);x0=Math.min(x,x0);x1=Math.max(x,x1);y0=Math.min(y,y0);y1=Math.max(y,y1);
    }
  }
  if(x0>=x1||y0>=y1)throw Error('Знак не виден. Подберите порог или включите инверсию.');
  c.putImageData(im,0,0);
  const k=Math.min(440/(x1+1-x0),285/(y1+1-y0)),dx=Math.round(k*(x1+1-x0)),dy=Math.round(k*(y1+1-y0));
  return {size:dx,draw:x=>ctx.drawImage(pic,x0,y0,x1-x0+1,y1-y0+1,x,Math.round((H-dy)/2),dx,dy)};
}
function code(text){
  let u;
  try {u=new URL(text)}catch{}
  if(!u||!['http:','https:'].includes(u.protocol)||!u.hostname||u.username||u.password||/\s/.test(text))throw Error('Укажите полный адрес сайта, например https://example.ru');
  // Для адреса без пути регистр протокола и домена не меняет назначение.
  let value=text;
  if(/^https?:\/\/[a-zA-Z0-9.-]+\/?$/i.test(text))value=text.toUpperCase();
  let qr=QRCode.create(value,{errorCorrectionLevel:'M'});
  if(qr.version>1){ const shorter=QRCode.create(value,{errorCorrectionLevel:'L'});if(shorter.version<qr.version)qr=shorter; }
  if(qr.version>2)throw Error('Ссылка слишком длинная для узкого ролика. Нужен короткий адрес без меток.');
  const n=qr.modules.size, d=n===21?16:13;
  $('qrNote').textContent='Ячейка '+(d/25).toFixed(2).replace('.',',')+' мм. Оставьте чистую бумагу над оттиском и под ним.';
  return {size:(n+8)*d,draw:x=>{
    for(let i=0;i<n;i++)for(let j=0;j<n;j++)
      if(qr.modules.get(i,j))ctx.fillRect(x+(j+4)*d-1,Math.floor((H-n*d)/2)+i*d,d+2,d);
  }};
}
function sign(name,url){
  if(name==='qr')return code(url);
  if(name==='logo')return makeLogo();
  if(name==='heart')return {size:252, draw:x=>{
    ctx.save();ctx.translate(x,65);
    ctx.fill(new Path2D('M126 220 C98 198 0 135 0 68 C0 -7 87 -25 126 36 C165 -25 252 -7 252 68 C252 135 154 198 126 220Z'));ctx.restore();
  }};
  return {size:0,draw:()=>{}};
}
function compose(){
  let a={version:1,width:W,height:H,caps:$('caps').checked,color};
  for(let id of ids)a[id]=$(id).value.trim();
  const sides=[a.left,a.right],hasQr=sides.includes('qr');
  if(!hasQr)a.url='';
  const left=sign(a.left,a.url),right=sign(a.right,a.url);
  const lines=[a.line1,a.line2].filter(Boolean).map(s=>a.caps?s.toUpperCase():s);
  if(!lines.length&&!left.size&&!right.size)throw Error('Введите название или добавьте знак.');
  if(lines.some(s=>/[^\u0020-\u007eА-Яа-яЁё«»№—–…₽]/u.test(s)))throw Error('Используйте кириллицу, латиницу, цифры и обычные знаки. Рисунок можно добавить через логотип.');
  ctx.resetTransform();ctx.clearRect(0,0,W,H);ctx.fillStyle='#000';
  left.draw(50);right.draw(W-50-right.size);
  const start=65+left.size+(left.size?34:0),end=W-65-right.size-(right.size?34:0);
  ctx.font='950 240px Poli';ctx.textBaseline='alphabetic';
  const metrics=lines.map(t=>ctx.measureText(t));
  let small=false;
  metrics.forEach((m,i)=>{
    const l=m.actualBoundingBoxLeft, w=m.actualBoundingBoxRight+l, top=m.actualBoundingBoxAscent,h=top+m.actualBoundingBoxDescent;
    const two=lines.length===2,cy=two?[93,257][i]:175;
    if(!h||!w)throw Error('Не удалось разобрать надпись.');
    const scale=Math.min((two?135:288)/h,(end-start)/w,two?.91:1.75);
    if(scale<.325)throw Error('Сократите надпись или разбейте её на две строки, чтобы буквы были крупнее.');
    if(scale<.50)small=true;
    const x=(start+end-w*scale)/2;
    ctx.save();ctx.translate(x+l*scale,cy+(top-h/2)*scale);ctx.scale(scale,scale);ctx.fillText(lines[i],0,0);ctx.restore();
    if(two&&!i&&x-start>200)for(const cx of [x-122,end-(x-start)+122]){
      ctx.beginPath();ctx.roundRect(cx-75,cy-11,150,22,11);ctx.fill();
    }
  });
  const image=ctx.getImageData(0,0,W,H),bits=new Uint8Array(Math.ceil(W*H/8));let edges=0,ink=0,last=false;
  for(let i=0;i<W*H;i++){
    const black=image.data[i*4+3]>127;
    if(black){bits[i>>3]|=128>>(i&7);ink++}
    if(last!==black)edges++;last=black;
  }
  if(edges>64000)throw Error('Слишком много деталей. Упростите логотип или измените порог.');
  if(ink<100)throw Error('Макет слишком пустой.');
  a.mask=pack(bits);
  return [a,small?'Мелкий текст. Для чёткого оттиска лучше сократить надпись.':hasQr?'Читаемость QR-кода мастер проверит на пробном оттиске.':sides.includes('logo')?'Проверьте контуры на увеличенном оттиске. Мелкие детали могут слиться.':'Макет помещается на один оборот роллера.'];
}
function refresh(){
  for(const b of $('colors').children)b.classList.toggle('active',palette.indexOf(color)===Array.from($('colors').children).indexOf(b));
  const types=[$('left').value,$('right').value];
  $('imageSettings').hidden=!types.includes('logo');$('qrSettings').hidden=!types.includes('qr');
  $('qrNote').textContent='Подойдёт короткая ссылка. QR-код разместится с отступами по бокам.';
  artwork=null;window.changed?.();
  try{
    const [a,note]=frozen?[{...frozen,color},'Точный оттиск из заказа. Для изменения загруженного логотипа понадобится исходное фото.']:compose();
    display(unpack(a.mask));artwork=a;report(note);
  }catch(e){
    $('preview').getContext('2d').clearRect(0,0,W,H);
    $('zoomed').getContext('2d').clearRect(0,0,W,H);report(e.message,true);
  }
}
async function readFile(file,qr){
  try{
    if(!file)return;
    if(file.size>5*1024*1024||!/^image\/(png|jpeg|webp)$/.test(file.type))throw Error('Выберите JPG, PNG или WebP до 5 МБ.');
    const src=await createImageBitmap(file),size=qr?1000:650,k=Math.min(1,size/Math.max(src.width,src.height));
    const canvas=Object.assign(blank(),{width:Math.max(1,Math.round(src.width*k)),height:Math.max(1,Math.round(src.height*k))});
    const c=canvas.getContext('2d');if(qr){c.fillStyle='white';c.fillRect(0,0,canvas.width,canvas.height)}
    c.drawImage(src,0,0,canvas.width,canvas.height);src.close();
    const im=c.getImageData(0,0,canvas.width,canvas.height);
    if(qr){
      const res=jsQR(im.data,im.width,im.height);if(!res)throw Error('QR-код не распознан. Вставьте адрес вручную.');
      $('url').value=res.data;
    }else logo=im;
    frozen=null;refresh();
  }catch(e){artwork=null;report(e.name==='InvalidStateError'?'Не удалось открыть картинку':e.message,true)}
}
$('image').onchange=e=>readFile(e.target.files[0],false);
$('readQr').onchange=e=>readFile(e.target.files[0],true);
for(const id of [...ids,'caps','contrast','invert'])$(id).oninput=()=>{frozen=null;refresh()};
$('surface').onclick=()=>{$('surface').textContent=document.body.classList.toggle('white')?'На крафте':'На белой бумаге'};
$('zoom').onclick=()=>$('large').showModal();$('libs').onclick=()=>$('license').showModal();
for(const button of document.querySelectorAll('.close'))button.onclick=()=>button.closest('dialog').close();
$('reset').onclick=reset;
const ready=document.fonts.load('950 240px Poli','Мастерская').then(reset);
