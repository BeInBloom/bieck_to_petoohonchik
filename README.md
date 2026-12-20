# Pets Board

Доска объявлений на Litestar, PostgreSQL и SvelteKit. Для локальной работы нужны
Python 3.13, uv, Bun 1.3.11 или новее, Node.js 22.13+ и GNU Make. Для базы
данных используется PostgreSQL 16 или новее.

## Установка

Из корня репозитория установите зависимости и браузер для Playwright.

```sh
(cd apps/api && uv sync --locked)
bun install --frozen-lockfile
(cd apps/web && bun x playwright install chromium)
```

## Локальная база

Из корня репозитория запустите PostgreSQL 16+, задайте строку подключения и
примените миграции:

```sh
make infra-up
export APP_DATABASE_URL=postgresql+psycopg://pets:pets@127.0.0.1:5432/pets
(cd apps/api && uv run alembic upgrade head)
```

Переменную `APP_DATABASE_URL` нужно передать и при запуске API, например через
окружение терминала или `apps/api/.env`. Для просмотра логов инфраструктуры
используйте `make infra-logs`, для остановки — `make infra-down`.

Это pre-release миграция: существующие данные автоматически не переносятся.

## Запуск

В двух терминалах из корня выполните `make api-dev` и `make web-dev`.
Проверьте [состояние API](http://127.0.0.1:8000/health/db) и откройте
[главную страницу](http://localhost:5173/). На ней можно войти и выйти.
Для новой базы сначала создайте тестового пользователя через API.

```sh
curl -X POST http://127.0.0.1:8000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","display_name":"Анна","password":"local-demo-only"}'
```

Сервер SvelteKit использует приватную переменную `API_BASE_URL` из окружения
или `apps/web/.env`. По умолчанию это `http://127.0.0.1:8000`. Для локального
HTTP в API по умолчанию задано `APP_SESSION_COOKIE_SECURE=false`. При работе
через HTTPS задайте `APP_SESSION_COOKIE_SECURE=true` в окружении API или
`apps/api/.env`. При деактивации пользователя API отзывает действующие
сессии. После повторной активации потребуется войти заново.

`make infra-up` также запускает Mailpit: SMTP доступен на `127.0.0.1:1025`, а
принятые письма — на [http://127.0.0.1:8025](http://127.0.0.1:8025). Настройки
API по умолчанию отправляют письма восстановления пароля только в этот локальный
SMTP без TLS. Ссылка восстановления строится из `APP_FRONTEND_URL` и пути
`/reset-password`; полный URL можно переопределить через `APP_PASSWORD_RESET_URL`.
Для внешнего SMTP явно задайте `APP_SMTP_*` в окружении или `apps/api/.env`.
Изображения объявлений сохраняются под `APP_MEDIA_ROOT` (по умолчанию
`apps/api/var/media` при запуске через Make). Все доступные переменные перечислены
в `apps/api/.env.example`.

## Проверки

Запустите `make verify` из корня. Команда проверяет стиль и типы API, запускает
pytest, обновляет контракт, проверяет типы и стиль фронтенда, запускает Vitest,
сборку и Playwright.
Для E2E нужны свободные порты 18100, 4173 и 4174. Второй сервер предпросмотра
проверяет поведение страницы при недоступном API.

Тесты API и E2E требуют запущенный PostgreSQL и создают временные базы данных.
Перед их запуском выполните `make infra-up`. Подключение для администрирования
временных баз задаётся через `TEST_DATABASE_ADMIN_URL`; локальное значение по
умолчанию — `postgresql+psycopg://pets:pets@127.0.0.1:5432/postgres`. При другом
расположении PostgreSQL задайте собственное значение этой переменной.

| Команда | Назначение |
| --- | --- |
| `make api-lint` | Проверка форматирования и правил Ruff |
| `make api-typecheck` | Проверка типов API и скриптов через Pyright |
| `make api-test` | Тесты pytest, включая миграции |
| `make types-generate` | Обновление OpenAPI и типов в `packages/api-types` |
| `make web-check` | Проверка Svelte и TypeScript |
| `make web-lint` | Prettier и ESLint |
| `make web-build` | Сборка SvelteKit |
| `make web-test` | Vitest и Playwright |
| `make hooks-install` | Подключение локальных Git-хуков |

Для отдельных проверок в `apps/web` доступны `bun run test:unit` и
`bun run test:e2e`. Хук pre-commit проверяет содержимое Python-файлов
из индекса Git без автоматического исправления или добавления изменений.
