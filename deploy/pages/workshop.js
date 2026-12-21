// Переход для ранее закешированных страниц каталога и редактора.
if (location.hostname === 'yamateh2014.github.io') {
  const section = location.pathname.includes('/roller/') ? '/roller/' : '/';
  location.replace('https://makershop3d.ru' + section + location.search + location.hash);
}
