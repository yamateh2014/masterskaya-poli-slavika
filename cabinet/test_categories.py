from io import StringIO

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import Client, TestCase

from .models import Category, Photo, Product


class Categories(TestCase):
    url = "/cabinet/categories/"
    catalog = "/cabinet/catalog/"

    @classmethod
    def setUpTestData(cls):
        cls.editor = User.objects.create_user(username="каталог")
        cls.editor.groups.add(Group.objects.create(name="Редакторы товаров"))
        cls.owner = User.objects.create_user(username="владелец", is_staff=True)
        cls.customer = User.objects.create_user(username="покупатель")
        cls.item = Product.objects.create(name="Шар", slug="ball", price=1299, cat_id="home", thumb="ball.webp")
        cls.other = Product.objects.create(name="Гуси", slug="geese", price=799, cat_id="home", visible=False)

    def setUp(self):
        self.client.force_login(self.editor)
        self.guest = Client()

    def test_permissions(self):
        self.assertEqual(self.guest.get(self.url).status_code, 302)
        self.assertNotIn("manage_categories", self.guest.get(self.catalog).json())
        self.client.force_login(self.customer)
        self.assertNotContains(self.client.get("/cabinet/"), self.url)
        for path in ["", "?choices=1", "home/", "home/change/"]:
            self.assertEqual(self.client.post(self.url + path, {"title": "Скрытый"}).status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        for user in (self.editor, self.owner):
            self.client.force_login(user)
            self.assertContains(self.client.get("/cabinet/"), self.url)
            self.assertEqual(self.client.get(self.catalog).json()["manage_categories"], self.url)
            self.assertEqual(self.client.get(self.url + "home/change/").status_code, 405)
            strict = Client(enforce_csrf_checks=True)
            strict.force_login(user)
            self.assertEqual(strict.post(self.url, {"title": "Проверка"}).status_code, 403)

    def test_create_move_edit(self):
        data = {"title": "  Новогодние   подарки ", "emoji": "🎁", "visible": "on"}
        self.assertEqual(self.client.post(self.url, data).status_code, 302)
        new = Category.objects.get(title="Новогодние подарки")
        edit = self.url + new.pk + "/"
        self.assertEqual(Category.objects.last(), new)
        self.assertContains(self.client.get("/cabinet/products/new/"), "🎁 Новогодние подарки")
        self.assertNotContains(self.guest.get(self.catalog), new.pk)
        moved = f"{self.item.pk}:0,{self.other.pk}:0"
        self.assertEqual(self.client.post(edit, {**data, "title": "Зима", "revision": 1, "move": moved}).status_code, 302)
        result = self.guest.get(self.catalog).json()
        self.assertEqual(result["categories"], [{"title": "Зима", "emoji": "🎁", "id": new.pk}])
        self.assertEqual([p["id"] for p in result["products"]], ["ball"])
        self.assertEqual(result["products"][0]["price"], "1 299")
        self.assertEqual(Product.objects.filter(cat=new, revision=1).count(), 2)
        self.assertContains(self.client.post(edit, {**data, "revision": 1}), "Раздел уже меняли")
        self.assertContains(self.client.post(self.url, {**data, "move": moved}), "Список товаров изменился")
        self.assertFalse(Category.objects.filter(title="Новогодние подарки").exists())
        self.assertContains(self.client.post(f"/cabinet/products/{self.item.pk}/", {
            "name": "Шар", "cat": "home", "price": "1200", "visible": "on", "revision": 0,
        }), "Карточку уже меняли")

    def test_hidden_and_empty(self):
        photo = Photo.objects.create(product=self.item, image=b"full", small=b"mini")
        url = self.url + "home/"
        buy = "/cabinet/buy/ball/"
        self.assertEqual(self.guest.get(photo.thumb).status_code, 200)
        self.assertEqual(self.client.post(url, {"title": "Дом", "revision": 0}).status_code, 302)
        self.assertEqual(self.guest.get(self.catalog).json()["products"], [])
        self.assertEqual(self.guest.get(photo.thumb).status_code, 404)
        self.assertEqual(self.client.get(photo.thumb).status_code, 200)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(buy, {}).status_code, 404)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(url, {"title": "Дом", "revision": 1, "visible": "on"}).status_code, 302)
        self.assertEqual(self.guest.get(photo.thumb).status_code, 200)
        self.assertEqual(self.client.get(buy).status_code, 200)
        Product.objects.filter(pk=self.item.pk).update(cat_id="pizza")
        delete = {"action": "delete", "revision": 2}
        self.assertContains(self.client.post(url + "change/", delete, follow=True), "Сначала перенесите")
        Product.objects.filter(pk=self.other.pk).update(cat_id="pizza")
        self.client.post(url + "change/", delete)
        self.assertFalse(Category.objects.filter(pk="home").exists())
        self.assertEqual(Product.objects.count(), 2)
        self.assertTrue(Photo.objects.filter(pk=photo.pk).exists())

    def test_rename_reorder_import(self):
        call_command("import_catalog", stdout=StringIO())
        self.client.post(self.url + "cafe/", {"title": "Угощения", "emoji": "🍜", "visible": "on", "revision": 0})
        change = self.url + "cafe/change/"
        self.client.post(change, {"action": "up", "revision": 1})
        call_command("import_catalog", stdout=StringIO())
        cats = self.guest.get(self.catalog).json()["categories"]
        self.assertEqual(len(cats), 6)
        self.assertEqual(cats[0], {"id": "cafe", "title": "Угощения", "emoji": "🍜"})
        self.client.post(change, {"action": "down", "revision": 1})
        self.assertEqual(self.guest.get(self.catalog).json()["categories"][0]["id"], "home")

    def test_bad_values(self):
        for data in [{"title": "   "}, {"title": " дЛЯ  ДОмА "}, {"title": "<b>Дом</b>"},
                     {"title": "Новый", "emoji": "<img>"}, {"title": "А" * 49}]:
            self.assertContains(self.client.post(self.url, data), "errorlist")
        self.assertEqual(Category.objects.count(), 6)
        self.assertContains(self.client.post("/cabinet/products/new/", {
            "name": "Фигурка", "price": 100, "cat": "nonexistent",
        }), "errorlist")
        self.assertEqual(Product.objects.count(), 2)
