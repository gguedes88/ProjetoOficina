from django.contrib.auth.decorators import login_required
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404, render

from .models import ItemCompra, Material, OrdemServico, Cliente

ENCERRADAS = [OrdemServico.Status.ENTREGUE, OrdemServico.Status.CANCELADA]


@login_required
def painel(request):
    ativas = OrdemServico.objects.select_related("cliente").exclude(status__in=ENCERRADAS)
    colunas = [
        (rotulo, ativas.filter(status=valor))
        for valor, rotulo in OrdemServico.Status.choices
        if valor not in ENCERRADAS
    ]
    baixo_estoque = Material.objects.filter(quantidade__lte=F("estoque_minimo"))
    return render(request, "workorder/painel.html", {
        "colunas": colunas,
        "baixo_estoque": baixo_estoque,
    })


@login_required
def lista_os(request):
    ordens = OrdemServico.objects.select_related("cliente")
    status = request.GET.get("status")
    busca = request.GET.get("q")
    if status:
        ordens = ordens.filter(status=status)
    if busca:
        ordens = ordens.filter(cliente__nome__icontains=busca)
    return render(request, "workorder/lista_os.html", {
        "ordens": ordens,
        "status_choices": OrdemServico.Status.choices,
    })


@login_required
def detalhe_os(request, pk):
    os_obj = get_object_or_404(OrdemServico.objects.select_related("cliente"), pk=pk)
    total_horas = os_obj.apontamentos.aggregate(t=Sum("horas"))["t"] or 0
    return render(request, "workorder/detalhe_os.html", {
        "os": os_obj,
        "total_horas": total_horas,
    })


@login_required
def lista_compras(request):
    itens = (ItemCompra.objects
             .select_related("os", "os__cliente")
             .exclude(status=ItemCompra.Status.RECEBIDO))
    status = request.GET.get("status")
    return render(request, "workorder/lista_compras.html", {"itens": itens,"status_choices": ItemCompra.Status.choices,})

@login_required
def lista_clientes(request):
    clientes = (Cliente.objects.all())
    busca = request.GET.get("q")
    if busca:
        clientes = clientes.filter(nome__icontains=busca)
    return render(request, "workorder/lista_clientes.html", {"clientes":clientes})
