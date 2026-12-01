# Vita's poses

Pictures for the scheme on [How Vita answers](../how-vita-answers.md). Each file is
`<pose>.png`, square (1024 × 1024 is fine); the site build scales it to 240 px and shows it in a
circle, so keep the character in the centre. A missing file shows the avatar (`../avatar.png`)
instead.

Give the generator `../avatar.png` as the character reference and start every prompt with the
same description, so all poses look like one character:

> Use the attached image as the character reference. The same character: a friendly white robot
> cat with small antennas on its ears with glowing cyan tips, a navy and cyan headband, a black
> visor with glowing cyan heartbeat lines instead of eyes, cyan whisker marks, a light blue running
> singlet, a stopwatch pendant and a chest heart-rate strap with a glowing heart, white robotic arms.
> Same style: clean digital illustration, bold outlines, cyan neon glow, dark navy background with
> soft light from the top left. Square, character centred and fitting inside a circle, no text, no
> letters, no frame.

| File | Step | Pose (add after the description) |
|---|---|---|
| `safety.png` | Safety | Vita holds one paw up like a traffic warden saying stop, serious but kind, a small glowing red cross badge on the singlet, a faint red warning light behind her. |
| `lookup.png` | Commands and facts | Vita leans back and pulls a thick glowing cyan rope out of a giant smartwatch, small numbers and heart-rate graphs fly out along the rope, a playful effort on her face. |
| `check.png` | Topic check | Vita looks closely through a big magnifying glass at a speech bubble with a question mark, a small amber glow on the lens, curious. |
| `saved.png` | Ready answers | Vita proudly holds a big card with numbers above her head like a football scoreboard, the card glows cyan, a small check mark in the corner. |
| `think.png` | Analysis | Vita sits cross-legged with a calculator in one paw and writes in an open notebook with the other, small charts and a heart-rate line float around, a soft violet glow, focused. |

## Article illustrations

`art/<article id>.png` is shown at the top right of that article on the site, in both languages
(for example `art/sleep.png` for `kb/*/sleep.md`); an article without a file has no picture.
`art/404.png` is the "page not found" picture. Square, about 360 px; the build makes 320 px copies.
Most of them are cut from two sheets of 16 stickers in the same style.

## Bot stickers

`stickers/<name>.png` are the pictures for the bot's Telegram stickers. After changing one, run
`.venv/bin/python scripts/make_stickers.py`: it writes `secondwind/assets/stickers/<name>.webp`
(512 px, round with transparent corners), which the bot image carries. When the bot sends which
sticker is in `secondwind/core/stickers.py`:

| Sticker | When |
|---|---|
| `joy` | `/today` with readiness 75 or more |
| `recharge` | `/today` with readiness below 50 |
| `overload` | `/today` with a load ratio above 1.5 |
| `unplugged` | `/today` or `/status` when a data source has not synced for too long |
| `check` | after an off-topic question |

Never with warning symptoms or a crisis. Users can turn stickers off in `/settings`.

## Sources

`sources/` keeps the full-size generator output (1254 px, about 2 MB each). Nothing reads this
folder: the site, the stickers and the article art use the scaled files above. Cut or scale a new
picture from here into the folder where it is used.

| File | What it is |
|---|---|
| `pose-<pose>-original.png` | The originals of the five scheme poses above (the repo copies are 640 px). |
| `sticker-sheet-a.png`, `sticker-sheet-b.png` | Sheets of 16 small poses in the sticker style. |
| `model-sheet-1.png` … `model-sheet-4.png`, `model-sheet-wide.png` | Character sheets: turnarounds, visor expressions, details, colour palette. |
| `running.png`, `running-chart.png` | Vita running, with and without a chart panel. |
| `recovery.png` | Vita resting in a chair with a "recovery" battery. |
| `plan.png` | Vita with a training calendar on a tablet. |
| `hydration.png` | Vita drinking from a bottle. |
| `rope-from-watch.png`, `stop.png`, `magnifier.png` | Alternative takes on the lookup, safety and check poses. |
| `trophy.png` | Vita with a trophy. |
| `surprised.png` | Surprised Vita on a light background. |

`art/home-*.png` are the pictures on the home page cards (`site/src/components/VitaCard.astro`).
