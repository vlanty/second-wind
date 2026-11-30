# Operations

[← Back to README](../README.md)

- [Updating](#updating)
- [Rotating keys and tokens](#rotating-keys-and-tokens)
- [Troubleshooting](#troubleshooting)

The commands below use your region. Set it once in a new terminal (put yours if it is another one;
it is `gcp_region` in `terraform/terraform.tfvars`):

```bash
REGION=europe-west3
```

## Updating

In the folder you installed from (in Cloud Shell: your home folder):

```bash
cd second-wind && git pull
```

```bash
python3 scripts/setup.py
```

The same installer brings the install up to date: it asks before replacing the running program,
shows any change to the resources (anything that would be removed needs a separate yes), and keeps
your settings and keys. The program is a ready image of exactly the downloaded version; images appear
a few minutes after a change reaches the main branch. A fork that publishes its own images sets
`SECONDWIND_IMAGES=ghcr.io/<owner>/<repository>` before the command.

The bot URL (and so the Telegram webhook) does not change between revisions.

**Roll back the bot:**

```bash
gcloud run revisions list --service fitness-bot --region ${REGION}
gcloud run services update-traffic fitness-bot --region ${REGION} --to-revisions PREVIOUS_REVISION=100
```

**Heart-rate zones for old activities.** Activities stored before the collector learned to read
HR zones from .FIT files get them with a one-off, re-runnable script that reads the archives
already in the raw bucket (add `--dry-run` to only look):

```bash
python3 scripts/backfill_fit_zones.py --project YOUR_PROJECT_ID
```

## Rotating keys and tokens

### Garmin key

When the key has expired, been lost or leaked:

1. On the [Garmin page](https://connect.garmin.com/app/settings/personalApiToken) delete the old
   key (this also invalidates its tokens) and create a new one.
2. `python3 scripts/setup.py secrets --update garmin_personal_api_key`
3. Nothing else: the next collector run picks up the `latest` version.

### Claude key

When the Anthropic key has leaked or you want a new one:

1. In the [Anthropic Console → API Keys](https://console.anthropic.com/settings/keys) create a new
   key.
2. Store it and roll out a fresh bot revision (secrets are read at instance start):

```bash
python3 scripts/setup.py secrets --update anthropic_api_key
gcloud run services update fitness-bot --region ${REGION} --revision-suffix key-$(date +%s)
```

3. Delete the old key in the Console.

### OpenAI key

Only for an installation with OpenAI.

1. On [platform.openai.com → API keys](https://platform.openai.com/api-keys) create a new key.
2. Store it and roll out a fresh bot revision:

```bash
python3 scripts/setup.py secrets --update openai_api_key
gcloud run services update fitness-bot --region ${REGION} --revision-suffix key-$(date +%s)
```

3. Delete the old key on the platform.

### Telegram bot token

Copy the whole new token, digits before the colon included.

1. @BotFather → `/revoke` → choose the bot → new token.
2. `python3 scripts/setup.py secrets --update telegram_bot_token`, then disable the old version:
   `gcloud secrets versions disable OLD_VERSION --secret telegram_bot_token`.
3. `gcloud run services update fitness-bot --region ${REGION} --revision-suffix token-$(date +%s)`:
   new instances read the new token.
4. `python3 scripts/setup.py webhook`: revoking the token removed the webhook.

If the bot fails to start with `Telegram rejected the bot token`, the stored value is wrong (often
a digit lost when pasting): store it again and repeat step 3.

## Troubleshooting

`/status` in the bot shows the last successful sync per source. For more:

```bash
gcloud run jobs executions list --job fitness-collector --region ${REGION} --limit 5
gcloud logging read 'resource.labels.job_name="fitness-collector" AND severity>=WARNING' --freshness=1d --limit 20
gcloud run services logs read fitness-bot --region ${REGION} --limit=50
```

**Garmin 401/403 on token.** The key expired or was deleted: see [Garmin key](#garmin-key).

**Bot silent, `POST /webhook` answered with 403.** Telegram's requests do not carry the expected
secret token (`telegram_webhook_secret`), for example after the secret was regenerated. Run
`python3 scripts/setup.py webhook`: it sends the current secret to Telegram.

**Bot silent, no `POST /webhook` in its logs.** Telegram is not delivering. Run
`python3 scripts/setup.py webhook`. This is needed after every Telegram token rotation, because
Telegram drops the webhook when a token is revoked.

**Bot silent, `rejected chat <id>` in its logs.** It answers only the chat in `telegram_chat_id`.
If that id is yours, store it and roll out a fresh revision (secrets are read at instance start).
When asked whether to disconnect the bot, answer **n** and type the id:

```bash
gcloud run services logs read fitness-bot --region ${REGION} --limit=50 | grep "rejected chat"
python3 scripts/setup.py secrets --update telegram_chat_id
gcloud run services update fitness-bot --region ${REGION} --revision-suffix chatid-$(date +%s)
```

**The installer cannot find your chat id.** Type it by hand: it is the number in
`rejected chat <id>` above, or, before the webhook is set, the number after `"chat":{"id":` on
`https://api.telegram.org/bot<TOKEN>/getUpdates` (use a private window: the address holds the token).

**The installer cannot download an image.** Images exist only for versions on the main branch,
a few minutes after a change; wait, or run `git pull` and try again. Local commits have no image.

**Secrets in logs.** The bot never writes the Telegram token or an AI model key to the logs:
request URLs are not logged, and `secondwind/apps/bot/log_safety.py` masks anything token-shaped in every log
line and traceback.
