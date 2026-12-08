# Telegram File Bot

## Запуск в WSL

```bash
cd /home/zenaoy/prjcts/telegram_file_bot
docker compose up -d --build
docker compose ps -a
docker compose logs -f bot api
```

Страница Mini App доступна на [localhost:5000/static/](http://localhost:5000/static/), документация API — на [localhost:5000/docs](http://localhost:5000/docs). Для открытия из Telegram на телефоне кнопке Mini App нужен доступный телефону HTTPS-адрес. В этой конфигурации API опубликован на loopback для локальной разработки. В прототипе API доверяет переданному клиентом `user_id`.

| Сервис | Назначение |
|---|---|
| `db` | PostgreSQL 16 с расширением pgvector. Данные в томе `postgres-data`, адрес внутри Compose — `db:5432`. |
| `migrate` | После готовности PostgreSQL выполняет `alembic upgrade head`. Успешное завершение с кодом 0 штатно. |
| `ollama` | Скачивает модель эмбеддингов при первом запуске и обслуживает запросы на `ollama:11434`. Модели сохраняются в `ollama-models`. |
| `api` | Uvicorn обслуживает FastAPI и HTML мини-приложения. |
| `bot` | Запускает aiogram в режиме long polling. |

`api` и `bot` используют один образ, ждут готовности модели и успешного окончания миграций. Общий том `model-cache` сохраняет кеш библиотек обработки документов. Объекты файлов хранятся во внешнем Yandex Object Storage.

Для нового окружения в локальном `.env` нужны `BOT_TOKEN`, `CLOUD_STORAGE_KEY_ID`, `CLOUD_STORAGE_KEY`, `BUCKET_NAME` и `FILEBOT_DB_PASSWORD`. Для последнего подходит случайная hex-строка, например результат `openssl rand -hex 24`. Пароль задаётся при создании базы. Compose сам задаёт `DATABASE_URL` и `OLLAMA_URL` внутри контейнеров. По умолчанию используется модель `qwen3-embedding:0.6b`.

При первом запуске новый том базы пуст. Для создания профиля в боте служит команда `/create_me`. Остановка с сохранением томов — `docker compose down`.

## Развёртывание на kontur.nocloud.pro

Распакуйте ZIP и перейдите в каталог `telegram_file_bot`. Перенесите рабочий `.env` по SSH или скопируйте `.env.example` в `.env` и заполните значения. Для новой базы сгенерируйте `FILEBOT_DB_PASSWORD` командой `openssl rand -hex 24`. Ограничьте доступ к файлу командой `chmod 600 .env`.

Направьте DNS-запись A домена `kontur.nocloud.pro` на публичный IPv4 сервера. Если используете AAAA, адрес IPv6 также должен вести на этот сервер. Разрешите входящие TCP-подключения на 80 и 443 и освободите эти порты для Caddy. Остановите прежний экземпляр сервиса `bot` перед запуском второго клиента long polling с тем же токеном.

```bash
docker compose config -q
docker compose up -d --build
docker compose ps -a
docker compose logs -f caddy api bot
```

Caddy автоматически получает и обновляет сертификат. Том `caddy-data` хранит его между перезапусками. Корневой URL открывает страницу Mini App, а запросы к `/api/v1/` проксируются на FastAPI на том же домене. Адрес для BotFather — `https://kontur.nocloud.pro/`.

В текущем прототипе публичный API доверяет переданному `user_id`, а скачивание по ключу не проверяет владельца. Используйте демонстрационные файлы до подключения серверной проверки. Docker-тома исходного компьютера в архив не входят.
