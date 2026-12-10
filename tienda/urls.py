from django.urls import path

from . import views

app_name = "tienda"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("catalogo/", views.catalogo, name="catalogo"),
    path("varon/", views.catalogo, {"genero": "varon"}, name="varon"),
    path("mujer/", views.catalogo, {"genero": "mujer"}, name="mujer"),
    path("novedades/", views.catalogo, {"novedades": True}, name="novedades"),
    path("ofertas/", views.catalogo, {"ofertas": True}, name="ofertas"),
    path("marcas/", views.marcas, name="marcas"),
    path("contacto/", views.contacto, name="contacto"),
    path("whatsapp/", views.whatsapp, name="whatsapp"),
    path("zapato/<slug:slug>/", views.producto, name="producto"),
    path("carrito/", views.carrito, name="carrito"),
    path("carrito/agregar/<int:producto_id>/", views.carrito_agregar, name="carrito_agregar"),
    path("carrito/cambiar/<str:clave>/", views.carrito_cambiar, name="carrito_cambiar"),
    path("pedido/", views.checkout, name="checkout"),
    path("pedido/<str:codigo>/", views.pedido, name="pedido"),
]
