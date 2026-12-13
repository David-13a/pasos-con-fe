"""Crea UNA sola vez el administrador «acceso_temporal» para recuperar el ingreso al panel.

Las migraciones se ejecutan una sola vez por base: si se borra este usuario
desde el panel, no vuelve a aparecer. En el código solo va la contraseña
cifrada (no la contraseña real). BORRARLO apenas exista otro administrador.
"""
from django.conf import settings
from django.db import migrations

USUARIO = "acceso_temporal"
CLAVE_CIFRADA = (
    "pbkdf2_sha256$1500000$jn8jRYNrQKIDMWvRHFdiAL$7pVDPaIdXZYCIU6rYl+X4NinrU+V+RQyow+vNxmQb2U="
)


def crear(apps, schema_editor):
    app, modelo = settings.AUTH_USER_MODEL.split(".")
    Usuario = apps.get_model(app, modelo)
    if not Usuario.objects.filter(username=USUARIO).exists():
        Usuario.objects.create(
            username=USUARIO,
            password=CLAVE_CIFRADA,
            first_name="Acceso",
            last_name="temporal (borrar)",
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("tienda", "0005_precio_antes"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
