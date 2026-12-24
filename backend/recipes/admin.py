from django.contrib import admin
from django.db.models import Count

from .models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                     ShoppingCart, Tag)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'slug')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'measurement_unit')
    search_fields = ('name',)
    list_filter = ('measurement_unit',)


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 1
    min_num = 1
    validate_min = True
    autocomplete_fields = ('ingredient',)


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'name', 'author', 'cooking_time', 'favorites_count', 'pub_date',
    )
    search_fields = (
        'name', 'author__username', 'author__first_name',
        'author__last_name', 'author__email',
    )
    list_filter = ('tags',)
    filter_horizontal = ('tags',)
    readonly_fields = ('favorites_count', 'pub_date')
    autocomplete_fields = ('author',)
    inlines = (RecipeIngredientInline,)
    fields = (
        'name', 'author', 'image', 'text', 'tags', 'cooking_time',
        'favorites_count', 'pub_date',
    )

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related('author')
            .annotate(_favorites_count=Count('favorites'))
        )

    @admin.display(description='В избранном', ordering='_favorites_count')
    def favorites_count(self, recipe):
        if hasattr(recipe, '_favorites_count'):
            return recipe._favorites_count
        return recipe.favorites.count()


@admin.register(Favorite, ShoppingCart)
class UserRecipeAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'recipe')
    search_fields = ('user__username', 'recipe__name')
    autocomplete_fields = ('user', 'recipe')
