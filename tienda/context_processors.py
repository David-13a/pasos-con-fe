from django.urls import reverse

from .carrito import Carrito
from .models import ConfiguracionTienda


def tienda(request):
    config = ConfiguracionTienda.actual()
    return {
        "config": config,
        "carrito_cantidad": len(Carrito(request)),
        "whatsapp_hola": reverse("tienda:whatsapp"),
    }


def panel(request):
    """Contadores del panel /admin/: pedidos por atender y consultas de WhatsApp recientes."""
    if not request.path.startswith("/admin/") or not getattr(request, "user", None) \
            or not request.user.is_staff:
        return {}
    from datetime import timedelta

    from django.utils import timezone

    from .models import ConsultaWhatsApp, Pedido

    pedidos = Pedido.objects.filter(estado__in=["nuevo", "verificar"]).count()
    consultas = ConsultaWhatsApp.objects.filter(
        creado__gte=timezone.now() - timedelta(days=7)).count()
    return {"panel_pedidos": pedidos, "panel_consultas": consultas, "panel_avisos": pedidos}
