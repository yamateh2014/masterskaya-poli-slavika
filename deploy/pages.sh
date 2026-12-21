#!/bin/bash
# GitHub Pages обслуживает только старые ссылки. Каталог и заказы живут на VPS.
set -eu
cd "$(dirname "$0")/.."
dest=${1:?Укажите папку для страниц перехода}
mkdir -p "$dest/roller" "$dest/cabinet" "$dest/img"
cp deploy/pages/index.html "$dest/index.html"
cp deploy/pages/index.html "$dest/404.html"
for section in roller cabinet; do
    sed -e "s|https://makershop3d.ru/\"|https://makershop3d.ru/$section/\"|g" deploy/pages/index.html > "$dest/$section/index.html"
done
cp dist/img/avatar.png "$dest/img/"
# Старые HTML-страницы могут оставаться в кеше некоторое время.
cp deploy/pages/workshop.js "$dest/"
