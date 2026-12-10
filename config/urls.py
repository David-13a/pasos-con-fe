from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = "Pasos con Fe · Administración"
admin.site.site_title = "Pasos con Fe"
admin.site.index_title = "Tienda"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("tienda.urls")),
    # Fotos de zapatos, logos, portada y QR (carpeta media/).
    # Sirve también en Render: para una tienda con muchas visitas conviene
    # moverlas a un servicio de imágenes, pero para empezar alcanza.
    re_path(
        r"^%s(?P<path>.*)$" % settings.MEDIA_URL.lstrip("/"),
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
]
