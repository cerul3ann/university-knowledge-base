# 06. DevOps, CI/CD и мониторинг

## Контейнеризация

### Backend

`backend/Dockerfile` — образ на базе `python:3.12-slim`:

- установка зависимостей из `requirements.txt`;
- копирование пакета `app`, создание каталога `/app/uploads`;
- копирование `alembic.ini` и каталога `migrations`;
- `HEALTHCHECK` через `python -c "urllib.request.urlopen('http://localhost:8000/health')"`
  (без внешних утилит вроде `curl`);
- запуск `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000`
  — миграции применяются автоматически перед стартом приложения.

### Frontend

`frontend/Dockerfile` — multi-stage сборка:

1. стадия `build` (`node:20-alpine`): `npm install`, `npm run build`;
2. стадия `runtime` (`nginx:1.27-alpine`): статика из `dist` раздаётся Nginx,
   конфигурация — `frontend/nginx.conf`.

Nginx отдаёт SPA (`try_files … /index.html`) и проксирует `/api/` на
`backend:8000`. Локация `/health` обслуживается самим Nginx (возвращает `200`
с телом `ok`) и **не** проксируется на backend — это лёгкая проба живучести
фронтенда, которая остаётся зелёной, пока раздаётся SPA, даже если API временно
недоступен.

## Оркестрация (Docker Compose)

`docker-compose.yml` описывает 7 сервисов и 4 именованных volume
(`postgres_data`, `es_data`, `uploads_data`, `grafana_data`).

| Сервис | Образ | Healthcheck |
| --- | --- | --- |
| postgres | `postgres:16-alpine` | `pg_isready` |
| elasticsearch | `elasticsearch:8.11.1` | `_cluster/health` |
| redis | `redis:7-alpine` | `redis-cli ping` |
| backend | сборка `./backend` | из Dockerfile (`/health`) |
| frontend | сборка `./frontend` | `wget http://127.0.0.1/health` |
| prometheus | `prom/prometheus:v2.52.0` | `wget http://localhost:9090/-/healthy` |
| grafana | `grafana/grafana:10.4.3` | `wget http://localhost:3000/api/health` |

`backend` стартует только после того, как `postgres`, `elasticsearch` и `redis`
станут healthy (`depends_on: condition: service_healthy`).

Healthcheck для `frontend`, `prometheus` и `grafana` используют `wget`, который
уже присутствует в соответствующих образах (проверено внутри контейнеров —
устанавливать дополнительные утилиты не требуется). Пробы обращаются к штатным
эндпоинтам живучести: локальный `/health` Nginx, `/-/healthy` Prometheus и
`/api/health` Grafana. Проба фронтенда использует `127.0.0.1` (IPv4), так как
Nginx слушает `0.0.0.0:80`. Все три сервиса реально переходят в состояние
`healthy` после запуска стека.

Запуск:

```bash
cp .env.example .env
docker compose up --build
```

## Конфигурация окружения

Настройки читаются из переменных окружения (или `.env`) через
`backend/app/core/config.py`. Шаблон — `.env.example`:

| Переменная | Назначение |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Учётные данные PostgreSQL |
| `DATABASE_URL` | Строка подключения backend к БД |
| `ELASTICSEARCH_URL` | Адрес Elasticsearch |
| `REDIS_URL` | Адрес Redis |
| `UPLOAD_DIR` | Каталог загрузок внутри контейнера |
| `SEARCH_CACHE_TTL` | TTL кеша поиска, секунды |
| `BACKEND_CORS_ORIGINS` | Разрешённые CORS-источники (через запятую) |
| `JWT_SECRET_KEY` | Секрет подписи JWT (`ДОП-02`) — замените на длинный случайный |
| `JWT_ALGORITHM` | Алгоритм подписи JWT (по умолчанию `HS256`) |
| `JWT_EXPIRE_MINUTES` | Время жизни токена, минуты (по умолчанию `60`) |
| `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` | Учётные данные Grafana |

> Значения в `.env.example` — учебные. Перед реальным использованием смените
> пароли и обязательно задайте собственный `JWT_SECRET_KEY`. Файл `.env` в
> репозиторий не коммитится (см. `.gitignore`). Реального секрета в
> `.env.example` нет — только заглушка.

## CI/CD (GitHub Actions)

