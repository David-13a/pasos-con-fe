from django.contrib import admin, messages
from django.db import transaction
from django.db.models import F, Q, Sum
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from .models import (
    Categoria, ConfiguracionTienda, ConsultaWhatsApp, ItemPedido, Marca, Pedido, Producto, Talla,
)


@admin.register(ConfiguracionTienda)
class ConfiguracionAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Contacto", {"fields": ["whatsapp", "direccion", "horario"]}),
        ("Portada de la web", {"fields": ["aviso_superior", "portada_titulo", "portada_bajada",
                                         "portada_foto", "catalogo_pdf"]}),
        ("Pagos", {"fields": ["qr_pago", "instrucciones_pago"]}),
    ]

    def has_add_permission(self, request):
        return not ConfiguracionTienda.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Marca)
class MarcaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "tiene_logo"]
    search_fields = ["nombre"]

    @admin.display(description="Logo", boolean=True)
    def tiene_logo(self, obj):
        return bool(obj.logo)


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "orden"]
    list_editable = ["orden"]


class TallaInline(admin.TabularInline):
    model = Talla
    extra = 6


class EnOfertaFilter(admin.SimpleListFilter):
    title = "oferta"
    parameter_name = "oferta"

    def lookups(self, request, model_admin):
        return [("si", "En oferta"), ("no", "Sin descuento")]

    def queryset(self, request, queryset):
        con_descuento = Q(precio_antes__gt=F("precio"))
        if self.value() == "si":
            return queryset.filter(con_descuento)
        if self.value() == "no":
            return queryset.exclude(con_descuento)
        return queryset


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ["miniatura", "nombre_completo", "marca", "precio", "stock", "estado", "acciones"]
    list_display_links = ["miniatura", "nombre_completo"]
    list_editable = ["precio"]
    list_filter = ["genero", "categoria", "marca", "activo", EnOfertaFilter, "etiqueta", "destacado"]
    list_per_page = 25
    search_fields = ["codigo", "nombre", "marca__nombre", "color"]
    actions = ["mostrar_en_web", "ocultar_de_web", "poner_en_inicio", "quitar_de_inicio",
               "quitar_descuento"]
    fieldsets = [
        (None, {"fields": ["codigo", "nombre", "marca", "categoria", "genero", "color", "imagen",
                           "descripcion"]}),
        ("Precio", {
            "fields": [("precio", "precio_antes", "precio_usd")],
            "description": "Para poner un zapato en <strong>Ofertas</strong>: escribe en «Precio antes» "
                           "el precio normal y en «Precio» el precio con descuento.",
        }),
        ("Cómo se ve en la web", {"fields": [("etiqueta", "sello"), ("destacado", "activo")]}),
    ]
    inlines = [TallaInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("marca").annotate(
            _stock=Sum("tallas__stock"))

    @admin.display(description="Foto")
    def miniatura(self, obj):
        if obj.imagen:
            return format_html('<img class="foto-mini" src="{}" alt="">', obj.imagen.url)
        return mark_safe('<span class="foto-mini foto-mini--vacia">Sin foto</span>')

    @admin.display(description="Nombre", ordering="nombre")
    def nombre_completo(self, obj):
        detalle = " · ".join(x for x in [obj.color, obj.codigo] if x)
        return format_html('<span class="nombre">{}</span><small>{}</small>', obj.nombre, detalle)

    @admin.display(description="Stock", ordering="_stock")
    def stock(self, obj):
        n = obj._stock or 0
        return format_html('<span class="sin-corte">{} {}</span>', n, "unidad" if n == 1 else "unidades")

    @admin.display(description="Estado")
    def estado(self, obj):
        if not obj.activo:
            return mark_safe('<span class="pastilla pastilla--oculto">Oculto</span>')
        if not obj._stock:
            return mark_safe('<span class="pastilla pastilla--agotado">Agotado</span>')
        if obj.en_oferta:
            return format_html('<span class="pastilla pastilla--oferta">Oferta -{}%</span>', obj.descuento)
        return mark_safe('<span class="pastilla pastilla--activo">Activo</span>')

    @admin.display(description="Acciones")
    def acciones(self, obj):
        editar = reverse("admin:tienda_producto_change", args=[obj.pk])
        borrar = reverse("admin:tienda_producto_delete", args=[obj.pk])
        return format_html(
            '<span class="acciones-fila">'
            '<a class="accion accion--editar" href="{}" title="Editar" aria-label="Editar {}">'
            '<svg><use href="#p-lapiz"/></svg></a>'
            '<a class="accion accion--borrar" href="{}" title="Borrar" aria-label="Borrar {}">'
            '<svg><use href="#p-basura"/></svg></a></span>',
            editar, obj, borrar, obj)

    @admin.action(description="Mostrar en la web")
    def mostrar_en_web(self, request, queryset):
        sin_precio = queryset.filter(precio__lte=0).count()
        n = queryset.filter(precio__gt=0).update(activo=True)
        self.message_user(request, f"{n} zapato(s) ahora se ven en la web.", messages.SUCCESS)
        if sin_precio:
            self.message_user(request, f"{sin_precio} no se mostraron porque no tienen precio.",
                              messages.WARNING)

    @admin.action(description="Ocultar de la web")
    def ocultar_de_web(self, request, queryset):
        n = queryset.update(activo=False)
        self.message_user(request, f"{n} zapato(s) ocultos.", messages.SUCCESS)

    @admin.action(description="Quitar descuento (vuelve al precio normal)")
    def quitar_descuento(self, request, queryset):
        n = queryset.filter(precio_antes__gt=F("precio")).update(precio=F("precio_antes"), precio_antes=None)
        queryset.update(precio_antes=None)
        self.message_user(request, f"{n} zapato(s) volvieron a su precio normal.", messages.SUCCESS)

    @admin.action(description="Poner en la página de inicio")
    def poner_en_inicio(self, request, queryset):
        queryset.update(destacado=True)

    @admin.action(description="Quitar de la página de inicio")
    def quitar_de_inicio(self, request, queryset):
        queryset.update(destacado=False)


class ItemInline(admin.TabularInline):
    model = ItemPedido
    extra = 0
    readonly_fields = ["descripcion", "talla", "cantidad", "precio"]
    exclude = ["producto"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ["codigo", "creado", "nombre", "telefono", "total", "metodo_pago",
                    "entrega", "estado"]
    list_filter = ["estado", "metodo_pago", "entrega"]
    search_fields = ["codigo", "nombre", "telefono"]
    readonly_fields = ["codigo", "total", "creado", "ver_comprobante"]
    inlines = [ItemInline]
    actions = ["marcar_pagado", "marcar_entregado", "cancelar"]

    @admin.display(description="Comprobante")
    def ver_comprobante(self, obj):
        if obj.comprobante:
            return format_html('<a href="{0}" target="_blank"><img src="{0}" style="max-height:320px"></a>',
                               obj.comprobante.url)
        return "Aún no subió comprobante"

    @admin.action(description="Marcar como pagado")
    def marcar_pagado(self, request, queryset):
        queryset.exclude(estado="cancelado").update(estado="pagado")

    @admin.action(description="Marcar como entregado")
    def marcar_entregado(self, request, queryset):
        queryset.exclude(estado="cancelado").update(estado="entregado")

    @admin.action(description="Cancelar y devolver el stock")
    @transaction.atomic
    def cancelar(self, request, queryset):
        n = 0
        for pedido in queryset.exclude(estado="cancelado"):
            for item in pedido.items.all():
                if item.producto_id:
                    talla, _ = Talla.objects.get_or_create(
                        producto_id=item.producto_id, numero=item.talla)
                    talla.stock += item.cantidad
                    talla.save(update_fields=["stock"])
            pedido.estado = "cancelado"
            pedido.save(update_fields=["estado"])
            n += 1
        self.message_user(request, f"{n} pedido(s) cancelado(s); el stock volvió al inventario.",
                          messages.SUCCESS)


@admin.register(ConsultaWhatsApp)
class ConsultaWhatsAppAdmin(admin.ModelAdmin):
    """Solo lectura: se llena sola cuando un cliente toca «Pedir por WhatsApp»."""

    list_display = ["creado", "producto", "talla"]
    list_filter = ["creado", "producto__marca"]
    date_hierarchy = "creado"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
