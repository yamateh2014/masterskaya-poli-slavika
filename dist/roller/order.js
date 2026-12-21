'use strict';
let token;
const github=location.hostname.endsWith('.github.io');
const address=window.workshopHost || '';
if(github){
  if(address)location.replace(address+'/roller/');
  else { $('account').hidden=true; $('action').textContent='Как заказать'; }
}
function save(){
  if(!artwork)return;
  token ||= crypto.randomUUID();
  sessionStorage.setItem('roller-v1',JSON.stringify({artwork,token}));
}
window.changed=()=>{token=null};
async function state(){
  if(github||location.protocol==='file:')return;
  const r=await fetch('/cabinet/state/',{cache:'no-store'});
  if(!r.ok)throw Error();
  return r.json();
}
async function checkout(){
  if(!artwork)return;
  const d=$('checkout');$('login').hidden=$('purchase').hidden=true;
  $('error').textContent='Проверяем вход…';if(!d.open)d.showModal();
  try{
    const account=await state();
    if(!account)throw Error();
    save();$('login').hidden=account.signed;$('purchase').hidden=!account.signed;
    $('error').textContent='';
  }catch{
    $('error').textContent=github?'На этой витрине доступен просмотр. Приём заказов откроется после подключения домена.':'Нет связи с кабинетом. Попробуйте позже.';
  }
}
$('action').onclick=checkout;
$('purchase').onsubmit=async e=>{
  e.preventDefault();if(!artwork)return;
  $('send').disabled=true;$('error').textContent='';
  try{
    const account=await state();
    if(!account.signed){await checkout();return}
    const data=new FormData(e.target);
    save();data.set('token',token);data.set('art',JSON.stringify(artwork));
    const res=await fetch('/cabinet/order/',{method:'POST',headers:{'X-CSRFToken':account.csrf},body:data});
    if(res.status===429)throw Error('Слишком много заявок. Подождите минуту.');
    const info=await res.json();
    if(!res.ok||!info.id)throw Error(info.error||'Проверьте форму.');
    sessionStorage.removeItem('roller-v1');location.assign('/cabinet/#order-'+info.id);
  }catch(e){$('error').textContent=e.name==='Error'?e.message:'Заказ не подтверждён. Проверьте соединение и личный кабинет.'}
  finally{$('send').disabled=false}
};
ready.then(()=>{
  if(!new URLSearchParams(location.search).has('order'))return;
  const stored=sessionStorage.getItem('roller-v1');
  history.replaceState(null,'',location.pathname);
  if(stored){
    const draft=JSON.parse(stored);restore(draft.artwork);token=draft.token;checkout();
  }else report('Макет не сохранился. Проверьте оттиск перед заказом.');
});
