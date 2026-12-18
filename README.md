# Pets Board

Доска объявлений на Litestar, SQLite и SvelteKit. Для локальной работы нужны
Python 3.13, uv, Bun 1.3.11 или новее, Node.js 22.13+ и GNU Make.

## Установка

Из корня репозитория установите зависимости и браузер для Playwright.

```sh
(cd apps/api && uv sync --locked)
bun install --frozen-lockfile
(cd apps/web && bun x playwright install chromium)
```

## Локальная база

Из каталога `apps/api` выполните `uv run alembic upgrade head`. Alembic создаст
каталог и файл `db/app.db`. Путь можно изменить через `APP_DATA_DIR` и
`APP_SQLITE_FILENAME`.

После объединения миграций старые базы несовместимы с новой историей.
Остановите API, сохраните старую базу и создайте чистую. Для стандартного
пути из `apps/api` выполните следующие команды.

```sh
mv db "db-backup-$(date +%s)"
uv run alembic upgrade head
```

Данные в новую базу автоматически не переносятся.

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
`apps/api/.env`. При деактивации пользователя SQLite отзывает действующие
сессии. После повторной активации потребуется войти заново.

## Проверки

Запустите `make verify` из корня. Команда проверяет API, обновляет контракт,
проверяет типы и стиль фронтенда, запускает Vitest, сборку и Playwright.
Для E2E нужны свободные порты 18100, 4173 и 4174. Тестовый API использует
временный каталог с отдельной базой SQLite. Второй сервер предпросмотра
проверяет поведение страницы при недоступном API.

| Команда | Назначение |
| --- | --- |
| `make api-lint` | Проверка форматирования и правил Ruff |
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
