#!/bin/bash
set -eu
cd /opt/polislava
install -m 644 deploy/polislava-domain.{service,timer} /etc/systemd/system/
install -m 644 deploy/preview.conf /etc/nginx/sites-enabled/polislava-preview.conf
if [ ! -e /etc/nginx/sites-enabled/polislava.conf ]; then
    install -d /var/www/polislava
    printf '%s\n' 'server { listen 80; server_name makershop3d.ru www.makershop3d.ru; location ^~ /.well-known/acme-challenge/ { root /var/www/polislava; } location / { return 503; } }' > /etc/nginx/sites-enabled/polislava.conf
fi
nginx -t
systemctl reload nginx
systemctl daemon-reload
if [ ! -e /var/lib/polislava-domain.done ]; then
    systemctl enable --now polislava-domain.timer
fi
curl -fsS -o /dev/null http://127.0.0.1:8796/roller/
