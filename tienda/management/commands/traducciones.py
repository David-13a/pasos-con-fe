"""Genera locale/es/LC_MESSAGES/django.mo con los textos del panel que Django trae sin traducir.

Uso:  python manage.py traducciones
(No hace falta instalar gettext: el archivo .mo se escribe directamente.)
"""
import struct
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

TEXTOS = {
    "- Select an option -": "-- Seleccionar --",
    "Run": "Ejecutar",
    "Filter by %(field_name)s": "Filtrar por %(field_name)s",
    "Pagination %(name)s entries": "Páginas de %(name)s",
    "Pagination %(name)s": "Páginas de %(name)s",
    "Search %(name)s": "Buscar %(name)s",
    "Logout": "Cerrar sesión",
    "0 of %(cnt)s selected": "0 de %(cnt)s seleccionados",
}


def escribir_mo(textos, destino):
    textos = {"": "Content-Type: text/plain; charset=UTF-8\n", **textos}
    claves = sorted(textos)
    ids = [k.encode() for k in claves]
    strs = [textos[k].encode() for k in claves]
    n = len(claves)
    inicio_ids = 7 * 4
    inicio_strs = inicio_ids + n * 8
    datos = inicio_strs + n * 8
    tabla_ids, tabla_strs, cuerpo = [], [], b""
    for b in ids:
        tabla_ids.append((len(b), datos + len(cuerpo)))
        cuerpo += b + b"\0"
    for b in strs:
        tabla_strs.append((len(b), datos + len(cuerpo)))
        cuerpo += b + b"\0"
    salida = struct.pack("<7I", 0x950412DE, 0, n, inicio_ids, inicio_strs, 0, 0)
    salida += b"".join(struct.pack("<2I", *t) for t in tabla_ids)
    salida += b"".join(struct.pack("<2I", *t) for t in tabla_strs)
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    Path(destino).write_bytes(salida + cuerpo)


class Command(BaseCommand):
    help = "Escribe las traducciones al español que le faltan al panel."

    def handle(self, *args, **opts):
        destino = Path(settings.BASE_DIR) / "locale" / "es" / "LC_MESSAGES" / "django.mo"
        escribir_mo(TEXTOS, destino)
        self.stdout.write(self.style.SUCCESS(f"Traducciones listas: {destino}"))
