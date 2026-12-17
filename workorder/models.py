from django.db import models, transaction
from django.conf import settings
from django.core.exceptions import ValidationError

# Create your models here.

class Cliente(models.Model):
    nome = models.CharField(max_length=100)
    documento = models.CharField("CPF/CNPJ", max_length=20, blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    endereco = models.CharField("endereço", max_length=255, blank=True)
    observacoes = models.TextField("observações", blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Material(models.Model):
    codigo = models.CharField("código", max_length=50, unique=True)
    nome = models.CharField(max_length=150)
    unidade = models.CharField(max_length=10, default="un")
    quantidade = models.DecimalField("em estoque", max_digits=10, decimal_places=2, default=0)
    estoque_minimo = models.DecimalField("estoque mínimo", max_digits=10, decimal_places=2, default=0)
    custo = models.DecimalField("custo unitário", max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["nome"]
        verbose_name_plural = "materiais"

    def __str__(self):
        return f"{self.codigo} - {self.nome}"


class OrdemServico(models.Model):
    class Status(models.TextChoices):
        ABERTA = "ABERTA", "Aberta"
        DIAGNOSTICO = "DIAGNOSTICO", "Em diagnóstico"
        AGUARDANDO_APROVACAO = "AGUARDANDO_APROVACAO", "Aguardando aprovação"
        APROVADA = "APROVADA", "Aprovada"
        AGUARDANDO_PECAS = "AGUARDANDO_PECAS", "Aguardando peças"
        EM_REPARO = "EM_REPARO", "Em reparo"
        CONCLUIDA = "CONCLUIDA", "Concluída"
        ENTREGUE = "ENTREGUE", "Entregue"
        CANCELADA = "CANCELADA", "Cancelada"

    # PROTECT: impede apagar um cliente que tenha OS
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="ordens")
    equipamento = models.CharField(max_length=150)
    marca = models.CharField(max_length=80, blank=True)
    modelo = models.CharField(max_length=80, blank=True)
    numero_serie = models.CharField("nº de série", max_length=80, blank=True)
    defeito_relatado = models.TextField()
    diagnostico = models.TextField("diagnóstico", blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ABERTA)
    data_abertura = models.DateTimeField(auto_now_add=True)
    data_conclusao = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-data_abertura"]
        verbose_name = "ordem de serviço"
        verbose_name_plural = "ordens de serviço"

    def __str__(self):
        return f"OS #{self.pk} - {self.equipamento} ({self.cliente})"


class ApontamentoHoras(models.Model):
    os = models.ForeignKey(OrdemServico, on_delete=models.CASCADE, related_name="apontamentos")
    data = models.DateField()
    horas = models.DecimalField(max_digits=5, decimal_places=2)
    descricao = models.CharField("descrição", max_length=255, blank=True)

    class Meta:
        verbose_name = "apontamento de horas"
        verbose_name_plural = "apontamentos de horas"


class ItemCompra(models.Model):
    class Status(models.TextChoices):
        A_COMPRAR = "A_COMPRAR", "A comprar"
        COMPRADO = "COMPRADO", "Comprado"
        RECEBIDO = "RECEBIDO", "Recebido"

    os = models.ForeignKey(OrdemServico, on_delete=models.CASCADE, related_name="itens_compra")
    componente = models.CharField(max_length=150)
    quantidade = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.A_COMPRAR)
    observacao = models.CharField("observação", max_length=255, blank=True)

    class Meta:
        verbose_name = "item de compra"
        verbose_name_plural = "itens de compra"


#class MaterialUtilizado(models.Model):
#    os = models.ForeignKey(OrdemServico, on_delete=models.CASCADE, related_name="materiais_utilizados")
#    material = models.ForeignKey(Material, on_delete=models.PROTECT)
#    quantidade = models.DecimalField(max_digits=10, decimal_places=2)
#
#    class Meta:
#        verbose_name = "material utilizado"
#        verbose_name_plural = "materiais utilizados"
class MaterialUtilizado(models.Model):
    os = models.ForeignKey(OrdemServico, on_delete=models.CASCADE, related_name="materiais_utilizados")
    material = models.ForeignKey(Material, on_delete=models.PROTECT)
    quantidade = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "material utilizado"
        verbose_name_plural = "materiais utilizados"

    def clean(self):
        """Validação amigável (aparece como erro no formulário, não como tela de erro)."""
        if not self.material_id or self.quantidade is None:
            return
        if self.quantidade <= 0:
            raise ValidationError("A quantidade deve ser maior que zero.")
        if self.pk:
            anterior = MaterialUtilizado.objects.get(pk=self.pk)
            if anterior.material_id != self.material_id:
                raise ValidationError(
                    "Não é possível trocar o material. Exclua a linha e lance outra."
                )
            delta = self.quantidade - anterior.quantidade
        else:
            delta = self.quantidade
        if delta > self.material.quantidade:
            raise ValidationError(
                f"Saldo insuficiente de {self.material.nome}: disponível {self.material.quantidade}."
            )

    def save(self, *args, **kwargs):
        with transaction.atomic():
            anterior = MaterialUtilizado.objects.filter(pk=self.pk).first() if self.pk else None
            delta = self.quantidade - (anterior.quantidade if anterior else 0)
            super().save(*args, **kwargs)
            if delta != 0:
                MovimentoEstoque.objects.create(
                    material=self.material,
                    tipo=MovimentoEstoque.Tipo.SAIDA if delta > 0 else MovimentoEstoque.Tipo.ENTRADA,
                    quantidade=abs(delta),
                    os=self.os,
                    observacao=f"OS #{self.os_id}" + (" (correção de lançamento)" if anterior else ""),
                )

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            MovimentoEstoque.objects.create(
                material=self.material,
                tipo=MovimentoEstoque.Tipo.ENTRADA,
                quantidade=self.quantidade,
                os=self.os,
                observacao=f"Estorno: lançamento removido da OS #{self.os_id}",
            )
            return super().delete(*args, **kwargs)

#class MovimentoEstoque(models.Model):
#    class Tipo(models.TextChoices):
#        ENTRADA = "ENTRADA", "Entrada"
#        SAIDA = "SAIDA", "Saída"
#        AJUSTE = "AJUSTE", "Ajuste"
#
#    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name="movimentos")
#    tipo = models.CharField(max_length=10, choices=Tipo.choices)
#    quantidade = models.DecimalField(max_digits=10, decimal_places=2)
#    os = models.ForeignKey(OrdemServico, on_delete=models.SET_NULL, null=True, blank=True)
#    data = models.DateTimeField(auto_now_add=True)
#    observacao = models.CharField("observação", max_length=255, blank=True)
#
#    class Meta:
#        ordering = ["-data"]
#        verbose_name = "movimento de estoque"
#        verbose_name_plural = "movimentos de estoque"
class MovimentoEstoque(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        SAIDA = "SAIDA", "Saída"
        AJUSTE = "AJUSTE", "Ajuste (use negativo para reduzir)"

    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name="movimentos")
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    quantidade = models.DecimalField(max_digits=10, decimal_places=2)
    os = models.ForeignKey("OrdemServico", on_delete=models.SET_NULL, null=True, blank=True)
    data = models.DateTimeField(auto_now_add=True)
    observacao = models.CharField("observação", max_length=255, blank=True)

    class Meta:
        ordering = ["-data"]
        verbose_name = "movimento de estoque"
        verbose_name_plural = "movimentos de estoque"

    def efeito(self):
        """Quanto este movimento soma (+) ou subtrai (-) do saldo."""
        if self.tipo == self.Tipo.SAIDA:
            return -self.quantidade
        return self.quantidade  # ENTRADA soma; AJUSTE já vem com sinal

    def clean(self):
        if self.pk:
            raise ValidationError("Movimentos de estoque não podem ser alterados.")
        if self.quantidade is None or not self.material_id:
            return
        if self.tipo != self.Tipo.AJUSTE and self.quantidade <= 0:
            raise ValidationError("A quantidade deve ser maior que zero.")
        if self.material.quantidade + self.efeito() < 0:
            raise ValidationError(
                f"Saldo insuficiente de {self.material.nome}: disponível {self.material.quantidade}."
            )

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("Movimentos de estoque não podem ser alterados.")
        with transaction.atomic():
            # select_for_update trava a linha do material durante a transação
            material = Material.objects.select_for_update().get(pk=self.material_id)
            novo_saldo = material.quantidade + self.efeito()
            if novo_saldo < 0:
                raise ValidationError(f"Saldo insuficiente de {material.nome}.")
            super().save(*args, **kwargs)
            material.quantidade = novo_saldo
            material.save(update_fields=["quantidade"])

class LogOS(models.Model):
    os = models.ForeignKey(OrdemServico, on_delete=models.CASCADE, related_name="logs")
    data_hora = models.DateTimeField(auto_now_add=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    descricao = models.TextField("o que foi realizado")

    class Meta:
        ordering = ["-data_hora"]
        verbose_name = "log da OS"
        verbose_name_plural = "logs da OS"