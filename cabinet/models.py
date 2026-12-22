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
    unit_price = models.PositiveIntegerField(null=True,blank=True)

    @property
    def total(self):
        return self.unit_price*self.count if self.unit_price else None

    class Meta:
        ordering = ["-id"]
        constraints = [models.UniqueConstraint(fields=["owner", "token"], name="one_order_per_submit")]

class Category(models.Model):
    id = models.SlugField(primary_key=True, max_length=32)
    title = models.CharField("Название", max_length=48)
    emoji = models.CharField("Значок", max_length=16, blank=True)
    position = models.PositiveIntegerField()
    visible = models.BooleanField("Показывать на витрине", default=True)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        label = f"{self.emoji} {self.title}".strip()
        return label if self.visible else f"{label} (скрыт)"


class Product(models.Model):
    slug = models.SlugField(unique=True, max_length=70)
    name = models.CharField("Название",max_length=85)
    cat = models.ForeignKey(Category, verbose_name="Раздел", db_column="cat",
                            related_name="products", on_delete=models.PROTECT)
    price = models.PositiveIntegerField("Цена, ₽")
    large = models.PositiveIntegerField("Цена размера L, ₽",null=True,blank=True)
    note = models.CharField("Описание",max_length=550,blank=True)
    visible = models.BooleanField("Показывать на витрине",default=True)
    revision = models.PositiveIntegerField(default=0)
    model = models.CharField(max_length=180,blank=True)
    thumb = models.CharField(max_length=180,blank=True)
    photo = models.CharField(max_length=180,blank=True)

    @property
    def prices(self):
        return " / ".join(f"{n:,}".replace(","," ") for n in (self.price,self.large) if n)


class Photo(models.Model):
    product = models.ForeignKey(Product,on_delete=models.CASCADE,related_name="gallery")
    cover = models.BooleanField(default=False)
    image = models.BinaryField()
    small = models.BinaryField()

    class Meta:
        ordering = ["-cover","id"]

    @property
    def url(self):
        return f"/cabinet/photos/{self.pk}/full.webp"

    @property
    def thumb(self):
        return f"/cabinet/photos/{self.pk}/thumb.webp"
