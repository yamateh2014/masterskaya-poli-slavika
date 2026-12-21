#!/bin/bash
set -eu
cd /opt/polislava
name=makershop3d.ru
if [ -e /var/lib/polislava-domain.done ]; then
    exit 0
fi
for host in "$name" "www.$name"; do
    for ns in 1.1.1.1 8.8.8.8; do
        if [ "$(dig +time=3 +tries=1 +short @"$ns" "$host" A)" != "5.35.125.210" ]; then
            echo "Ждём адрес $host на $ns"
            exit 0
        fi
    done
    if ! getent ahostsv4 "$host" | grep -q '^5\.35\.125\.210 '; then
        echo "Ждём обновления локального DNS для $host"
        exit 0
    fi
done
# При сбое ACME не повторять запросы чаще двух раз в час.
if [ -f /var/lib/polislava-domain.attempt ] && find /var/lib/polislava-domain.attempt -mmin -30 | grep -q .; then exit 0; fi
touch /var/lib/polislava-domain.attempt
bash deploy/domain.sh "$name"
curl -fsS -o /dev/null "https://$name/roller/"
curl -fsS -o /dev/null "https://www.$name/"
touch /var/lib/polislava-domain.done
systemctl disable --now polislava-domain.timer
