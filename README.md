![Foodgram workflow](https://github.com/eugene12243-ship-it/foodgram/actions/workflows/main.yml/badge.svg)

# Фудграм

«Фудграм» — сайт, на котором пользователи публикуют рецепты, добавляют чужие
рецепты в избранное и подписываются на авторов. Зарегистрированным
пользователям доступен «Список покупок»: он собирает ингредиенты выбранных
рецептов в один файл и суммирует одинаковые продукты.

Проект доступен по адресу: **https://eugene-foodgram.nomorepartiesspace.ru**
(также по IP: http://46.21.247.50)

- Спецификация API: https://eugene-foodgram.nomorepartiesspace.ru/api/docs/
- Админ-зона: https://eugene-foodgram.nomorepartiesspace.ru/admin/

## Технологии

- Python 3.11, Django 4.2, Django REST Framework, Djoser (токен-аутентификация)
- PostgreSQL 13
- Gunicorn, Nginx
- Docker, Docker Compose, Docker Hub
- GitHub Actions (CI/CD)
- React (готовый фронтенд)

## Возможности

- регистрация, вход по email и паролю, смена пароля, аватар;
- публикация, редактирование и удаление рецептов (картинка передаётся в base64);
- фильтрация рецептов по тегам (комбинация «или»), по автору, по избранному
  и по списку покупок; постраничная пагинация;
- избранное, подписки на авторов, список покупок с выгрузкой в `.txt`;
- короткая ссылка на рецепт (`/s/<код>/`), не меняется при редактировании;
- поиск ингредиентов: сначала по началу названия, затем по вхождению;
- админ-зона с поиском и фильтрами, счётчиком добавлений рецепта в избранное.

## Структура

```
backend/   Django-проект (приложения users, recipes, api)
frontend/  React-приложение
infra/     nginx.conf, Dockerfile шлюза, docker-compose.yml для локального запуска
docs/      спецификация API (ReDoc)
data/      список ингредиентов
docker-compose.production.yml  запуск на сервере из образов Docker Hub
```

## Локальный запуск в Docker

```bash
git clone git@github.com:eugene12243-ship-it/foodgram.git
cd foodgram
cp .env.example .env          # при необходимости поправьте значения
cd infra
docker compose up --build
```

Сайт откроется на http://localhost, документация — на http://localhost/api/docs/.
Миграции, сбор статики, загрузка ингредиентов и тегов выполняются
автоматически при старте контейнера `backend`.

Создать администратора и тестовые данные:

```bash
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py load_demo_data
```

## Локальный запуск без Docker (SQLite)

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
export USE_SQLITE=True DEBUG=True    # Windows PowerShell: $env:USE_SQLITE="True"; $env:DEBUG="True"
python manage.py migrate
python manage.py load_ingredients
python manage.py load_tags
python manage.py runserver
```

## Переменные окружения (`.env`)

| Переменная | Назначение |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | параметры БД |
| `DB_HOST`, `DB_PORT` | адрес БД (`db`, `5432`) |
| `SECRET_KEY` | секретный ключ Django |
| `DEBUG` | режим отладки (`False` на сервере) |
| `ALLOWED_HOSTS` | разрешённые хосты через запятую |
| `CSRF_TRUSTED_ORIGINS` | доверенные origin для админки, через запятую |
| `USE_SQLITE` | `True` — использовать SQLite вместо PostgreSQL |

## CI/CD

При пуше в ветку `main` GitHub Actions:
1. проверяет код flake8 и Django-проверками на PostgreSQL;
2. собирает и пушит образы `foodgram_backend`, `foodgram_frontend`,
   `foodgram_gateway` в Docker Hub;
3. деплоит проект на сервер и отправляет уведомление в Telegram.

Необходимые секреты репозитория: `DOCKER_USERNAME`, `DOCKER_PASSWORD`, `HOST`,
`USER`, `SSH_KEY`, `TELEGRAM_TO`, `TELEGRAM_TOKEN`.

## Примеры запросов к API

```
POST /api/users/                    регистрация
POST /api/auth/token/login/         получение токена
GET  /api/recipes/?tags=lunch&page=2
POST /api/recipes/{id}/favorite/
GET  /api/recipes/download_shopping_cart/
```

Полное описание — в спецификации `/api/docs/`.

## Автор

Евгений Соколов — [GitHub](https://github.com/eugene12243-ship-it)
