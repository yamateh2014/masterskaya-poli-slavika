from getpass import getpass
import sys
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Создать отдельный аккаунт владельца без прав суперпользователя"

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--editor", action="store_true")

    def handle(self, username, **options):
        if User.objects.filter(username__iexact=username).exists():
            raise CommandError("Имя уже занято. Права и пароль не изменены.")
        password = getpass("Пароль: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip()
        if len(password)<18:
            raise CommandError("Нужно минимум 18 символов.")
        user = User.objects.create_user(username=username, password=password, is_staff=not options["editor"])
        if options["editor"]:
            from django.contrib.auth.models import Group
            user.groups.add(Group.objects.get_or_create(name="Редакторы товаров")[0])
        self.stdout.write("Создан аккаунт мастерской")
