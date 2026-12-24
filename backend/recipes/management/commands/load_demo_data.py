from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image, ImageDraw

from recipes.models import Ingredient, Recipe, RecipeIngredient, Tag

User = get_user_model()

DEMO_PASSWORD = 'Foodgram-demo-2026'

USERS = (
    {
        'email': 'ivan@foodgram.ru', 'username': 'ivan_petrov',
        'first_name': 'Иван', 'last_name': 'Петров',
    },
    {
        'email': 'maria@foodgram.ru', 'username': 'maria_smirnova',
        'first_name': 'Мария', 'last_name': 'Смирнова',
    },
)

RECIPES = (
    {
        'name': 'Сырники со сметаной',
        'text': 'Смешайте творог, яйцо, муку и сахар. Сформируйте сырники '
                'и обжарьте на сливочном масле до золотистой корочки. '
                'Подавайте со сметаной.',
        'cooking_time': 25,
        'tags': ('breakfast', 'dessert'),
        'ingredients': (
            ('творог', 400), ('яйца куриные', 1), ('мука пшеничная', 60),
            ('сахар', 30), ('сметана', 100),
        ),
        'color': (244, 190, 120),
    },
    {
        'name': 'Борщ',
        'text': 'Сварите бульон из говядины. Добавьте картофель, капусту, '
                'обжаренные свёклу, морковь и лук. Варите до готовности, '
                'в конце добавьте чеснок и зелень.',
        'cooking_time': 120,
        'tags': ('lunch',),
        'ingredients': (
            ('говядина', 500), ('свекла', 300), ('капуста белокочанная', 300),
            ('картофель', 400), ('морковь', 150), ('лук репчатый', 100),
        ),
        'color': (170, 40, 60),
    },
    {
        'name': 'Паста с курицей и сливками',
        'text': 'Отварите пасту. Обжарьте курицу с чесноком, влейте сливки, '
                'добавьте тёртый сыр и смешайте с пастой.',
        'cooking_time': 30,
        'tags': ('dinner', 'lunch'),
        'ingredients': (
            ('спагетти', 250), ('куриное филе', 300), ('сливки', 200),
            ('сыр пармезан', 50), ('чеснок', 2),
        ),
        'color': (235, 215, 160),
    },
)


def make_image(color, title):
    image = Image.new('RGB', (800, 600), color)
    draw = ImageDraw.Draw(image)
    for offset in range(0, 600, 40):
        shade = tuple(max(channel - offset // 10, 0) for channel in color)
        draw.rectangle((0, offset, 800, offset + 40), fill=shade)
    draw.text((40, 540), title, fill=(255, 255, 255))
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    return ContentFile(buffer.getvalue(), name='demo.png')


def find_ingredient(name):
    return (
        Ingredient.objects.filter(name__iexact=name).first()
        or Ingredient.objects.filter(name__istartswith=name).first()
        or Ingredient.objects.first()
    )


class Command(BaseCommand):
    help = ('Создаёт демо-пользователей и по рецепту от каждого пользователя, '
            'включая администраторов (повторный запуск безопасен).')

    @transaction.atomic
    def handle(self, *args, **options):
        for data in USERS:
            user, created = User.objects.get_or_create(
                email=data['email'], defaults=data
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
        authors = [
            user for user in User.objects.order_by('id')
            if not user.recipes.exists()
        ]
        for index, author in enumerate(authors):
            data = RECIPES[index % len(RECIPES)]
            recipe = Recipe.objects.create(
                author=author,
                name=data['name'],
                text=data['text'],
                cooking_time=data['cooking_time'],
                image=make_image(data['color'], data['name']),
            )
            recipe.tags.set(Tag.objects.filter(slug__in=data['tags']))
            ingredients = {}
            for name, amount in data['ingredients']:
                ingredient = find_ingredient(name)
                if ingredient:
                    ingredients[ingredient.pk] = RecipeIngredient(
                        recipe=recipe, ingredient=ingredient, amount=amount
                    )
            RecipeIngredient.objects.bulk_create(ingredients.values())
            self.stdout.write(f'Рецепт «{recipe.name}» для {author}.')
        self.stdout.write(self.style.SUCCESS(
            f'Готово. Пароль демо-пользователей: {DEMO_PASSWORD}'
        ))
