from django.contrib import messages
from django.db import transaction
from django.db.models import Count, F, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .carrito import Carrito
from .forms import CheckoutForm, ComprobanteForm
from .models import (
    Categoria, ConfiguracionTienda, ConsultaWhatsApp, ItemPedido, Marca, Pedido, Producto, Talla,
)


def _productos_visibles():
    return (
        Producto.objects.filter(activo=True)
        .select_related("marca", "categoria")
        .prefetch_related(Prefetch("tallas", queryset=Talla.objects.order_by("numero")))
    )


def _numeros(valores):
    return [int(v) for v in valores if v.isdigit()]


def _filtrar(productos, g, genero=None):
    """Aplica los filtros del menú lateral y de los botones de categoría."""
    if genero in (Producto.VARON, Producto.MUJER):
        productos = productos.filter(genero__in=[genero, Producto.UNISEX])
    if g.get("categoria", "").isdigit():
        productos = productos.filter(categoria_id=g["categoria"])
    if marcas := _numeros(g.getlist("marca")):
        productos = productos.filter(marca_id__in=marcas)
    if tallas := _numeros(g.getlist("talla")):
        productos = productos.filter(tallas__numero__in=tallas, tallas__stock__gt=0)
    if g.get("min", "").isdigit():
        productos = productos.filter(precio__gte=g["min"])
    if g.get("max", "").isdigit():
        productos = productos.filter(precio__lte=g["max"])
    if q := g.get("q", "").strip():
        productos = productos.filter(
            Q(nombre__icontains=q) | Q(marca__nombre__icontains=q)
            | Q(color__icontains=q) | Q(categoria__nombre__icontains=q)
        )
    orden = {"menor": "precio", "mayor": "-precio"}.get(g.get("orden"), "-creado")
    return productos.order_by(orden).distinct()


def _menu_lateral(g):
    return {
        "categorias": Categoria.objects.filter(productos__activo=True).distinct(),
        "marcas": Marca.objects.filter(productos__activo=True).distinct(),
        "tallas": (
            Talla.objects.filter(stock__gt=0, producto__activo=True)
            .values_list("numero", flat=True).distinct().order_by("numero")
        ),
        "filtros": g,
        "marcas_elegidas": g.getlist("marca"),
        "tallas_elegidas": g.getlist("talla"),
    }


def inicio(request):
    destacados = _productos_visibles().filter(destacado=True)[:8]
    if not destacados:
        destacados = _productos_visibles()[:8]
    return render(request, "tienda/inicio.html", {
        "productos": destacados,
        # Primero las marcas con logo; solo las que tienen zapatos visibles.
        "marcas_logos": sorted(
            Marca.objects.filter(productos__activo=True).distinct(), key=lambda m: (not m.logo, m.nombre)),
        **_menu_lateral(request.GET),
    })


TITULOS = {
    "varon": ("Hombres", "Calzado brasileño para hombre"),
    "mujer": ("Mujeres", "Calzado brasileño para mujer"),
    "novedades": ("Novedades", "Lo último que llegó a la tienda"),
    "ofertas": ("Ofertas", "Zapatos con descuento"),
}


def catalogo(request, genero=None, novedades=False, ofertas=False):
    g = request.GET
    genero = genero or g.get("genero")
    productos = _filtrar(_productos_visibles(), g, genero)
    if novedades:
        nuevos = productos.filter(etiqueta="nuevo")
        productos = nuevos if nuevos.exists() else productos.order_by("-creado")[:12]
    if ofertas:
        productos = productos.filter(Q(precio_antes__gt=F("precio")) | Q(etiqueta="oferta"))
    clave = "ofertas" if ofertas else "novedades" if novedades else genero
    antetitulo, titulo = TITULOS.get(clave, ("Catálogo digital", "Todos nuestros zapatos"))
    return render(request, "tienda/catalogo.html", {
        "productos": productos,
        "genero": genero,
        "seccion": clave or "catalogo",
        "antetitulo": antetitulo,
        "titulo": titulo,
        **_menu_lateral(g),
    })


def marcas(request):
    return render(request, "tienda/marcas.html", {
        "marcas": Marca.objects.annotate(
            modelos=Count("productos", filter=Q(productos__activo=True))),
    })


