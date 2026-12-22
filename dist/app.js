import * as THREE from 'three';
import { GLTFLoader } from './vendor/GLTFLoader.js';
import { OrbitControls } from './vendor/OrbitControls.js';

const $ = (s, el = document) => el.querySelector(s);
let live = false, data;
try {
  const response = await fetch('/cabinet/catalog/', {cache:'no-store'});
  if (response.ok) {data=await response.json();live=true}
} catch {}
if (!live && ['makershop3d.ru','www.makershop3d.ru'].includes(location.hostname)) {
  $('#list').textContent='Каталог сейчас недоступен. Попробуйте обновить страницу через минуту.';
  $('#order').hidden=true;
  throw new Error('Нет связи с каталогом');
}
if (!live) data = await (await fetch('catalog.json', { cache:'no-cache' })).json();
$('.authlink').hidden=!live;
$('#manageCategories').hidden=!data.manage_categories;
if (live) {
  $('#order').hidden=true;$('#vOrder').hidden=false;
}
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
data.categories=data.categories.filter(c=>data.products.some(p=>p.cat===c.id));
const cats = Object.fromEntries(data.categories.map(c => [c.id, c]));
const items = data.products;

/* ---------- контакты ---------- */
const links = (data.contacts || []).filter(c => c.url);
if (links.length) {
  $('#ctaTop').hidden = false; $('#vOrder').hidden = false;
  $('#contacts').innerHTML = links.map(c => `<a class="${c.kind || ''}" href="${c.url}" target="_blank" rel="noopener">${c.label}</a>`).join('');
} else {
  $('#contacts').innerHTML = '<p style="margin:0;color:var(--soft)">Контакты скоро появятся.</p>';
}

/* ---------- каталог ---------- */
const rub = p => `${p} ₽`;
const nav = $('.catalogNav'), chips = $('#chips'), all = $('#allSections'), menu = $('#sectionMenu');
nav.hidden = !data.categories.length;
const chipMarkup = data.categories.map(c => `<a href="#cat-${esc(c.id)}">${esc(c.emoji)} ${esc(c.title)}</a>`).join('');
chips.innerHTML = menu.innerHTML = chipMarkup;
$('#list').innerHTML = data.categories.map(c => {
  const list = items.filter(p => p.cat === c.id);
  if (!list.length) return '';
  return `<section class="sec" id="cat-${esc(c.id)}"><h2>${c.emoji ? `<span class="em">${esc(c.emoji)}</span>` : ''}<span>${esc(c.title)}</span></h2><div class="grid">${
    list.map(p => `<button class="card" data-id="${p.id}" aria-label="${esc(p.name)}, ${rub(p.price)}. Открыть карточку">
      <div class="thumb">${p.thumb ? `<img src="${p.thumb}" alt="" loading="lazy">` : '<i class="ph"></i>'}${p.model ? '<span class="badge">3D</span>' : ''}</div>
      <div class="info"><b>${esc(p.name)}</b>${p.note ? `<small>${esc(p.note)}</small>` : ''}<span class="price">${rub(p.price)}</span></div>
    </button>`).join('')}</div></section>`;
}).join('') || 'Скоро здесь появятся товары.';

// На узком экране и в длинном каталоге можно раскрыть сразу все разделы.
function showMenu(open) {
  menu.hidden = !open;
  all.setAttribute('aria-expanded', String(open));
}
function centerChip(a) {
  if (a) chips.scrollLeft = a.offsetLeft + (a.offsetWidth - chips.clientWidth) / 2;
}
function fitMenu() {
  const width = $('.chipRow').clientWidth;
  all.hidden = chips.scrollWidth <= width + 1;
  if (all.hidden) showMenu(false);
  centerChip(chips.querySelector('.on'));
}
all.onclick = () => showMenu(menu.hidden);
nav.addEventListener('click', e => { if (e.target.closest('a')) showMenu(false); });
document.addEventListener('click', e => { if (!nav.contains(e.target)) showMenu(false); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !menu.hidden) { showMenu(false); all.focus(); }
});
nav.addEventListener('focusout', e => { if (e.relatedTarget && !nav.contains(e.relatedTarget)) showMenu(false); });
new ResizeObserver(fitMenu).observe($('.chipRow'));
document.fonts.ready.then(fitMenu);

// Подсветка прокручивает только горизонтальную ленту, не саму страницу.
const chipLinks = [...document.querySelectorAll('#chips a')];
const chipObserver = new IntersectionObserver(es => es.forEach(e => {
  if (!e.isIntersecting) return;
  chipLinks.forEach(a => {
    const on = a.getAttribute('href') === '#' + e.target.id;
    a.classList.toggle('on', on);
    if (on) centerChip(a);
  });
}), { rootMargin: '-35% 0px -60% 0px' });
document.querySelectorAll('.sec').forEach(s => chipObserver.observe(s));

