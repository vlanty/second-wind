# Установка в Google Cloud

[← К README](../../README.md)

Пошаговая инструкция для того, кто ни разу не настраивал облачный сервер. Займёт около часа, большую
часть — ожидание. Ты копируешь команды в терминал прямо в браузере и отвечаешь на несколько
вопросов; на компьютер ничего ставить не нужно.

> [!TIP]
> Дочитывай шаг до конца, прежде чем запускать его команды. Если что-то не получилось, ошибка
> обычно описана в разделе [Эксплуатация → Если что-то не работает](operations.md#если-что-то-не-работает).

- [Перед началом](#перед-началом)
- [1. Создай проект в Google Cloud](#1-создай-проект-в-google-cloud)
- [2. Открой Cloud Shell и скачай код](#2-открой-cloud-shell-и-скачай-код)
- [3. Создай Telegram-бота](#3-создай-telegram-бота)
- [4. Получи ключи Claude и Garmin](#4-получи-ключи-claude-и-garmin)
- [5. Выбери настройки](#5-выбери-настройки)
- [6. Создай основу и сохрани ключи](#6-создай-основу-и-сохрани-ключи)
- [7. Собери и запусти бота](#7-собери-и-запусти-бота)
- [8. Подключи Telegram и проверь](#8-подключи-telegram-и-проверь)
- [Установка со своего компьютера](#установка-со-своего-компьютера)

## Перед началом

Понадобятся:

- аккаунт Google и банковская карта (Google просит её, чтобы включить оплату; установка на одного
  человека обычно укладывается в бесплатный уровень);
- Telegram на телефоне;
- аккаунт Anthropic с несколькими долларами на счёте (ответ Claude стоит около 1–2 центов);
- аккаунт Garmin Connect с данными твоих часов.

## 1. Создай проект в Google Cloud

Проект — отдельная «коробка» в Google Cloud для всего, чем пользуется бот.

1. Открой [console.cloud.google.com/projectcreate](https://console.cloud.google.com/projectcreate).
2. Введи название, например `second-wind`, и нажми **Create**.
3. Запиши **ID проекта**, который показан под названием (например, `second-wind-482913`). Он
   понадобится дальше и не всегда совпадает с названием.
4. Открой [Billing](https://console.cloud.google.com/billing) и привяжи к проекту платёжный аккаунт
   (если попросит — создай его с картой).

## 2. Открой Cloud Shell и скачай код

Cloud Shell — терминал в браузере, в котором уже установлены все нужные программы.

1. Открой [shell.cloud.google.com](https://shell.cloud.google.com/) и дождись строки ввода.
2. Скопируй и выполни эти команды, подставив свой ID проекта вместо `YOUR_PROJECT_ID`:

```bash
git clone https://github.com/vlanty/second-wind.git && cd second-wind
gcloud config set project YOUR_PROJECT_ID
```

Если Cloud Shell попросит разрешение, нажми **Authorise**.

> [!NOTE]
> Если Cloud Shell закрылся и ты вернёшься позже, сначала выполни `cd second-wind`.

## 3. Создай Telegram-бота

Твоя Вита — это твой собственный Telegram-бот: ты его создаёшь, и ключ от него есть только у тебя.
Ботов в Telegram создают через другого бота — официального @BotFather.

### Создай

1. В Telegram открой [@BotFather](https://t.me/BotFather). Проверь имя: у настоящего синяя галочка.
2. Нажми **Start** и отправь `/newbot`.
3. BotFather спросит **имя** — то, что видно в чатах, например «Вита». Оно не так важно: потом бот
   сам ставит себе имя по языку твоего Telegram («Вита · Второе дыхание» или «Vita · Second Wind»).
4. Потом — **имя пользователя**: адрес бота, уникальный во всём Telegram. Латинские буквы, цифры и
   подчёркивания, в конце `bot`, например `vita_coach_anna_bot`. Если занято, попробуй другое.
5. BotFather ответит сообщением с **токеном** — строкой вида `123456789:AAH…`. Сохрани это сообщение:
   токен вводится на шаге 6.

> [!CAUTION]
> Токен — пароль бота: у кого он есть, тот управляет ботом. Никому его не отправляй и нигде не
> публикуй. Если он утёк, отзови его в BotFather командой `/revoke` и сохрани новый, см.
> [Эксплуатация → Токен Telegram-бота](operations.md#токен-telegram-бота).

### Сделай похожим на Виту (по желанию)

В BotFather: `/mybots` → твой бот → **Edit Bot**:

- **Edit Botpic:** загрузи аватарку (её можно сохранить с этого сайта или из `docs/avatar.png`).
- **Edit Description:** текст, который видно до нажатия Start, например «Вита — мой ИИ-тренер:
  отвечает про мои тренировки, сон и восстановление по данным часов».

Меню команд настраивать не нужно: бот заполняет его сам при запуске.

### Напиши ему один раз

Открой своего нового бота (ссылка `t.me/<имя_пользователя>` есть в сообщении BotFather), нажми
**Start** и отправь любое сообщение, например «привет». Он пока не отвечает — так и должно быть. Это
сообщение нужно, чтобы на шаге 6 узнать id чата.

Найти бота по имени пользователя может кто угодно, но твой будет отвечать только твоему чату — тому,
id которого ты введёшь на шаге 6. Остальным он не отвечает.

## 4. Получи ключи Claude и Garmin

**Claude (Anthropic):**

1. Открой [console.anthropic.com](https://console.anthropic.com/) и войди.
2. В разделе **Billing** пополни счёт; $5 хватит на месяцы обычного использования.
3. В разделе **API Keys** нажми **Create Key** и скопируй ключ (`sk-ant-…`). Он показывается один раз.

**Garmin:**

1. Открой [connect.garmin.com → Personal API Token](https://connect.garmin.com/app/settings/personalApiToken).
2. Нажми **Create Key**, выбери срок действия (до года) и скопируй ключ. Он показывается один раз.

Держи оба ключа под рукой для шага 6 и больше никуда их не вставляй.

## 5. Выбери настройки

Выполни:

```bash
python3 scripts/setup.py config
```

Скрипт задаст несколько вопросов. Нажми **Enter**, чтобы согласиться со значением в скобках:

| Вопрос | Что ответить |
|---|---|
| GCP project ID | твой ID проекта (обычно уже подставлен) |
| Region | где будут серверы; для Европы подойдёт `europe-west3` (Франкфурт) |
| Sources | `1` (Garmin) |
| Collector schedule | как часто забирать данные; по умолчанию каждые 4 часа |
| Create the Terraform state bucket? | `Y` |

Настройки записываются в `terraform/terraform.tfvars`. Этот файл остаётся только в твоём Cloud Shell
и никогда не попадает на GitHub.

## 6. Создай основу и сохрани ключи

Сначала основа: включаются сервисы Google, хранилище для программ и пустые места для ключей.
Выполни, снова со своим ID проекта:

```bash
cd terraform
terraform init -backend-config="bucket=YOUR_PROJECT_ID-tfstate"
terraform apply -target=google_project_service.apis -target=google_artifact_registry_repository.repo -target=module.secrets
```

Terraform покажет, что создаст, и спросит **Enter a value:** — набери `yes` и нажми Enter. Это займёт
несколько минут.

Потом ключи:

```bash
python3 ../scripts/setup.py secrets
```

Скрипт по очереди спросит каждый ключ; то, что ты вводишь, не показывается.

| Что спрашивает | Где взять |
|---|---|
| `telegram_bot_token` | токен от BotFather (шаг 3) |
| `telegram_chat_id` | id твоего чата, см. ниже |
| `anthropic_api_key` | ключ Claude (шаг 4) |
| `garmin_personal_api_key` | ключ Garmin (шаг 4) |
| `telegram_webhook_secret` | ничего: скрипт создаст его сам |

**Как найти id чата.** Открой в браузере этот адрес, подставив свой токен вместо `<TOKEN>` (слово
`bot` перед ним оставь). Лучше в окне инкогнито, чтобы токен не остался в истории браузера:

```
https://api.telegram.org/bot<TOKEN>/getUpdates
```

Telegram покажет сообщения, которые получил бот. Найди своё «привет» и число после `"chat":{"id":`:

```
"chat":{"id":123456789,"first_name":"Anna","type":"private"}
```

Здесь id чата — `123456789`.

> [!IMPORTANT]
> Бот отвечает только тому чату, id которого ты здесь введёшь. Если `getUpdates` ничего не
> показывает, отправь боту ещё одно сообщение и обнови страницу. Если видна ошибка про webhook (при
> повторной установке), сначала открой `https://api.telegram.org/bot<TOKEN>/deleteWebhook`; шаг 8
> снова подключит webhook.

## 7. Собери и запусти бота

Здесь собираются две программы (бот и сборщик данных), загружаются в твой проект, и всё
запускается. Скопируй блок целиком; если на шаге 5 выбран другой регион, поменяй его в первой
строке:

```bash
REGION=europe-west3
BASE="${REGION}-docker.pkg.dev/$(gcloud config get-value project)/fitness-ai"
gcloud auth configure-docker ${REGION}-docker.pkg.dev
docker build --platform linux/amd64 -f ../secondwind/apps/collector/Dockerfile -t ${BASE}/collector:latest .. && docker push ${BASE}/collector:latest
docker build --platform linux/amd64 -f ../secondwind/apps/bot/Dockerfile -t ${BASE}/bot:latest .. && docker push ${BASE}/bot:latest
terraform apply
```

Сборка занимает 5–10 минут. В конце Terraform снова спросит: набери `yes`.

## 8. Подключи Telegram и проверь

Скажи Telegram, где живёт бот:

```bash
python3 ../scripts/setup.py webhook
```

Должно появиться `✔ webhook set`. Потом забери данные в первый раз, не дожидаясь расписания
(команды ниже используют `REGION` из шага 7; если Cloud Shell открывался заново, выполни ещё раз его
первую строку):

```bash
gcloud run jobs execute fitness-collector --region ${REGION}
```

Проверь в Telegram:

1. Отправь боту `/start`: появится меню.
2. Через несколько минут `/status` покажет, когда Garmin синхронизировался последний раз.
3. `/today` покажет последнюю тренировку и ночь; спроси «как прошла ночь?».

Чтобы загрузить историю с более ранней даты (один раз, по желанию):

```bash
gcloud run jobs execute fitness-collector --region ${REGION} --update-env-vars BACKFILL_FROM=2024-01-01
```

Готово. Обновления, смена ключей и решение проблем — в разделе [Эксплуатация](operations.md);
необязательные настройки бота — в разделе [Установка → Настройки бота](setup.md#настройки-бота).

## Установка со своего компьютера

Те же шаги работают из терминала на Mac, Linux или Windows (WSL) вместо Cloud Shell. Сначала
установи:

- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- [Terraform ≥ 1.7](https://developer.hashicorp.com/terraform/install)
- [Docker](https://docs.docker.com/engine/install/)
- Python 3.10+

и один раз войди перед шагом 2:

```bash
gcloud auth login && gcloud auth application-default login
```

На Mac с процессором Apple образы всё равно собираются для `linux/amd64`, как на шаге 7; это
медленнее, но так нужно для Cloud Run.

Значения секретов никогда не попадают в `terraform.tfvars` или состояние Terraform: Terraform
управляет только контейнерами секретов.
