from django.core.management.base import BaseCommand
from django.db import transaction
from cabinet.products import catalog
from django.db.models import Max
from cabinet.models import Category, Product


class Command(BaseCommand):
    help = "Добавить недостающие товары из витрины с сохранением всех правок"

    @transaction.atomic
    def handle(self, **options):
        sections = {c["id"]: c for c in catalog["categories"]}
        existing = set(Product.objects.values_list("slug", flat=True))
        for item in catalog["products"]:
            if item["id"] in existing:
                continue
            section = sections[item["cat"]]
            Category.objects.get_or_create(pk=item["cat"], defaults={
                "title": section["title"], "emoji": section.get("emoji", ""),
                "position": lambda: (Category.objects.aggregate(last=Max("position"))["last"] or 0) + 1,
            })
            a,*b = map(int,item["price"].replace(" ","").split("/"))
            data = {k:item.get(k,"") for k in ("name","note","thumb","photo","model")}
            Product.objects.get_or_create(slug=item["id"],defaults={**data,"cat_id":item["cat"],"price":a,"large":b[0] if b else None})
        self.stdout.write(f"Товаров в базе: {Product.objects.count()}")
