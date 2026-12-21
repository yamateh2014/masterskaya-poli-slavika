// Пока DNS обновляется, на Pages можно посмотреть витрину и попробовать оттиск.
if (location.hostname==='yamateh2014.github.io') {
  const target='https://makershop3d.ru';
  const probe=new Image();
  probe.onload=()=>{
    if (location.pathname.includes('/roller/')) {
      if (!window.editedLayout) location.replace(target+'/roller/');
      else {
        const a=document.getElementById('account');
        a.hidden=false; a.href=target+'/roller/'; a.textContent='К оформлению';
      }
    } else location.replace(target+'/'+location.hash);
  };
  probe.src=target+'/roller/roller.webp';
  addEventListener('input',()=>{window.editedLayout=true},{once:true});
}
