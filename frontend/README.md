# Adrobot frontend

Angular SPA для создания кампаний Keitaro. Используются standalone-компоненты,
Reactive Forms, HttpClient и Signals. SSR не включён.

## Разработка

Нужны Node.js 26 и npm. FastAPI запускается отдельно на `127.0.0.1:8000`.

```powershell
npm ci
npm start
```

Интерфейс: http://127.0.0.1:4200. Конфигурация прокси находится в
`proxy.conf.json`. Все запросы идут через FastAPI, API-ключ во frontend не нужен.

## Структура

- `src/app/features/campaigns/` — форма, модели API и HTTP-клиент.
- `src/app/app.routes.ts` — маршруты SPA.
- `src/styles.scss` — общие стили и элементы формы.

## Проверки

```powershell
npm run format:check
npm test -- --watch=false
npm run build
```

Тесты используют HttpTestingController, проверяют загрузку и поиск офферов,
валидацию, нормализацию запроса, защиту от повторной отправки и ошибки API.

## Сборка

Статические файлы: `dist/frontend/browser`. Dockerfile собирает их и запускает
Nginx на порту 8080. Используйте Docker Compose в корне репозитория: конфигурация
Nginx ожидает backend по адресу `app:8000`. При открытии вложенного маршрута
Nginx возвращает `index.html`.

В Docker Compose интерфейс опубликован на порту 80: http://localhost/.
Backend доступен только внутри Docker-сети по адресу `app:8000`.
Внешние запросы к API проходят через Nginx: http://localhost/api/v1/.
Версия Nginx скрыта директивой `server_tokens off`.