def contacto(request):
    return render(request, "tienda/contacto.html")


def whatsapp(request):
    """Guarda la consulta y lleva al cliente al chat de WhatsApp con el mensaje listo."""
    g = request.GET
    producto = None
    if g.get("producto", "").isdigit():
        producto = Producto.objects.filter(pk=g["producto"], activo=True).first()
    talla = int(g["talla"]) if g.get("talla", "").isdigit() and producto else None
    consulta = ConsultaWhatsApp.objects.create(producto=producto, talla=talla)
    return redirect(ConfiguracionTienda.actual().enlace_whatsapp(consulta.texto()))


def producto(request, slug):
    p = get_object_or_404(_productos_visibles(), slug=slug)
    relacionados = (
        _productos_visibles().filter(genero=p.genero).exclude(pk=p.pk)[:4]
    )
    return render(request, "tienda/producto.html", {"p": p, "relacionados": relacionados})


@require_POST
def carrito_agregar(request, producto_id):
    p = get_object_or_404(Producto, pk=producto_id, activo=True)
    try:
        talla = int(request.POST.get("talla", ""))
    except ValueError:
        messages.error(request, "Elige tu talla antes de agregar al carrito.")
        return redirect(p)
    if Carrito(request).agregar(p.id, talla) == 0:
        messages.error(request, f"Ya no queda la talla {talla} de este modelo.")
        return redirect(p)
    messages.success(request, f"Agregado al carrito: {p} talla {talla}.")
    if request.POST.get("comprar"):
        return redirect("tienda:carrito")
    return redirect(p)


def carrito(request):
    c = Carrito(request)
    return render(request, "tienda/carrito.html", {"items": c.items(), "total": c.total()})


@require_POST
def carrito_cambiar(request, clave):
    c = Carrito(request)
    if request.POST.get("accion") == "quitar":
        c.quitar(clave)
    else:
        try:
            c.cambiar(clave, int(request.POST.get("cantidad", 1)))
        except ValueError:
            pass
    return redirect("tienda:carrito")


def checkout(request):
    c = Carrito(request)
    items = c.items()
    if not items:
        messages.info(request, "Tu carrito está vacío. Elige un modelo para empezar.")
        return redirect("tienda:catalogo")

    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            pedido = _crear_pedido(form, items)
        except ValueError as e:
            messages.error(request, str(e))
            return redirect("tienda:carrito")
        c.vaciar()
        request.session.setdefault("mis_pedidos", []).append(pedido.codigo)
        request.session.modified = True
        return redirect(pedido)

    return render(request, "tienda/checkout.html", {
        "form": form, "items": items, "total": c.total(),
    })


@transaction.atomic
def _crear_pedido(form, items):
    pedido = form.save(commit=False)
    pedido.total = sum(i["subtotal"] for i in items)
    pedido.save()
    for i in items:
        talla = (
            Talla.objects.select_for_update()
            .filter(producto=i["producto"], numero=i["talla"]).first()
        )
        if not talla or talla.stock < i["cantidad"]:
            raise ValueError(
                f"Ya no alcanza el stock de {i['producto']} talla {i['talla']}. "
                "Revisa tu carrito."
            )
        talla.stock -= i["cantidad"]
        talla.save(update_fields=["stock"])
        ItemPedido.objects.create(
            pedido=pedido, producto=i["producto"], descripcion=str(i["producto"]),
            talla=i["talla"], cantidad=i["cantidad"], precio=i["producto"].precio,
        )
    return pedido


def pedido(request, codigo):
    pedido = get_object_or_404(Pedido.objects.prefetch_related("items"), codigo=codigo)
    form = ComprobanteForm(request.POST or None, request.FILES or None, instance=pedido)
    if request.method == "POST" and form.is_valid():
        pedido = form.save(commit=False)
        if pedido.estado == "nuevo":
            pedido.estado = "verificar"
        pedido.save()
        messages.success(request, "Recibimos tu comprobante. Te confirmaremos por WhatsApp.")
        return redirect(pedido)
    config = ConfiguracionTienda.actual()
    return render(request, "tienda/pedido.html", {
        "pedido": pedido,
        "form": form,
        "whatsapp_pedido": config.enlace_whatsapp(pedido.texto_whatsapp()),
    })
