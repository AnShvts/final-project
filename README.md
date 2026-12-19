# Сервис бронирования переговорок

Backend на FastAPI для бронирования переговорных комнат компании. Сервис реализован по выданному контракту OpenAPI 3.1, включая индивидуальное расширение «Оборудование переговорок».

## Быстрый запуск (Windows, PowerShell)

Требуются Python 3.12, Docker Desktop с WSL 2 и Git (если проект будет публиковаться). Откройте Docker Desktop, дождитесь запуска Engine. В PowerShell перейдите в папку проекта, где находятся `compose.yaml` и `README.md`.

1. Создайте локальную конфигурацию:

   ```powershell
   python scripts/setup_env.py
   ```

   Скрипт копирует шаблон `.env.example` в `.env` и генерирует случайный пароль базы и ключ подписи токенов. Повторно существующий файл не изменяется. Данные учебных аккаунтов заданы публичным условием задачи, не используйте их в production.

2. Соберите и запустите систему:

   ```powershell
   Remove-Item Env:CALENDAR_BASE_URL -ErrorAction SilentlyContinue
   docker compose up -d --build
   docker compose ps
   ```

   Compose поднимает PostgreSQL, заглушку календаря и API. В контейнере API автоматически выполняются `alembic upgrade head` и `python -m app.seed`. Дождитесь статуса healthy. Если запуск не удался:

   ```powershell
   docker compose logs api --tail 100
   docker compose logs db --tail 50
   ```

