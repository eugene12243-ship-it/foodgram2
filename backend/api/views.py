from django.db.models import Case, Exists, IntegerField, OuterRef, Sum, When
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone
from djoser.views import UserViewSet as DjoserUserViewSet
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response

from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingCart, Tag)
from users.models import Subscription, User

from .filters import RecipeFilter
from .permissions import IsAuthorOrReadOnly
from .serializers import (AvatarSerializer, IngredientSerializer,
                          RecipeReadSerializer, RecipeShortSerializer,
                          RecipeWriteSerializer, TagSerializer,
                          UserWithRecipesSerializer)


class UserViewSet(DjoserUserViewSet):
    """Пользователи, аватар и подписки."""

    queryset = User.objects.all()

    @action(('get',), detail=False, permission_classes=(IsAuthenticated,))
    def me(self, request, *args, **kwargs):
        return super().me(request, *args, **kwargs)

    @action(
        ('put',),
        detail=False,
        url_path='me/avatar',
        permission_classes=(IsAuthenticated,),
    )
    def avatar(self, request):
        serializer = AvatarSerializer(
            request.user,
            data=request.data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @avatar.mapping.delete
    def delete_avatar(self, request):
        request.user.avatar.delete(save=True)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        ('get',),
        detail=False,
        permission_classes=(IsAuthenticated,),
    )
    def subscriptions(self, request):
        authors = User.objects.filter(subscribers__user=request.user)
        page = self.paginate_queryset(authors)
        serializer = UserWithRecipesSerializer(
            page, many=True, context=self.get_serializer_context()
        )
        return self.get_paginated_response(serializer.data)

    @action(
        ('post',),
        detail=True,
        permission_classes=(IsAuthenticated,),
    )
    def subscribe(self, request, id=None):
        author = get_object_or_404(User, pk=id)
        if author == request.user:
            raise ValidationError(
                {'errors': 'Нельзя подписаться на самого себя.'}
            )
        _, created = Subscription.objects.get_or_create(
            user=request.user, author=author
        )
        if not created:
            raise ValidationError(
                {'errors': f'Вы уже подписаны на {author.username}.'}
            )
        return Response(
            UserWithRecipesSerializer(
                author, context=self.get_serializer_context()
            ).data,
            status=status.HTTP_201_CREATED,
        )

    @subscribe.mapping.delete
    def unsubscribe(self, request, id=None):
        author = get_object_or_404(User, pk=id)
        deleted, _ = Subscription.objects.filter(
            user=request.user, author=author
        ).delete()
        if not deleted:
            raise ValidationError(
                {'errors': f'Вы не подписаны на {author.username}.'}
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = (AllowAny,)
    pagination_class = None


class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    """Ингредиенты с поиском: сначала совпадения с начала названия,
    затем — по вхождению в любом месте."""

    serializer_class = IngredientSerializer
    permission_classes = (AllowAny,)
    pagination_class = None

    def get_queryset(self):
        queryset = Ingredient.objects.all()
        name = self.request.query_params.get('name')
        if not name:
            return queryset
        return (
            queryset.filter(name__icontains=name)
            .annotate(
                match_rank=Case(
                    When(name__istartswith=name, then=0),
                    default=1,
                    output_field=IntegerField(),
                )
            )
            .order_by('match_rank', 'name')
        )


class RecipeViewSet(viewsets.ModelViewSet):
    """Рецепты, избранное, список покупок и короткие ссылки."""

    permission_classes = (IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly)
    filterset_class = RecipeFilter
    http_method_names = ('get', 'post', 'patch', 'delete', 'head', 'options')

    def get_queryset(self):
        queryset = Recipe.objects.select_related('author').prefetch_related(
            'tags', 'recipe_ingredients__ingredient'
        )
        user = self.request.user
        if user.is_authenticated:
            queryset = queryset.annotate(
                is_favorited=Exists(
                    Favorite.objects.filter(user=user, recipe=OuterRef('pk'))
                ),
                is_in_shopping_cart=Exists(
                    ShoppingCart.objects.filter(
                        user=user, recipe=OuterRef('pk')
                    )
                ),
            )
        return queryset

    def get_serializer_class(self):
        if self.action in ('create', 'partial_update'):
            return RecipeWriteSerializer
        return RecipeReadSerializer

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(('get',), detail=True, url_path='get-link',
            permission_classes=(AllowAny,))
    def get_link(self, request, pk=None):
        recipe = get_object_or_404(Recipe, pk=pk)
        path = reverse('short-link', args=(format(recipe.pk, 'x'),))
        return Response({'short-link': request.build_absolute_uri(path)})

    def _add_to_list(self, model, request, pk):
        recipe = get_object_or_404(Recipe, pk=pk)
        _, created = model.objects.get_or_create(
            user=request.user, recipe=recipe
        )
        if not created:
            raise ValidationError({
                'errors': f'Рецепт «{recipe.name}» уже добавлен '
                          f'в «{model._meta.verbose_name}».'
            })
        return Response(
            RecipeShortSerializer(
                recipe, context=self.get_serializer_context()
            ).data,
            status=status.HTTP_201_CREATED,
        )

    def _remove_from_list(self, model, request, pk):
        recipe = get_object_or_404(Recipe, pk=pk)
        deleted, _ = model.objects.filter(
            user=request.user, recipe=recipe
        ).delete()
        if not deleted:
            raise ValidationError({
                'errors': f'Рецепта «{recipe.name}» нет '
                          f'в «{model._meta.verbose_name}».'
            })
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(('post',), detail=True, permission_classes=(IsAuthenticated,))
    def favorite(self, request, pk=None):
        return self._add_to_list(Favorite, request, pk)

    @favorite.mapping.delete
    def remove_favorite(self, request, pk=None):
        return self._remove_from_list(Favorite, request, pk)

    @action(('post',), detail=True, permission_classes=(IsAuthenticated,))
    def shopping_cart(self, request, pk=None):
        return self._add_to_list(ShoppingCart, request, pk)

    @shopping_cart.mapping.delete
    def remove_shopping_cart(self, request, pk=None):
        return self._remove_from_list(ShoppingCart, request, pk)

    @action(('get',), detail=False, permission_classes=(IsAuthenticated,))
    def download_shopping_cart(self, request):
        user = request.user
        ingredients = (
            RecipeIngredient.objects
            .filter(recipe__shopping_cart__user=user)
            .values('ingredient__name', 'ingredient__measurement_unit')
            .annotate(total=Sum('amount'))
            .order_by('ingredient__name')
        )
        recipes = Recipe.objects.filter(
            shopping_cart__user=user
        ).select_related('author').order_by('name')
        content = '\n'.join((
            f'Список покупок для {user.get_full_name() or user.username}',
            f'Составлен: {timezone.localtime():%d.%m.%Y %H:%M}',
            '',
            'Продукты:',
            *(
                f'{number}. {item["ingredient__name"].capitalize()} '
                f'({item["ingredient__measurement_unit"]}) — {item["total"]}'
                for number, item in enumerate(ingredients, start=1)
            ),
            '',
            'Для рецептов:',
            *(
                f'- {recipe.name} (автор: {recipe.author.username})'
                for recipe in recipes
            ),
            '',
        ))
        response = HttpResponse(
            content, content_type='text/plain; charset=utf-8'
        )
        response['Content-Disposition'] = (
            'attachment; filename="shopping_list.txt"'
        )
        return response
