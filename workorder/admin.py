from django.contrib import admin
from django.utils import timezone
from .models import (
    ApontamentoHoras, Cliente, ItemCompra, LogOS, Material,
    MaterialUtilizado, MovimentoEstoque, OrdemServico,
)

# Register your models here.

@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("nome", "telefone", "email", "documento")
    search_fields = ("nome", "telefone", "email", "documento")


#@admin.register(Material)
#class MaterialAdmin(admin.ModelAdmin):
#    list_display = ("codigo", "nome", "quantidade", "estoque_minimo", "custo")
#    search_fields = ("codigo", "nome")
@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome", "quantidade", "estoque_minimo", "custo")
    search_fields = ("codigo", "nome")
    readonly_fields = ("quantidade",)   # saldo só muda via movimento

class ApontamentoInline(admin.TabularInline):
    model = ApontamentoHoras
    extra = 1


class ItemCompraInline(admin.TabularInline):
    model = ItemCompra
    extra = 1


class MaterialUtilizadoInline(admin.TabularInline):
    model = MaterialUtilizado
    extra = 1


#class LogInline(admin.TabularInline):
#    model = LogOS
#    extra = 1
#    readonly_fields = ("data_hora", "usuario")
class LogInline(admin.TabularInline):
    model = LogOS
    extra = 1
    fields = ("data_hora", "usuario", "descricao")
    readonly_fields = ("data_hora", "usuario")

    # Logs existentes ficam somente leitura; só é possível adicionar novos
    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def registrar_log(os_obj, usuario, texto):
    LogOS.objects.create(os=os_obj, usuario=usuario, descricao=texto)

#@admin.register(OrdemServico)
#class OrdemServicoAdmin(admin.ModelAdmin):
#    list_display = ("id", "cliente", "equipamento", "status", "data_abertura")
#    list_filter = ("status",)
#    search_fields = ("id", "cliente__nome", "equipamento", "numero_serie")
#    autocomplete_fields = ("cliente",)
#    inlines = [ApontamentoInline, ItemCompraInline, MaterialUtilizadoInline, LogInline]
@admin.register(OrdemServico)
class OrdemServicoAdmin(admin.ModelAdmin):
    list_display = ("id", "cliente", "equipamento", "status", "data_abertura")
    list_filter = ("status",)
    search_fields = ("id", "cliente__nome", "equipamento", "numero_serie")
    autocomplete_fields = ("cliente",)
    readonly_fields = ("data_abertura", "data_conclusao")
    inlines = [ApontamentoInline, ItemCompraInline, MaterialUtilizadoInline, LogInline]

    def has_delete_permission(self, request, obj=None):
        return False  # cancele a OS em vez de apagar

    def save_model(self, request, obj, form, change):
        status_mudou = "status" in form.changed_data
        if status_mudou and obj.status == OrdemServico.Status.CONCLUIDA and not obj.data_conclusao:
            obj.data_conclusao = timezone.now()
        super().save_model(request, obj, form, change)

        if not change:
            registrar_log(obj, request.user, "OS aberta.")
        elif status_mudou:
            antigo = OrdemServico.Status(form.initial["status"]).label
            registrar_log(
                obj, request.user,
                f"Status alterado de '{antigo}' para '{obj.get_status_display()}'.",
            )

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)

        for obj in formset.deleted_objects:
            obj.delete()
            registrar_log(form.instance, request.user,
                          f"Removido lançamento de {obj._meta.verbose_name}.")

        for obj in instances:
            novo = obj.pk is None
            if isinstance(obj, LogOS):
                obj.usuario = request.user
            obj.save()
            if not novo:
                continue
            if isinstance(obj, ApontamentoHoras):
                registrar_log(obj.os, request.user, f"Lançadas {obj.horas} h. {obj.descricao}".strip())
            elif isinstance(obj, MaterialUtilizado):
                registrar_log(obj.os, request.user,
                              f"Material utilizado: {obj.quantidade} x {obj.material.nome}.")
            elif isinstance(obj, ItemCompra):
                registrar_log(obj.os, request.user,
                              f"Item adicionado à lista de compra: {obj.quantidade} x {obj.componente}.")
        formset.save_m2m()

#admin.site.register(MovimentoEstoque)
@admin.register(MovimentoEstoque)
class MovimentoEstoqueAdmin(admin.ModelAdmin):
    list_display = ("data", "material", "tipo", "quantidade", "os", "observacao")
    list_filter = ("tipo",)
    search_fields = ("material__nome", "material__codigo")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False