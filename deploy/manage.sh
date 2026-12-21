#!/bin/bash
set -eu
cd /opt/polislava
umask 077
set -a
source /etc/polislava.env
set +a
exec runuser -u polislava --preserve-environment -- .venv/bin/python -B manage.py "$@"
