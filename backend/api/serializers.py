from django.db import transaction
from djoser.serializers import UserCreateSerializer as BaseUserCreateSerializer
from djoser.serializers import UserSerializer as BaseUserSerializer
from rest_framework import serializers

from recipes.models import (MIN_AMOUNT, MIN_COOKING_TIME, Ingredient, Recipe,
                            RecipeIngredient, Tag)
from users.models import User

from .fields import Base64ImageField

SMALL_INT_MAX = 32767


class UserCreateSerializer(BaseUserCreateSerializer):

    class Meta(BaseUserCreateSerializer.Meta):
        model = User
        fields = (
            'email', 'id', 'username', 'first_name', 'last_name', 'password',
        )


class UserSerializer(BaseUserSerializer):
    is_subscribed = serializers.SerializerMethodField()
    avatar = serializers.ImageField(read_only=True)

    class Meta(BaseUserSerializer.Meta):
        model = User
        fields = (
            'email', 'id', 'username', 'first_name', 'last_name',
            'is_subscribed', 'avatar',
        )

    def get_is_subscribed(self, author):
        request = self.context.get('request')
        return bool(
            request
            and request.user.is_authenticated
            and request.user.subscriptions.filter(author=author).exists()
        )


class AvatarSerializer(serializers.ModelSerializer):
    avatar = Base64ImageField(required=True, allow_null=False)

    class Meta:
        model = User
        fields = ('avatar',)


class RecipeShortSerializer(serializers.ModelSerializer):

    class Meta:
        model = Recipe
        fields = ('id', 'name', 'image', 'cooking_time')
        read_only_fields = fields


class UserWithRecipesSerializer(UserSerializer):
    recipes = serializers.SerializerMethodField()
    recipes_count = serializers.IntegerField(
        source='recipes.count', read_only=True
    )

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ('recipes', 'recipes_count')

    def get_recipes(self, author):
        recipes = author.recipes.all()
        request = self.context.get('request')
        try:
            limit = int(request.query_params.get('recipes_limit'))
        except (AttributeError, TypeError, ValueError):
            limit = None
        if limit is not None and limit >= 0:
            recipes = recipes[:limit]
        return RecipeShortSerializer(
            recipes, many=True, context=self.context
        ).data


class TagSerializer(serializers.ModelSerializer):

    class Meta:
        model = Tag
        fields = ('id', 'name', 'slug')


class IngredientSerializer(serializers.ModelSerializer):

    class Meta:
        model = Ingredient
        fields = ('id', 'name', 'measurement_unit')


class RecipeIngredientReadSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='ingredient.id', read_only=True)
    name = serializers.CharField(source='ingredient.name', read_only=True)
    measurement_unit = serializers.CharField(
        source='ingredient.measurement_unit', read_only=True
    )

    class Meta:
        model = RecipeIngredient
        fields = ('id', 'name', 'measurement_unit', 'amount')


class RecipeReadSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    author = UserSerializer(read_only=True)
    ingredients = RecipeIngredientReadSerializer(
        source='recipe_ingredients', many=True, read_only=True
    )
    is_favorited = serializers.SerializerMethodField()
    is_in_shopping_cart = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = (
            'id', 'tags', 'author', 'ingredients', 'is_favorited',
            'is_in_shopping_cart', 'name', 'image', 'text', 'cooking_time',
        )
        read_only_fields = fields

    def _user_has(self, recipe, related_name):
        request = self.context.get('request')
        return bool(
            request
            and request.user.is_authenticated
            and getattr(recipe, related_name)
            .filter(user=request.user).exists()
        )

    def get_is_favorited(self, recipe):
        if hasattr(recipe, 'is_favorited'):
            return recipe.is_favorited
        return self._user_has(recipe, 'favorites')

    def get_is_in_shopping_cart(self, recipe):
        if hasattr(recipe, 'is_in_shopping_cart'):
            return recipe.is_in_shopping_cart
        return self._user_has(recipe, 'shopping_cart')


class RecipeIngredientWriteSerializer(serializers.Serializer):
    id = serializers.PrimaryKeyRelatedField(queryset=Ingredient.objects.all())
    amount = serializers.IntegerField(
        min_value=MIN_AMOUNT, max_value=SMALL_INT_MAX
    )


class RecipeWriteSerializer(serializers.ModelSerializer):
    ingredients = RecipeIngredientWriteSerializer(many=True)
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(), many=True
    )
    image = Base64ImageField()
    cooking_time = serializers.IntegerField(
        min_value=MIN_COOKING_TIME, max_value=SMALL_INT_MAX
    )

    class Meta:
        model = Recipe
        fields = (
            'id', 'ingredients', 'tags', 'image', 'name', 'text',
            'cooking_time',
        )

    def validate(self, attrs):
        errors = {}
        for field in ('ingredients', 'tags'):
            if field not in attrs:
                errors[field] = ['Обязательное поле.']
        if errors:
            raise serializers.ValidationError(errors)

        ingredient_ids = [item['id'].pk for item in attrs['ingredients']]
        if not ingredient_ids:
            errors['ingredients'] = ['Нужен хотя бы один ингредиент.']
        elif len(ingredient_ids) != len(set(ingredient_ids)):
            errors['ingredients'] = ['Ингредиенты не должны повторяться.']

        tag_ids = [tag.pk for tag in attrs['tags']]
        if not tag_ids:
            errors['tags'] = ['Нужен хотя бы один тег.']
        elif len(tag_ids) != len(set(tag_ids)):
            errors['tags'] = ['Теги не должны повторяться.']

        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    @staticmethod
    def _save_ingredients(recipe, ingredients):
        RecipeIngredient.objects.bulk_create(
            RecipeIngredient(
                recipe=recipe,
                ingredient=item['id'],
                amount=item['amount'],
            )
            for item in ingredients
        )

    @transaction.atomic
    def create(self, validated_data):
        ingredients = validated_data.pop('ingredients')
        tags = validated_data.pop('tags')
        recipe = super().create(validated_data)
        recipe.tags.set(tags)
        self._save_ingredients(recipe, ingredients)
        return recipe

    @transaction.atomic
    def update(self, recipe, validated_data):
        ingredients = validated_data.pop('ingredients')
        tags = validated_data.pop('tags')
        recipe.tags.set(tags)
        recipe.recipe_ingredients.all().delete()
        self._save_ingredients(recipe, ingredients)
        return super().update(recipe, validated_data)

    def to_representation(self, recipe):
        return RecipeReadSerializer(recipe, context=self.context).data
