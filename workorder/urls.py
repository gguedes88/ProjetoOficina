from django.urls import path
from . import views

urlpatterns = [
    path("", views.painel, name="painel"),
    path("ordens/", views.lista_os, name="lista_os"),
    path("ordens/<int:pk>/", views.detalhe_os, name="detalhe_os"),
    path("compras/", views.lista_compras, name="lista_compras"),
    path("clientes/", views.lista_clientes, name="lista_clientes"),
]