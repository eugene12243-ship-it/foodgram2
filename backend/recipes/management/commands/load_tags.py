from django.core.management.base import BaseCommand

from recipes.models import Tag

TAGS = (
    ('Завтрак', 'breakfast'),
    ('Обед', 'lunch'),
    ('Ужин', 'dinner'),
    ('Десерт', 'dessert'),
)


class Command(BaseCommand):
    help = 'Создаёт базовый набор тегов (повторный запуск безопасен).'

    def handle(self, *args, **options):
        for name, slug in TAGS:
            Tag.objects.get_or_create(slug=slug, defaults={'name': name})
        self.stdout.write(self.style.SUCCESS(
            f'Тегов в базе: {Tag.objects.count()}.'
        ))
