#!/usr/bin/env bash
# Render ejecuta este archivo cada vez que publica una versión nueva.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py crear_esquema
python manage.py migrate --no-input
python manage.py preparar_servidor