/* ---------- 3D ---------- */
const loader = new GLTFLoader();
const cache = new Map();
function loadModel(url) {
  if (!cache.has(url)) cache.set(url, loader.loadAsync(url).then(g => g.scene));
  return cache.get(url);
}

function makeStage(canvas, w, h, { preserve = false } = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: preserve });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(w, h, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 0.95;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xfffaf2, 0xcdb89a, 1.1));
  const sun = new THREE.DirectionalLight(0xffffff, 1.9);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.6; sun.shadow.radius = 4;
  scene.add(sun, sun.target);
  const fill = new THREE.DirectionalLight(0xfff1e0, 0.7);
  scene.add(fill);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: 0.18, color: 0x5a3520 }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  const camera = new THREE.PerspectiveCamera(30, w / h, 1, 5000);
  return { renderer, scene, camera, sun, fill, ground, holder: null };
}

function place(st, model, fit = 1) {
  if (st.holder) st.scene.remove(st.holder);
  const holder = new THREE.Group();
  holder.add(model);
  model.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; if (o.material) { o.material.roughness = 0.72; o.material.metalness = 0; } } });
  const box = new THREE.Box3().setFromObject(model);
  const c = box.getCenter(new THREE.Vector3());
  model.position.sub(new THREE.Vector3(c.x, box.min.y, c.z));
  st.scene.add(holder); st.holder = holder;
  const size = box.getSize(new THREE.Vector3());
  const r = size.length() / 2;
  st.ground.scale.setScalar(r * 8);
  st.sun.position.set(-r * 1.2, r * 2.6, r * 1.6); st.sun.target.position.set(0, 0, 0);
  const sc = st.sun.shadow.camera; sc.left = sc.bottom = -r * 1.4; sc.right = sc.top = r * 1.4; sc.near = 0.1; sc.far = r * 8; sc.updateProjectionMatrix();
  st.fill.position.set(r * 2, r * 1.2, -r * 1.5);
  // камера: спереди-сверху, вписываем сферу
  const dist = r / Math.sin(THREE.MathUtils.degToRad(st.camera.fov / 2)) * 0.98 / fit;
  const flat = size.y < Math.max(size.x, size.z) * 0.35;
  const elev = THREE.MathUtils.degToRad(flat ? 52 : 24);
  const target = new THREE.Vector3(0, size.y * 0.42, 0);
  st.camera.position.set(dist * Math.cos(elev) * 0.5, target.y + dist * Math.sin(elev), dist * Math.cos(elev) * 0.86);
  st.camera.near = dist / 50; st.camera.far = dist * 10; st.camera.updateProjectionMatrix();
  st.camera.lookAt(target);
  return { target, dist };
}

/* ---------- миниатюры (если нет готовых картинок) ---------- */
let thumbStage;
const thumbQueue = [];
let thumbBusy = false;
async function renderThumb(p) {
  if (!thumbStage) {
    const cv = document.createElement('canvas');
    thumbStage = makeStage(cv, 520, 520, { preserve: true });
    thumbStage.renderer.setPixelRatio(1);
  }
  const model = (await loadModel(p.model)).clone();
  place(thumbStage, model, 1.05);
  thumbStage.renderer.render(thumbStage.scene, thumbStage.camera);
  return thumbStage.renderer.domElement.toDataURL('image/webp', 0.9);
}
async function pump() {
  if (thumbBusy) return; thumbBusy = true;
  while (thumbQueue.length) {
    const { p, el } = thumbQueue.shift();
    try { const url = await renderThumb(p); el.innerHTML = `<img src="${url}" alt="">` + (p.model ? '<span class="badge">3D</span>' : ''); }
    catch (e) { console.error(p.id, e); }
  }
  thumbBusy = false;
}
const io = new IntersectionObserver(es => es.forEach(e => {
  if (!e.isIntersecting) return;
  io.unobserve(e.target);
  const p = items.find(x => x.id === e.target.dataset.id);
  thumbQueue.push({ p, el: $('.thumb', e.target) }); pump();
}), { rootMargin: '300px' });
document.querySelectorAll('.card').forEach(el => {
  const p = items.find(x => x.id === el.dataset.id);
  if (!p.thumb && p.model) io.observe(el);
});

/* ---------- окно просмотра ---------- */
const dlg = $('#viewer');
let view, controls, raf, cur = -1, spin = true;
function ensureView() {
  if (view) return;
  const cv = document.createElement('canvas');
  $('#vStage').prepend(cv);
  const r = $('#vStage').getBoundingClientRect();
  view = makeStage(cv, r.width, r.height);
  controls = new OrbitControls(view.camera, cv);
  controls.enableDamping = true; controls.dampingFactor = 0.08;
  controls.autoRotate = true; controls.autoRotateSpeed = 1.6;
  controls.enablePan = false; controls.maxPolarAngle = Math.PI * 0.62;
  controls.addEventListener('start', () => setSpin(false));
  new ResizeObserver(() => {
    const b = $('#vStage').getBoundingClientRect();
    if (!b.width) return;
    view.renderer.setSize(b.width, b.height, false);
    view.camera.aspect = b.width / b.height; view.camera.updateProjectionMatrix();
  }).observe($('#vStage'));
}
function setSpin(v) { spin = v; if (controls) controls.autoRotate = v; $('#vSpin').textContent = v ? 'Пауза' : 'Крутить'; }
function loop() { raf = requestAnimationFrame(loop); controls.update(); view.renderer.render(view.scene, view.camera); }

