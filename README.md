# Music Release Manager

Учебное Flask-приложение для курсового проекта по дисциплине «Разработка веб-приложений».

Тема проекта: веб-приложение для управления музыкальными релизами независимых артистов с личным кабинетом и аналитикой прослушиваний.

## Возможности

- регистрация и вход пользователей;
- роли пользователей: `admin`, `artist`, гость без авторизации;
- личный кабинет артиста;
- редактирование профиля и аватарки;
- CRUD для музыкальных релизов;
- CRUD для треков внутри релиза;
- загрузка обложек релизов;
- загрузка аудиофайлов треков;
- проигрывание загруженных аудиофайлов через HTML-тег `<audio>`;
- управление площадками публикации;
- ввод статистики прослушиваний;
- страница аналитики;
- выгрузка отчёта по релизам в CSV;
- админ-панель для управления пользователями.

## Структура проекта

```text
data/                  # SQLite-база данных создаётся автоматически
static/css/            # стили приложения
static/uploads/        # загруженные обложки, аудио и аватары
templates/             # HTML-шаблоны Jinja2
app.py                 # основной файл Flask-приложения
schema.sql             # схема базы данных
requirements.txt       # зависимости Python
Procfile               # команда запуска для Railway/Heroku
railway.json           # настройки Railway
README.md              # описание проекта
```

## Лабораторные работы по автоматизации жизненного цикла

Ветка `labs/lifecycle-automation` собрана от `main`. В ней находятся результаты
работ над запуском приложения, контейнеризацией, доставкой, статическим
анализом, тестами и миграциями. Техническое задание и отчёты хранятся в папке
дисциплины.

Конфигурация TeamCity **GitHub Lab CI** получает снимок этой ветки с GitHub,
запускает проверку SQL, Ruff, Bandit и pytest, затем собирает Docker-образ.
Публикацию образов и доставку на учебные STAGE и PROD выполняют отдельные
конфигурации TeamCity для `dev` и `prod`.

Запуск проверок в подготовленном окружении Python:

```bash
python -m pip install -r requirements.txt -r ci/db-requirements.txt \
    -r ci/static-analysis-requirements.txt -r ci/test-requirements.txt
python ci/sql_security.py .
python ci/static_analysis.py quality .
python ci/static_analysis.py security .
python ci/run_tests.py --output test-results
```

## Docker Compose и PostgreSQL

Скопируйте `.env.example` в `.env` и заполните три поля секретов разными случайными
значениями. Например, выполните `python -c "import secrets; print(secrets.token_urlsafe(32))"`
отдельно для каждого значения. Файл `.env` хранится локально.

```bash
docker compose build --pull
docker compose up -d --wait
docker compose logs -f app
```

По умолчанию приложение открывается на `http://127.0.0.1:8001/`. Для учебного
стенда можно указать IP его виртуального адаптера в `MRM_BIND`. Внутри сети
Compose приложение обращается к PostgreSQL по имени `db`. Данные PostgreSQL
и загруженные файлы хранятся в томах `postgres_data` и `uploads`. Команда
`docker compose down` сохраняет эти тома.

Точка `GET /healthz` выполняет контрольный запрос к базе данных. Она
возвращает HTTP 200 при доступной БД и HTTP 503 при ошибке подключения или
запроса. Её использует проверка здоровья контейнера.

Для доставки на MRM-STAGE процесс TeamCity запускает `ci/deploy-stage.sh` под
учётной записью `mrm-ci` после публикации образа ветки `dev`. Скрипт принимает
точный digest образа из Docker Hub и запускает Compose без локальной сборки.
Секреты и параметры привязки порта остаются в `~/mrm-stage/.env` на STAGE.

При запуске из Docker Compose используется PostgreSQL. При локальном запуске
без `DATABASE_URL` используется SQLite.

## Миграции PostgreSQL

В `db/migrations/` хранятся ревизии Alembic и SQL этих ревизий.
Docker Compose сначала запускает сервис `migrate`, затем приложение.
При запуске без Compose примените миграции до запуска приложения.
Задайте `DATABASE_URL` и учётные данные БД в окружении.

```bash
python -m pip install -r requirements.txt -r ci/db-requirements.txt
python ci/sql_security.py .
python -m alembic -c db/alembic.ini upgrade head
```

`ci/promote_schema.sh stage` сверяет схему TEST с версией в Git и запускает
проверяемую миграцию STAGE. `ci/promote_schema.sh prod` использует схему STAGE
и требует приватный каталог `MRM_DB_BACKUP_DIR` для копии PROD.
Укажите `MRM_UPSTREAM_SCHEMA` и `MRM_MIGRATION_PYTHON`. `pg_dump` и `pg_restore`
должны быть в `PATH`. Настройте для клиента `pg_dump` и приложения один
источник параметров подключения. Например, задайте `PGSERVICE` и используйте
`postgresql://?service=<имя>` в `DATABASE_URL`. Каталожный номер релиза
можно задать в форме и найти точным поиском.

## Установка и запуск локально

```bash
python -m venv .venv
```

Windows PowerShell:

```bash
.venv\Scripts\activate
```


Установка зависимостей:

```bash
pip install -r requirements.txt
```

Запуск:

```bash
python app.py
```

После запуска откройте в браузере:

```text
http://127.0.0.1:5000
```

## Тестовые аккаунты

Администратор:

```text
email: admin@example.com
password: admin123
```

Артист:

```text
email: artist@example.com
password: artist123
```

## База данных

База данных SQLite создаётся автоматически в файле:

```text
data/app.db
```

Если нужно пересоздать базу, удалите файл `data/app.db` и снова запустите приложение.


## Автор

Осыкин Кирилл Андреевич, группа 241-3211.
