# Эксплуатация

[← К README](../../README.md)

- [Обновление](#обновление)
- [Смена ключей и токенов](#смена-ключей-и-токенов)
- [Если что-то не работает](#если-что-то-не-работает)
- [Запуск тестов](#запуск-тестов)

Команды ниже предполагают, что `REGION` и `BASE` заданы, как в разделе
[Установка в Google Cloud, шаг 7](install-gcp.md#7-собери-и-запусти-бота).

## Обновление

```bash
docker build --platform linux/amd64 -f secondwind/apps/collector/Dockerfile -t ${BASE}/collector:latest . && docker push ${BASE}/collector:latest
docker build --platform linux/amd64 -f secondwind/apps/bot/Dockerfile -t ${BASE}/bot:latest . && docker push ${BASE}/bot:latest
gcloud run jobs update fitness-collector --region ${REGION} --image ${BASE}/collector:latest
gcloud run services update fitness-bot --region ${REGION} --image ${BASE}/bot:latest
```

Нужны обе команды обновления: Cloud Run фиксирует образ в момент обновления задания или сервиса,
поэтому сама по себе новая загрузка `:latest` до них не доходит.

Адрес бота (а значит, и вебхук Telegram) между ревизиями не меняется.

**Откатить бота:**

```bash
gcloud run revisions list --service fitness-bot --region ${REGION}
gcloud run services update-traffic fitness-bot --region ${REGION} --to-revisions PREVIOUS_REVISION=100
```

**Пульсовые зоны для старых тренировок.** Тренировки, сохранённые до того, как сборщик научился
читать зоны из .FIT, получают их разовым скриптом, который можно запускать повторно. Он читает
архивы, уже лежащие в бакете с исходными данными (с `--dry-run` только смотрит):

```bash
python3 scripts/backfill_fit_zones.py --project YOUR_PROJECT_ID
```

## Смена ключей и токенов

### Ключ Garmin

Если ключ истёк, потерян или утёк:

1. На [странице Garmin](https://connect.garmin.com/app/settings/personalApiToken) удали старый ключ
   (это заодно отменяет его токены) и создай новый.
2. `python3 scripts/setup.py secrets --update garmin_personal_api_key`
3. Больше ничего: следующий запуск сборщика возьмёт версию `latest`.

### Ключ Claude

Если ключ Anthropic утёк или нужен новый:

1. В [Anthropic Console → API Keys](https://console.anthropic.com/settings/keys) создай новый ключ.
2. Сохрани его и выкати свежую ревизию бота (секреты читаются при старте экземпляра):

```bash
python3 scripts/setup.py secrets --update anthropic_api_key
gcloud run services update fitness-bot --region ${REGION} --revision-suffix key-$(date +%s)
```

3. Удали старый ключ в Console.

### Токен Telegram-бота

Копируй новый токен целиком, вместе с цифрами до двоеточия.

1. @BotFather → `/revoke` → выбрать бота → новый токен.
2. `python3 scripts/setup.py secrets --update telegram_bot_token`, затем отключи старую версию:
   `gcloud secrets versions disable OLD_VERSION --secret telegram_bot_token`.
3. `gcloud run services update fitness-bot --region ${REGION} --revision-suffix token-$(date +%s)`:
   новые экземпляры прочитают новый токен.
4. `python3 scripts/setup.py webhook`: при отзыве токена вебхук удалился.

Если бот не запускается с ошибкой `Telegram rejected the bot token`, сохранено неверное значение
(часто при вставке теряется цифра): сохрани его заново и повтори шаг 3.

## Если что-то не работает

`/status` в боте показывает последнюю успешную синхронизацию по каждому источнику. Подробнее:

```bash
gcloud run jobs executions list --job fitness-collector --region ${REGION} --limit 5
gcloud logging read 'resource.labels.job_name="fitness-collector" AND severity>=WARNING' --freshness=1d --limit 20
gcloud run services logs read fitness-bot --region ${REGION} --limit=50
```

**Garmin отвечает 401/403 при получении токена.** Ключ истёк или удалён: см. [Ключ Garmin](#ключ-garmin).

**Бот молчит, на `POST /webhook` ответ 403.** Запросы Telegram приходят без ожидаемого секретного
токена (`telegram_webhook_secret`), например после того, как секрет пересоздали. Выполни
`python3 scripts/setup.py webhook`: он отправит в Telegram текущий секрет.

**Бот молчит, в его логах нет `POST /webhook`.** Telegram не доставляет сообщения. Выполни
`python3 scripts/setup.py webhook`. Это нужно после каждой смены токена Telegram, потому что при
отзыве токена Telegram снимает вебхук.

**Бот молчит, в логах `rejected chat <id>`.** Он отвечает только чату из `telegram_chat_id`. Если
этот id твой, сохрани его и выкати свежую ревизию (секреты читаются при старте экземпляра):

```bash
gcloud run services logs read fitness-bot --region ${REGION} --limit=50 | grep "rejected chat"
python3 scripts/setup.py secrets --update telegram_chat_id
gcloud run services update fitness-bot --region ${REGION} --revision-suffix chatid-$(date +%s)
```

**Секреты в логах.** Бот никогда не пишет в логи токен Telegram и ключ Anthropic: адреса запросов
не логируются, а `secondwind/apps/bot/log_safety.py` маскирует всё, похожее на токен, в каждой строке
лога и трассировке.

## Запуск тестов

Python 3.12, из корня репозитория:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements/dev.txt
.venv/bin/python -m pytest -q
```

Те же тесты запускаются на GitHub для каждого пулл-реквеста (`.github/workflows/tests.yml`).

## Сайт проекта

Статьи (`kb/`) и эта документация публикуются на <https://secondwind.vlant.me>, сайт собирается из
этого репозитория на Astro Starlight (`site/`). Каждая установка бота ссылается туда; сам бот
содержит только короткие версии статей. Сайт закрыт от поисковиков (мета-тег robots и заголовок
`X-Robots-Tag`, без карты сайта).

Собрать локально (Node 22, см. `site/.nvmrc`):

```bash
cd site && npm ci && npm run build
```

Workflow `.github/workflows/site.yml` собирает сайт в GitHub Actions и выкладывает его в Cloudflare
Pages: `main` — в основную версию, пулл-реквест получает ссылку на превью в комментарии. Нужны два
секрета репозитория (GitHub → Settings → Secrets and variables → Actions):

| Секрет | Значение |
|---|---|
| `CLOUDFLARE_API_TOKEN` | API-токен Cloudflare только с правом *Account · Cloudflare Pages · Edit* |
| `CLOUDFLARE_ACCOUNT_ID` | ID аккаунта Cloudflare |

Без них выкладка пропускается. Свой домен добавляется один раз в проекте Pages `second-wind` →
Custom domains → `secondwind.vlant.me` (DNS-зона в том же аккаунте Cloudflare, поэтому запись
создаётся там же).

У документации есть английский оригинал в `docs/` и этот перевод в `docs/ru/`: меняя страницу,
меняй оба языка в одном пулл-реквесте (тест проверяет, что у них одинаковые разделы и команды).

Пулл-реквесты получают ссылки на превью, поэтому статьи можно прочитать на сайте до слияния.
Бот показывает статью, только когда у неё в шапке проставлена дата `reviewed:`.
