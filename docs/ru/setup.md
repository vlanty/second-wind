# Установка

[← К README](../../README.md)

Second Wind работает в твоём собственном проекте **Google Cloud**. Другие облака, модели ИИ и версия
для своего сервера в планах (см. [README](../../README.md#where-it-runs)). После установки сборщик и
бот работают сами. Как обновлять и что делать при сбоях — в разделе [Эксплуатация](operations.md).

- [Что нужно](#что-нужно)
- [Установка по шагам](#установка-по-шагам)
- [Источники данных](#источники-данных)
- [Настройки бота](#настройки-бота)

## Что нужно

- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- [Terraform ≥ 1.7](https://developer.hashicorp.com/terraform/install)
- [Docker](https://docs.docker.com/engine/install/)
- Python 3.10+
- Проект Google Cloud с подключённой оплатой
- Токен Telegram-бота от @BotFather и ключ Anthropic API
- Доступ хотя бы к одному [источнику данных](#источники-данных)

## Установка по шагам

```bash
git clone https://github.com/YOUR_USERNAME/second-wind.git && cd second-wind
gcloud auth login && gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID
```

1. **Настройка:** проект, регион, источники данных и расписание. Заодно создаётся бакет для
   состояния Terraform.
   ```bash
   python3 scripts/setup.py config
   ```
2. **Базовая инфраструктура:**
   ```bash
   cd terraform
   terraform init -backend-config="bucket=YOUR_PROJECT_ID-tfstate"
   terraform apply -target=google_project_service.apis -target=google_artifact_registry_repository.repo -target=module.secrets
   ```
3. **Значения секретов** (ввод скрыт, значения уходят прямо в Secret Manager):
   ```bash
   python3 ../scripts/setup.py secrets
   ```
4. **Образы и всё остальное:**
   ```bash
   REGION=europe-west3   # your region from `setup.py config`
   BASE="${REGION}-docker.pkg.dev/$(gcloud config get-value project)/fitness-ai"
   gcloud auth configure-docker ${REGION}-docker.pkg.dev
   docker build --platform linux/amd64 -f ../secondwind/apps/collector/Dockerfile -t ${BASE}/collector:latest .. && docker push ${BASE}/collector:latest
   docker build --platform linux/amd64 -f ../secondwind/apps/bot/Dockerfile -t ${BASE}/bot:latest .. && docker push ${BASE}/bot:latest
   terraform apply
   python3 ../scripts/setup.py webhook
   ```
   `REGION` — регион, выбранный в `setup.py config`.
5. **История** (по желанию, один раз):
   ```bash
   gcloud run jobs execute fitness-collector --region ${REGION} --update-env-vars BACKFILL_FROM=2024-01-01
   ```

Значения секретов никогда не попадают в `terraform.tfvars` или состояние Terraform: Terraform
управляет только контейнерами секретов.

## Источники данных

Источники выбираются при установке (`data_sources` в `terraform.tfvars`). **Порядок = приоритет:**
если одна и та же тренировка или один и тот же день пришли из двух источников, берётся тот, что
указан первым (подробнее — в разделе [Как устроено](how-it-works.md#объединение-нескольких-источников)).

| Источник | Данные | Доступ |
|---|---|---|
| `garmin` | тренировки (+ исходные .FIT), сон, HRV, стресс, Body Battery, пульс покоя, шаги, VO2 max | ключ Personal API |

### Garmin Connect

Используется официальный [Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api/)
([вопросы и ответы](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)). Он только для
своих данных, не для обслуживания других пользователей.

1. Создай ключ на [connect.garmin.com → Personal API Token](https://connect.garmin.com/app/settings/personalApiToken).
   Он показывается один раз. Срок действия — 30 / 90 / 180 дней или 1 год; примерно за неделю до
   окончания Garmin присылает письмо.
2. Введи его в `python3 scripts/setup.py secrets`.

Чтобы посмотреть, что отдаёт твой аккаунт, запусти `python3 scripts/garmin_probe.py` со своим
ключом. Когда ключ истечёт, см. [Эксплуатация → Ключ Garmin](operations.md#ключ-garmin).

### Почему нет Strava

Правила API Strava (действуют с 1 июня 2026) запрещают использовать данные Strava в приложениях с
ИИ: передавать их в контекст модели, объединять с другими данными и хранить дольше 7 дней.
Тренер, который читает твои данные с помощью модели ИИ, не может выполнить эти правила, поэтому
Strava не источник. Записывай тренировки часами: Garmin их уже отдаёт.

### Смена источников потом

Измени `data_sources`, выполни `terraform apply`, затем `setup.py secrets`. Ненужные больше секреты
переходят в `retired_secrets`: они сохраняются с меткой `status=retired` и никогда не удаляются.

## Настройки бота

Необязательные, в `terraform/terraform.tfvars`, затем `terraform apply`:

| Переменная | По умолчанию | Что делает |
|---|---|---|
| `bot_language` | `""` | Язык меню, кнопок и команд: `ru` или `en`. Пусто — язык приложения Telegram каждого пользователя (английский, если ни тот ни другой). Ответы на свободные вопросы всегда на языке вопроса. |
| `bot_models` | `{}` | Модель Claude для каждой задачи, например `{ chat = "claude-opus-5-5" }`. Задачи: `chat` (свободные вопросы), `analysis` (`/coach` `/health` `/nutrition`) — по умолчанию `claude-sonnet-5-5`; `weekly`, `alerts`, `morning` (запланированные регулярные сообщения) — по умолчанию `claude-haiku-5-5`. |

Названия моделей пользователям бота не показываются.

**Новый язык:** скопируй `secondwind/core/locales/en.json` в `<код>.json`, переведи значения, ключи
оставь как есть.
