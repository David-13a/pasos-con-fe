"""Las categorías pasan de una lista fija a una tabla que se edita en el panel."""
import django.db.models.deletion
from django.db import migrations, models

# tipo antiguo -> categoría nueva
EQUIVALENCIAS = {
    "vestir": "Mocasines & Formales",
    "casual": "Zapatillas / Casual",
    "deportivo": "Zapatillas / Casual",
    "botin": "Botas",
    "sandalia": "Sandalias",
}
ORDEN = ["Mocasines & Formales", "Zapatillas / Casual", "Botas", "Sandalias"]


def pasar_a_tabla(apps, schema_editor):
    Categoria = apps.get_model("tienda", "Categoria")
    Producto = apps.get_model("tienda", "Producto")
    for i, nombre in enumerate(ORDEN):
        Categoria.objects.get_or_create(nombre=nombre, defaults={"orden": i})
    for p in Producto.objects.all():
        nombre = EQUIVALENCIAS.get(p.categoria, "Zapatillas / Casual")
        p.categoria_nueva = Categoria.objects.get(nombre=nombre)
        p.save(update_fields=["categoria_nueva"])


class Migration(migrations.Migration):
    dependencies = [("tienda", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Categoria",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=60, unique=True)),
                ("orden", models.PositiveSmallIntegerField(default=0, help_text="Las de número más bajo salen primero.")),
            ],
            options={"ordering": ["orden", "nombre"], "verbose_name": "categoría", "verbose_name_plural": "categorías"},
        ),
        migrations.AddField(
            model_name="producto",
            name="categoria_nueva",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, to="tienda.categoria"),
        ),
        migrations.RunPython(pasar_a_tabla, migrations.RunPython.noop),
        migrations.RemoveField(model_name="producto", name="categoria"),
        migrations.RenameField(model_name="producto", old_name="categoria_nueva", new_name="categoria"),
        migrations.AlterField(
            model_name="producto",
            name="categoria",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="productos",
                                    to="tienda.categoria", verbose_name="Categoría"),
        ),
    ]
