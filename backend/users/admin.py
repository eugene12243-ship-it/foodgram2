from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from django.db.models import Count

from .models import Subscription, User

admin.site.unregister(Group)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        'id', 'username', 'email', 'first_name', 'last_name',
        'recipes_count', 'subscribers_count', 'is_staff', 'is_active',
    )
    search_fields = ('email', 'username')
    list_filter = ('is_staff', 'is_active')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Аватар', {'fields': ('avatar',)}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': (
                'email', 'username', 'first_name', 'last_name',
                'password1', 'password2',
            ),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _recipes_count=Count('recipes', distinct=True),
            _subscribers_count=Count('subscribers', distinct=True),
        )

    @admin.display(description='Рецептов', ordering='_recipes_count')
    def recipes_count(self, user):
        return user._recipes_count

    @admin.display(description='Подписчиков', ordering='_subscribers_count')
    def subscribers_count(self, user):
        return user._subscribers_count


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'author')
    search_fields = ('user__username', 'author__username')
    autocomplete_fields = ('user', 'author')