let opened = 0;
async function open(i, push = true, media = 0) {
  const sequence = ++opened;
  cur = (i + items.length) % items.length;
  const p = items[cur];
  $('#vTitle').textContent = p.name;
  $('#vEdit').hidden=!p.edit;
  if (p.edit) $('#vEdit').href=p.edit; else $('#vEdit').removeAttribute('href');
  $('#vCat').textContent = cats[p.cat]?.title || '';
  $('#vNote').textContent = p.note || '';
  $('#vPrice').textContent = rub(p.price);
  if (!dlg.open) dlg.showModal();
  if (push) history.replaceState(null, '', '#' + p.id);
  const photo = $('#vPhoto');
  if(live) $('#vOrder').href='/cabinet/buy/'+encodeURIComponent(p.id)+'/';
  const pics=p.photos || (p.photo?[p.photo]:[]);
  const gallery=$('#gallery');gallery.replaceChildren();
  const tabs=pics.map((v,k)=>'Фото '+(k+1));
  if (p.model) tabs.push('3D');
  gallery.hidden=tabs.length<2;
  tabs.forEach((v,k)=>{
    const tab=document.createElement('button');tab.textContent=v;
    tab.setAttribute('aria-pressed',String(k===media));tab.onclick=()=>open(i,false,k);gallery.append(tab);
  });
  if (pics[media]) {
    if (view) { view.renderer.domElement.hidden = true; cancelAnimationFrame(raf); }
    photo.src = pics[media]; photo.alt = p.name; photo.hidden = false;
    $('#vLoad').hidden = true; $('#vHint').textContent = p.model?'Нажмите 3D, чтобы покрутить модель':'Фото изделия';
    $('#vSpin').hidden = true;
    return;
  }
  photo.hidden = true; $('#vSpin').hidden = false;
  $('#vHint').textContent = 'Крутите мышью или пальцем, приближайте колёсиком или двумя пальцами';
  ensureView();
  view.renderer.domElement.hidden = false;
  $('#vLoad').hidden = false;
  const want = cur;
  try {
    const model = (await loadModel(p.model)).clone();
    if (sequence !== opened || want !== cur || !dlg.open) return;
    const b = $('#vStage').getBoundingClientRect();
    view.renderer.setSize(b.width, b.height, false);
    view.camera.aspect = b.width / b.height;
    const { target, dist } = place(view, model, 1.0);
    controls.target.copy(target); controls.minDistance = dist * 0.25; controls.maxDistance = dist * 2.5;
    controls.update(); setSpin(true);
  } catch (e) { if (sequence !== opened) return; console.error(e); $('#vHint').textContent = 'Не получилось загрузить модель'; }
  $('#vLoad').hidden = true;
  cancelAnimationFrame(raf); loop();
}
function close() { dlg.close(); }
dlg.addEventListener('close', () => { cancelAnimationFrame(raf); history.replaceState(null, '', location.pathname + location.search); });
dlg.addEventListener('click', e => { if (e.target === dlg) close(); });
$('#vClose').onclick = close;
$('#vPrev').onclick = () => open(cur - 1);
$('#vNext').onclick = () => open(cur + 1);
$('#vSpin').onclick = () => setSpin(!spin);
$('#vOrder').onclick = () => close();
document.addEventListener('keydown', e => {
  if (!dlg.open) return;
  if (e.key === 'ArrowRight') open(cur + 1);
  if (e.key === 'ArrowLeft') open(cur - 1);
});
$('#list').addEventListener('click', e => {
  const c = e.target.closest('.card'); if (c) open(items.findIndex(p => p.id === c.dataset.id));
});
const fromHash = items.findIndex(p => '#' + p.id === location.hash);
if (fromHash >= 0) open(fromHash, false);
else if (location.hash.startsWith('#cat-')) document.getElementById(location.hash.slice(1))?.scrollIntoView();

/* ---------- режим сборки миниатюр: ?thumbs ---------- */
if (new URLSearchParams(location.search).has('thumbs')) {
  const out = [];
  for (const p of items.filter(x => x.model)) {
    const url = await renderThumb(p);
    const r = await fetch('/__thumb/' + p.id, { method: 'POST', body: url });
    out.push(p.id + ':' + r.status);
  }
  document.title = 'THUMBS DONE ' + out.length;
  window.__thumbs = out;
}