`.github/workflows/ci.yml`, запуск на `push` и `pull_request` в ветку `main`, а
также вручную через `workflow_dispatch` (GitHub Actions → Run workflow). На
верхнем уровне заданы минимальные права `permissions: contents: read`, а также
`concurrency` с `cancel-in-progress: true` — новый запуск в ту же ветку отменяет
предыдущий устаревший. Для каждой job задан `timeout-minutes: 10`. Три
параллельных/связанных job:

| Job | Шаги |
| --- | --- |
| `backend` | setup Python 3.12 (`cache: pip` по `backend/requirements.txt`) → установка зависимостей → `ruff check app tests` → `pytest --cov=app --cov-report=term-missing --cov-fail-under=50` (с `TESTING=true`) |
| `frontend` | setup Node 20 (`cache: npm` по `frontend/package-lock.json`) → `npm ci` → `npm run typecheck` → `npm run build` |
| `docker` | (после `backend` и `frontend`) `docker compose config` → `docker compose build backend frontend` |

Порог покрытия зафиксирован флагом `--cov-fail-under=50` строго по официальному
минимуму задания (не ниже 50 %). Установка frontend-зависимостей выполняется
через `npm ci` от `package-lock.json` — воспроизводимо и без изменения версий.
Docker job сначала валидирует конфигурацию Compose, затем собирает образы
`backend` и `frontend` (образы не публикуются, стек в CI не поднимается).

Backend-тесты выполняются в тестовом режиме (`TESTING=true`): FastAPI-lifecycle
не инициализирует реальные PostgreSQL и Elasticsearch, а сами тесты используют
SQLite in-memory, `fakeredis` и моки Elasticsearch. Это делает прогон
детерминированным и не зависящим от внешних сервисов.

CI проверяет код и собирает образы. Публикация образов в registry и
автоматический deployment не реализованы и не входят в обязательное требование
DO-05. Чтобы добавить публикацию, расширьте `docker`-job шагом
`docker/login-action` с секретами реестра и `docker push`; деплой настраивается
отдельным окружением с соответствующими секретами.

> GitHub Actions CI успешно выполнен на GitHub после push в `main`: jobs
> `backend`, `frontend` и `docker` завершились со статусом Success. Тем самым
> DO-05 выполнен — при push в `main` автоматически запускаются линтеры и тесты,
> а при их успехе собираются Docker-образы. Статус DO-05 в
> [матрице](02_Требования_и_матрица_трассируемости.md) — «реализовано и
> проверено».

## Мониторинг

### Prometheus

`monitoring/prometheus.yml`: интервал сбора 15 c, единственная цель — job
`backend` с `metrics_path: /metrics` (`backend:8000`).

Экспортируемые метрики (`backend/app/core/metrics.py`):

- `search_requests_total` — счётчик запросов поиска;
- `search_request_duration_seconds` — гистограмма времени ответа (бакеты
  0.01…5.0 c);
- `search_errors_total` — счётчик ошибок поиска.

### Grafana

Provisioning:

- datasource Prometheus (`monitoring/grafana/provisioning/datasources/datasource.yml`);
- дашборд «Search Monitoring»
  (`monitoring/grafana/dashboards/search-dashboard.json`), подключаемый через
  `monitoring/grafana/provisioning/dashboards/dashboard.yml`.

Дашборд содержит шесть панелей: всего запросов, среднее время ответа,
интенсивность запросов и три панели по ошибкам поиска — временной ряд
`increase(search_errors_total[5m])`, Stat-панель `search_errors_total` с
цветовыми порогами (зелёный при 0, красный при появлении ошибок) и доля ошибок
`rate(search_errors_total[5m]) / rate(search_requests_total[5m])`. Ошибки
поиска, таким образом, визуализированы отдельной наглядной панелью.

Учётные данные администратора задаются переменными `GRAFANA_ADMIN_USER` и
`GRAFANA_ADMIN_PASSWORD`.

## Адреса после запуска

- Интерфейс: <http://localhost>
- API: <http://localhost:8000>
- Swagger UI: <http://localhost:8000/docs>
- Prometheus: <http://localhost:9090>
- Grafana: <http://localhost:3000>

## Начальная загрузка документов

Скрипт `init.sh` скачивает набор открытых тестовых PDF-материалов во временный
каталог и загружает их через API (требуется запущенный backend). При ошибке
скачивания или неуспешном HTTP-ответе API скрипт завершается с ненулевым кодом
и печатает имя файла, URL и HTTP-код. Временные файлы удаляются по завершении и
в репозиторий не попадают:

```bash
./init.sh
# Windows (Git Bash / WSL) или если скрипт не исполняемый:
bash init.sh
```
