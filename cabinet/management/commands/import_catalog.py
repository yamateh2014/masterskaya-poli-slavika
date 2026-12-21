from django.core.management.base import BaseCommand
from django.db import transaction
from cabinet.products import catalog
from cabinet.models import Product


class Command(BaseCommand):
    help = "Добавить недостающие товары из витрины с сохранением всех правок"

    @transaction.atomic
    def handle(self, **options):
        for item in catalog["products"]:
            a,*b = map(int,item["price"].replace(" ","").split("/"))
            data = {k:item.get(k,"") for k in ("name","note","cat","thumb","photo","model")}
            Product.objects.get_or_create(slug=item["id"],defaults={**data,"price":a,"large":b[0] if b else None})
        self.stdout.write(f"Товаров в базе: {Product.objects.count()}")