3. Откройте [Swagger UI](http://localhost:8010/docs). Проверка живости: [GET /api/v1/health](http://localhost:8010/api/v1/health).

4. Запустите тесты с хоста (база и сервис уже работают):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   $env:BASE_URL="http://localhost:8010/api/v1"
   $env:CALENDAR_STUB_URL="http://127.0.0.1:9000"
   $env:NO_PROXY="localhost,127.0.0.1"
   .\.venv\Scripts\python.exe -m pytest tests/acceptance/test_contract.py -v
   .\.venv\Scripts\python.exe -m pytest tests/acceptance/test_rules.py -v
   .\.venv\Scripts\python.exe -m pytest tests/acceptance/test_hard.py -v
   .\.venv\Scripts\python.exe -m pytest tests/own -v
   ```

   Все тесты одной командой: `.\.venv\Scripts\python.exe -m pytest tests/acceptance/test_contract.py tests/acceptance/test_rules.py tests/acceptance/test_hard.py tests/own -v --tb=short`.
   Unit-тесты без запущенных контейнеров: `.\.venv\Scripts\python.exe -m pytest tests/own/test_domain.py -v`.

Для Linux/macOS соответствующие команды: `python3 scripts/setup_env.py`, `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -r requirements-dev.txt`, затем `BASE_URL=http://127.0.0.1:8010/api/v1 CALENDAR_STUB_URL=http://127.0.0.1:9000 pytest -v`.

Порты хоста: API 8010, PostgreSQL 5434, календарь 9000. Контейнеры соединяются по внутренним адресам: db:5432 и calendar:9000. Все проброшенные порты привязаны к localhost.

Остановка: `docker compose down`. Данные сохраняются в именованном томе. **Только если точно требуется удалить все данные**, выполните `docker compose down -v`.

## Что делает сервис

| Метод и путь (от /api/v1) | Назначение |
| --- | --- |
| POST /auth/token | Получить Bearer-токен |
| GET /resources | Список переговорок, фильтр активности, пагинация |
| POST /resources | Создать переговорку (администратор) |
| GET /resources/{resource_id} | Получить переговорку |
| GET /resources/{resource_id}/availability?date=YYYY-MM-DD | Свободные интервалы суток |
| GET /bookings | Свои брони с фильтрацией, сортировкой и пагинацией |
| POST /bookings | Создать pending-бронь |
| GET /bookings/{booking_id} | Получить свою бронь |
| POST /bookings/{booking_id}/confirm | Подтвердить свою pending-бронь |
| POST /bookings/{booking_id}/cancel | Отменить свою pending/confirmed-бронь |
| GET /health | Публичная проверка живости |

Полный контракт: [openapi.yaml](openapi.yaml). Исходные условия: [TASK.md](TASK.md). Неизменённые приёмочные тесты и заглушка находятся в исходных каталогах.

### Учебные пользователи

| Логин | Пароль (из условия задания) | Роль |
| --- | --- | --- |
| alice | alice-secret | employee |
| bob | bob-secret | employee |
| admin | admin-secret | admin |

Пароли сохраняются в БД как PBKDF2-хеши с индивидуальной случайной солью, токен подписан HMAC-SHA256, срок жизни по умолчанию 1 час. Роль и существование пользователя проверяются на сервере; клиент не задаёт владельца брони. Смена seed-паролей в `.env` не обновляет уже существующие учётные записи: нужен отдельный процесс смены паролей или новая учебная БД.

### Проверка вручную в Swagger

1. `POST /auth/token` с телом `{"username":"admin","password":"admin-secret"}`. Скопируйте access_token. В Swagger нажмите Authorize, вставьте токен без префикса Bearer.
2. `POST /resources`: `{"name":"Meeting room A","capacity":8}`. Ожидается 201; запомните id.
3. Выполните вход под alice, поменяйте токен через Authorize. В `POST /bookings` передайте идентификатор комнаты, будущий рабочий день по заглушке (понедельник-пятница), например 10:00-11:00 по Москве. Сгенерируйте UUID ключ: PowerShell `[guid]::NewGuid().ToString()`.
4. В заголовке Idempotency-Key укажите UUID; получите 201 и статус pending. Повтор идентичного тела и ключа даст тот же id и исходный ответ.
5. Создайте пересекающуюся бронь с новым ключом: 409 SLOT_TAKEN. Смежная бронь с новым ключом допускается.
6. Подтвердите или отмените первую бронь. После отмены тот же слот доступен. Попытка повторной отмены даст 409 INVALID_STATE.
7. Для проверки доступа получите токен bob. Чтение/отмена брони alice даст 403 FORBIDDEN, а в личном списке она отсутствует.
8. Для проверки календаря используйте Swagger заглушки на http://127.0.0.1:9000/docs: POST /control/mode с `{"mode":"fail"}`; создайте бронь на ранее не запрошенный рабочий день. Ответ 201 с calendar_data_stale=true. Верните режим `{"mode":"ok"}`.

Пример тела (замените пример даты на будущий рабочий день, id на полученный):

```json
{
  "resource_id": 1,
  "starts_at": "2030-01-07T10:00:00+03:00",
  "ends_at": "2030-01-07T11:00:00+03:00",
  "comment": "Встреча команды"
}
```

### Индивидуальное расширение: оборудование

Типы: `projector`, `whiteboard`, `video_conference`.

| Метод и путь (от /api/v1) | Назначение |
| --- | --- |
| POST /resources/{resource_id}/equipment | Администратор добавляет тип оборудования |
| GET /resources/{resource_id}/equipment | Любой аутентифицированный пользователь видит список оборудования |
| GET /equipment/resources?kind=projector | Фильтровать переговорки по оборудованию и при необходимости по активности |

Пример добавления: `{"kind":"projector"}`. Повторное добавление в ту же комнату возвращает 409 EQUIPMENT_EXISTS. Добавление оборудования в неактивную переговорку возвращает 409 RESOURCE_INACTIVE. Уникальность защищена ограничением БД, результат хранится в отдельной таблице `equipment`. Миграция `0002_equipment`. Расширение не меняет формат ответов ядра.

## Архитектура

```text
app/
  main.py             # lifespan, подключение роутеров, handlers, Swagger
  config.py           # pydantic-settings
  db.py               # async engine, session factory
  models.py           # таблицы SQLAlchemy
  schemas.py          # раздельные request/response-модели Pydantic
  security.py         # PBKDF2 и подпись токена
  errors.py           # доменные исключения
  http_errors.py      # единое отображение исключений в HTTP
  routers/            # HTTP-вход, зависимости, заголовки, response_model
  services/           # правила домена и границы транзакции
  repositories/       # запросы SQL, flush без commit
  seed.py             # учебные пользователи
alembic/versions/      # основная и индивидуальная миграции
stub_calendar/        # выданная заглушка без изменений
tests/acceptance/     # выданные приёмочные тесты
tests/own/            # собственные unit и HTTP-тесты
scripts/setup_env.py  # безопасное создание локальной конфигурации
```

Путь запроса: Router → Service → Repository → PostgreSQL. Обратный путь: данные → response-схема → HTTP. Ошибки сервиса не знают о HTTP. Конвертация кодов и формата выполняется в `app/http_errors.py`. Через DI в роутер передаётся сервис, а не сессия.

### Данные и согласованность

- PostgreSQL 16, SQLAlchemy 2.0, asyncpg, Alembic. Один engine и фабрика сессий на приложение, отдельная сессия на сценарий.
- Миграция вручную задаёт частичное ограничение PostgreSQL EXCLUDE USING GiST: singleton диапазон ID комнаты и полуоткрытый диапазон времени `[)` не должны одновременно пересекаться для pending/confirmed. Отменённые брони исключены. Одинаковые ID представлены диапазонами `int8range(resource_id, resource_id, '[]')`, поэтому расширение btree_gist не требуется.
- Сервис предварительно проверяет пересечение, но ограничение БД гарантирует целостность при гонке разных пользователей. SQLSTATE 23P01 переводится в 409 SLOT_TAKEN.
- Блокировка строки пользователя SELECT FOR UPDATE сериализует конкурентные создания одним сотрудником, защищая лимит 5 броней и повторное использование ключа.
- Запись брони и снимка исходного ответа идемпотентности выполняется в одной транзакции. Репозитории не вызывают commit.
- Индексы на пользовательские списки, фильтры, поиск по комнате и просроченным pending; оборудование ищется подзапросом, без N+1.

### Календарь и время

Календарь настраивается `CALENDAR_BASE_URL`. По умолчанию для Compose используется `http://calendar:9000`; для реального календаря можно изменить значение на `https://isdayoff.ru`. Для тестов обязательно оставить заглушку.

Один HTTPX AsyncClient создаётся в lifespan. Раздельные таймауты подключения/ответа (1 с по умолчанию), максимум 3 попытки при сетевых обрывах, таймаутах и 5xx, экспоненциальная пауза с jitter. При 4xx повторов нет. Успешный ответ дня кешируется в процессе; если ответ недоступен, используется правило пн-пт с признаком calendar_data_stale=true. Приблизительный результат кешируется на 30 секунд, чтобы после восстановления повторно обратиться к источнику.

Временная зона бизнеса: Москва (UTC+03:00). Дату определяет московское время, входные datetime должны содержать часовой пояс; в PostgreSQL используется timestamptz. Бронь может пересекать полночь только если каждый затрагиваемый день рабочий. Конец ровно в полночь не занимает следующий день. Доступность отдаёт геометрически свободные интервалы полных суток, не гарантирует возможность бронирования на выходные или прошедшее время.

Автоотмена: worker проверяет pending раз в секунду, отменяет записи с created_at не позднее now − 15 минут. При выключении приложения задача отменяется и дожидается завершения; HTTP-клиент и engine закрываются.

## Тесты и проверка

Pytest запускает выданные приёмочные тесты через HTTP и собственные unit/HTTP-проверки. Предусмотрены 43 приёмочных и 23 собственных теста (в том числе 8 тестов оборудования). В тестах нет запросов к боевому календарю. При проверке используйте адрес работающего API из BASE_URL и адрес заглушки из CALENDAR_STUB_URL.

Для воспроизводимости сначала убедитесь, что режим заглушки ok, и отмените ручные тестовые брони Alice и Bob. При необходимости повторного прогона на совершенно чистой учебной БД используйте `docker compose down -v`, затем повторите запуск (удаляет все данные).

## Материалы курса

Реализация опирается на следующие темы из лекций преподавателя:

| Материал | Применение |
| --- | --- |
| М2 У2, слайды 20-25 (таймауты, retry, идемпотентность) | CalendarService и IdempotencyRecord |
| М2 У3, слайды 14-29 (OpenAPI, contract-first, списки, 400/422, request/response) | исходный контракт, pagination, ErrorResponse, Pydantic |
| М3 У4, слайды 21-28, 33-35 (event loop, async I/O) | asyncio, AsyncClient, AsyncSession, фоновая задача, to_thread для хеширования |
| М4 У5, слайды 38-42 (DI, статусы) | тонкие обработчики, Depends, response_model |
| М4 У6, слайды 10-29, 32-43 (слои, конфигурация, ошибки) | routers/services/repositories, pydantic-settings, exception handlers |
| М5 У7, слайды 11-22, 30-35 (ORM, engine, session, транзакции, Alembic, N+1) | PostgreSQL, AsyncSession, миграции, индексы |
| М6 У8, слайды 8-31 (пирамида тестов, фикстуры, заглушки, интеграционные тесты) | pytest, fixture, MockTransport, HTTP-тесты на PostgreSQL |
| У9 Docker, слайды 13-29 (образы, переменные, volume, сеть, compose, healthcheck) | Dockerfile, compose.yaml, .dockerignore |
| М6 У10, слайды 11-28 (качество, OWASP, валидация, ownership, секреты) | контроль ролей и владения, хеширование, .env, единые ошибки |

Неоднозначности и обоснование технических выборов: [DECISIONS.md](DECISIONS.md).

## Сдача в Git

Проект разработан в собственном форке исходного репозитория преподавателя. После проверки всех сервисов, тестов и документации необходимо создать тег финальной версии:

```powershell
git status
git ls-files .env
git log --all -- .env
git tag final
git push origin main
git push origin final
```

Команды проверки .env не должны возвращать файлы или коммиты. Преподавателю отправляется ссылка на публичный репозиторий с тегом final. Не добавляйте .env, виртуальное окружение и кеш тестов.
