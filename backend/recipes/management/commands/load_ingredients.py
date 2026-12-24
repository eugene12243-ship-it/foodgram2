import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from recipes.models import Ingredient

DEFAULT_PATH = Path(settings.BASE_DIR) / 'data' / 'ingredients.json'


class Command(BaseCommand):
    help = 'Загружает ингредиенты из JSON-файла (повторный запуск безопасен).'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?', default=str(DEFAULT_PATH))

    def handle(self, *args, **options):
        try:
            with open(options['path'], encoding='utf-8') as file:
                data = json.load(file)
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f'Не удалось прочитать файл: {error}')
        created = Ingredient.objects.bulk_create(
            (Ingredient(**item) for item in data),
            ignore_conflicts=True,
        )
        self.stdout.write(self.style.SUCCESS(
            f'Обработано ингредиентов: {len(created)}, '
            f'всего в базе: {Ingredient.objects.count()}.'
        ))
