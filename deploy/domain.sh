#!/bin/bash
set -eu
cd /opt/polislava
name=$1
[[ "$name" =~ ^[a-z0-9][a-z0-9-]*\.ru$ ]] || exit 1
resolve() {
    test "$(getent ahostsv4 "$1" | awk '{print $1}' | sort -u)" = '5.35.125.210'
}
resolve "$name" || { echo "DNS ещё не обновились"; exit 1; }
args=(-d "$name")
names=$name
if resolve "www.$name"; then
    names="$name www.$name"
    args+=(-d "www.$name")
fi
install -d /var/www/polislava
target=/etc/nginx/sites-enabled/polislava.conf
if [ ! -e "$target" ]; then
    printf 'server { listen 80; server_name %s; location ^~ /.well-known/acme-challenge/ { root /var/www/polislava; } location / { return 503; } }\n' "$names" > "$target"
    nginx -t && systemctl reload nginx
fi
certbot certonly --deploy-hook "systemctl reload nginx" --webroot -w /var/www/polislava -n --expand --keep-until-expiring --cert-name "$name" "${args[@]}"
sed -i "s/^PS_HOSTS=.*/PS_HOSTS=127.0.0.1,localhost,$name/" /etc/polislava.env
systemctl restart polislava
cp "$target" /etc/nginx/polislava.old
sed -e "s/MAIN_HOST/$name/g" -e "s/DOMAIN_NAMES/$names/g" deploy/site.conf > "$target"
if ! nginx -t; then
    cp /etc/nginx/polislava.old "$target"
    exit 1
fi
systemctl reload nginx
# После reload старые процессы Nginx ещё могут отдавать прежний сертификат.
for i in {1..12}; do
    if curl --resolve "$name:443:127.0.0.1" --max-time 5 -fsS -o /dev/null "https://$name/cabinet/enter/"; then
        exit 0
    fi
    sleep 1
done
echo "Не удалось проверить HTTPS после обновления Nginx" >&2
exit 1
