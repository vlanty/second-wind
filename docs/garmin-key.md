# Get a Garmin key

[← Back to README](../README.md)

Vita reads your workouts, sleep, HRV, resting heart rate and more from Garmin Connect through
Garmin's official [Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api/).
It is for your own data only, and it needs a personal key from your Garmin Connect account. It takes
about two minutes.

## Get the key

1. Open [connect.garmin.com → Personal API Token](https://connect.garmin.com/app/settings/personalApiToken)
   and sign in to Garmin Connect if asked.
2. Press **Create Key**, choose how long it is valid (30, 90, 180 days or 1 year) and copy the key.
   It is shown once; if you lose it, create a new one.

> [!CAUTION]
> Whoever has the key can read your Garmin data. Do not send it to anyone and do not paste it
> anywhere except the installer.

## When it expires

Garmin emails you about a week before the key stops working. After that no new data loads: `/status`
shows the last sync, and the bot writes to you itself if it is a server install. Create a new key the
same way and replace the old one, see [Operations → Garmin key](operations.md#garmin-key).

A longer validity means fewer renewals; a shorter one limits the harm if the key ever leaks.
