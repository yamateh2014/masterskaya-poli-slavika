import base64
import json
import uuid
import secrets
from django.contrib.auth.models import User
from django.test import TestCase, Client
from .models import Order
from .layout import N,W,H


class Orders(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.first = User.objects.create_user(username="первый")
        cls.second = User.objects.create_user(username="второй")
        cls.staff = User.objects.create_user(username="мастер",is_staff=True)

    def setUp(self):
        self.client.force_login(self.first)
        bits = bytearray(N)
        bits[500:530]=bytes([255])*30
        art = dict(version=1,width=W,height=H,mask=base64.b64encode(bits).decode(),
                   line1="Мёд", left="heart", right="none", color="#963a2a", caps=True)
        self.data = dict(token=uuid.uuid4(),count=3,contact="@example",note="<script>alert(1)</script>",
                         art=json.dumps(art),owner=self.second.pk,stage="done",is_staff=1)

    def test_isolation(self):
        n = self.client.post("/cabinet/order/",self.data).json()["id"]
        self.assertEqual(self.client.post("/cabinet/order/",self.data).json()["id"],n)
        self.assertEqual(Order.objects.count(),1)
        self.assertEqual(Order.objects.get().owner,self.first)
        self.assertEqual(Order.objects.get().stage,"new")
        base = f"/cabinet/{n}/"
        for user in [self.first,self.second]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(base+"file/").status_code,404)
            self.assertEqual(self.client.post(base+"update/",dict(stage="done")).status_code,404)
            board = self.client.get("/cabinet/")
            self.assertEqual("@example" in board.content.decode(),user == self.first)
            self.assertNotContains(board,"<script>")
            self.assertEqual(self.client.get(base+"preview.png").status_code,200 if user == self.first else 404)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get("/cabinet/"),"@example")
        data = self.client.get(base+"file/")
        self.assertNotContains(data,"@example")
        self.assertEqual(data.json()["line1"],"Мёд")
        self.assertEqual(self.client.post(base+"update/",dict(stage="done",message="Готово")).status_code,302)
        self.client.force_login(self.first)
        self.assertContains(self.client.get("/cabinet/"),"Готово")
        self.assertEqual(Order.objects.get().stage,"done")
        self.client.logout()
        self.assertEqual(self.client.post("/cabinet/order/",self.data).status_code,302)
        self.assertEqual(self.client.get(base+"file/").status_code,302)

    def test_bad(self):
        for data in (dict(art="{}"),dict(art='{"mask":"foo"}'),dict(count=-1),dict(count=1000),
                     dict(art=self.data["art"].replace("heart","svg")),dict(art=self.data["art"].replace("heart","qr"))):
            self.assertEqual(self.client.post("/cabinet/order/",{**self.data,**data}).status_code,400)
        self.assertFalse(Order.objects.exists())
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.first)
        self.assertEqual(c.post("/cabinet/order/",self.data).status_code,403)
        token = c.get("/cabinet/state/").json()["csrf"]
        self.assertEqual(c.post("/cabinet/order/",self.data, HTTP_X_CSRFTOKEN=token).status_code,200)
        for url in ("/roller.stl","/roller.3mf","/cabinet/1/wheel.stl","/cabinet/1/wheel.3mf"):
            self.assertEqual(c.get(url).status_code,404)

    def test_signup(self):
        self.client.logout()
        password=secrets.token_urlsafe(27)
        self.client.post("/cabinet/register/",dict(username="гость", password1=password,password2=password,is_staff="true"))
        self.assertFalse(User.objects.get(username="гость").is_staff)
        self.assertTrue(self.client.get("/cabinet/state/").json()["signed"])

class Catalog(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Group
        self.editor = User.objects.create_user(username="фото")
        self.editor.groups.add(Group.objects.create(name="Редакторы товаров"))
        self.customer = User.objects.create_user(username="гость")
        self.client.force_login(self.editor)

    def test_edit(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.conf import settings
        from .models import Product
        photo=(settings.BASE.parent/"dist/img/avatar.png").read_bytes()
        new="/cabinet/products/new/"
        data={"name":"Гусь","cat":"home","price":"799","visible":"on"}
        self.assertContains(self.client.post(new,{**data,"images":SimpleUploadedFile("bad.png",b"fake")}),"Не удалось")
        self.assertEqual(self.client.post(new,{**data,"images":SimpleUploadedFile("real.png",photo)}).status_code,302)
        item=Product.objects.get()
        edit=f"/cabinet/products/{item.id}/"
        catalog="/cabinet/catalog/"
        listed = self.client.get(catalog).json()["products"][0]
        self.assertEqual(listed["edit"],edit)
        picture=listed["photo"]
        self.assertEqual(self.client.get(picture)["Content-Type"],"image/webp")
        self.client.force_login(self.customer)
        self.assertNotIn("edit",self.client.get(catalog).json()["products"][0])
        self.assertEqual(self.client.post(edit,data).status_code,404)
        self.assertEqual(self.client.get(new).status_code,404)
        self.assertEqual(self.client.get("/cabinet/products/").status_code,404)
        self.client.post(f"/cabinet/buy/{item.slug}/",dict(token=uuid.uuid4(),revision="1",count=2,contact="@client",price=1))
        self.assertEqual(Order.objects.get().total,1598)
        self.client.force_login(self.editor)
        self.assertNotContains(self.client.get("/cabinet/"),"@client")
        self.assertEqual(self.client.get(f"/cabinet/{Order.objects.get().id}/file/").status_code,404)
        data.update(revision="1",price=899,visible="")
        self.assertEqual(self.client.post(edit,data).status_code,302)
        self.assertEqual(Order.objects.get().total,1598)
        self.assertEqual(len(self.client.get(catalog).json()["products"]),0)
        self.client.logout()
        self.assertEqual(self.client.get(picture).status_code,404)
