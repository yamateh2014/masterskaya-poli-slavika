#!/bin/bash
set -eu
cd /opt/polislava
if ! /usr/bin/python3 -c 'import ensurepip' 2>/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y --no-install-recommends python3-venv
fi
id polislava >/dev/null 2>&1 || useradd --system -d /var/lib/polislava -s /usr/sbin/nologin polislava
install -d -m 700 -o polislava -g polislava /var/lib/polislava
if [ ! -s /etc/polislava.env ]; then
    (umask 077; python3 -c 'import secrets;print("PS_SECRET="+secrets.token_urlsafe(68))' > /etc/polislava.env
    echo 'PS_HOSTS=127.0.0.1,localhost' >> /etc/polislava.env)
fi
test -x .venv/bin/pip || python3 -m venv .venv
.venv/bin/pip --disable-pip-version-check install -q -r cabinet/requirements.txt
install -m 644 deploy/polislava.service /etc/systemd/system/
install -m 755 deploy/manage.sh /usr/local/sbin/ps-cabinet
ps-cabinet migrate --noinput
ps-cabinet import_catalog
ps-cabinet check
systemctl daemon-reload
systemctl enable polislava
systemctl restart polislava
for i in {1..15}; do
    if curl --silent --fail -o /dev/null http://127.0.0.1:8795/cabinet/enter/; then
        echo 'Кабинет запущен'
        exit 0
    fi
    sleep 1
done
exit 1
