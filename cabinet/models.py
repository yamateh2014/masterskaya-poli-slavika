from django.db import models
from django.conf import settings
from django.core.validators import MinLengthValidator


class Order(models.Model):
    class Stage(models.TextChoices):
        NEW = "new", "Новый"
        CONFIRM = "confirm", "На согласовании"
        PRINTING = "printing", "В работе"
        READY = "ready", "Готов"
        SHIPPED = "shipped", "Отправлен"
        DONE = "done", "Выполнен"
        CANCEL = "cancel", "Отменён"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    stage = models.CharField(max_length=16, choices=Stage.choices, default=Stage.NEW)
    message = models.CharField(max_length=450, blank=True)
    contact = models.CharField(max_length=150, validators=[MinLengthValidator(3)])
    count = models.PositiveSmallIntegerField()
    note = models.CharField(max_length=600, blank=True)
    title = models.CharField(max_length=128)
    layout = models.JSONField()
    token = models.UUIDField()

    class Meta:
        ordering = ["-id"]
        constraints = [models.UniqueConstraint(fields=["owner", "token"], name="one_order_per_submit")]
