'use strict';

(() => {
  const el = id => document.getElementById(id);
  const number = document.querySelector('[data-order]').dataset.order;
  const action = el('action');
  const status = el('warning');
  const downloads = [el('download3mf'), el('downloadstl')];
  let active, timer, orderMask;

  function message(text, error = false) {
    status.textContent = text;
    status.classList.toggle('error', error);
  }

  function stop() {
    clearTimeout(timer);
    active?.terminate();
    active = null;
    status.classList.remove('busy');
    el('cancel').hidden = true;
  }

  function clear() {
    stop();
    for (const link of downloads) {
      if (link.hasAttribute('href')) URL.revokeObjectURL(link.href);
      link.removeAttribute('href');
      link.removeAttribute('download');
    }
    el('result').hidden = true;
    action.hidden = false;
    action.textContent = 'Построить 3D-модель';
  }

  function retry(text, error = true) {
    clear();
    message(text, error);
    action.disabled = false;
    action.textContent = 'Построить заново';
  }

  function finish(data) {
    stop();
    const name = number ? 'Ролик №' + number : 'Сменный ролик';
    const files = [data.project, data.binary];
    if (!data.count || files.some(bytes => !bytes?.byteLength)) {
      retry('Не удалось подготовить оба файла. Повторите построение.');
      return;
    }
    downloads.forEach((link, index) => {
      link.download = name + (index ? '.stl' : '.3mf');
      link.href = URL.createObjectURL(new Blob([files[index]], {type: 'application/octet-stream'}));
    });
    el('stats').textContent = name + ' · ' + data.count.toLocaleString('ru-RU') + ' граней · 1 тело';
    el('result').hidden = false;
    message('Модель готова. Выберите формат для печати.');
  }

  function build() {
    // В заказе нет редактора. Применяем исходную маску, не перерисовывая текст и логотип.
    const mask = number ? orderMask : artwork?.mask;
    if (!mask || active) return;
    clear();
    action.disabled = action.hidden = true;
    el('cancel').hidden = false;
    status.classList.add('busy');
    message('Готовлю модель в браузере…');
    const unavailable = () => retry('Не удалось запустить генератор. Проверьте подключение и вход в кабинет владельца.');
    try {
      const job = active = new Worker('/cabinet/generator/worker.js');
      timer = setTimeout(() => {
        if (job === active) retry('Построение заняло больше двух минут. Повторите попытку на компьютере.');
      }, 120000);
      job.onerror = job.onmessageerror = () => {
        if (job === active) unavailable();
      };
      job.onmessage = ({data}) => {
        if (job !== active) return;
        if (data.stage) message(data.stage);
        else if (data.error) retry('Ошибка построения. ' + data.error);
        else finish(data);
      };
      job.postMessage(mask);
    } catch {
      unavailable();
    }
  }

  el('cancel').onclick = () => retry('Построение остановлено.', false);
  action.onclick = build;
  window.addEventListener('pagehide', clear);
  window.addEventListener('pageshow', event => {
    if (event.persisted) location.reload();
  });

  if (number) {
    el('zoom').onclick = () => el('large').showModal();
    el('libs').onclick = () => el('license').showModal();
    for (const btn of document.querySelectorAll('.close')) btn.onclick = () => btn.closest('dialog').close();
    orderMask = JSON.parse(el('order-mask').textContent);
    build();
  } else {
    // editor.js сбрасывает результат до каждой новой отрисовки.
    window.changed = clear;
    for (const id of ['image', 'readQr']) {
      el(id).addEventListener('change', () => {
        if (!el(id).files.length) return;
        clear();
        action.disabled = true;
      }, true);
    }
    ready.catch(() => {
      clear();
      action.disabled = true;
      message('Не удалось загрузить шрифт мастерской. Обновите страницу.', true);
    });
  }
})();
