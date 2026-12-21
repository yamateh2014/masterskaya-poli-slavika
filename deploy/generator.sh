#!/bin/bash
# Закрытая сборка хранится в отдельном Git на VPS. Запускать от root.
set -euo pipefail
umask 027
origin=/opt/polislava-generator.git
work=/opt/polislava-generator
test -d "$origin"
if [ ! -d "$work/.git" ]; then
    mkdir -m 750 "$work"
    git init -b main "$work"
    git -C "$work" remote add origin "$origin"
fi
cd "$work"
test "$(git remote get-url origin)" = "$origin"
git pull --ff-only origin main
chmod 700 .git
chgrp polislava . worker.js LICENSES.txt
chmod 750 .
chmod 640 worker.js LICENSES.txt
for asset in worker.js LICENSES.txt; do
    test -s "$asset"
    runuser -u polislava -- test -r "$asset"
done
git log -1 --oneline
