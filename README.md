# OpenCode Go models watch bot

Telegram-бот на Cloudflare Workers, который раз в час проверяет каталог
моделей OpenCode Go (`https://opencode.ai/inference/go/v1/models`) и
присылает уведомление, если:

- появились новые модели;
- модели убрали из каталога;
- у модели изменились название или дата релиза;
- у модели изменилась цена;
- модели стали бесплатными;
- модели перестали быть бесплатными.

Бесплатность определяется по `cost.text.input.price == 0` и
`cost.text.output.price == 0`. Переход `X-free` → `X` с другой ценой
считается событием «перестала быть бесплатной».

Снимок каталога хранится в Workers KV, секреты — в секретах Worker.
Расписание — `0 * * * *` (раз в час, UTC).

## Настройка

1. Авторизуйтесь в Cloudflare:
   ```bash
   npx wrangler login
   ```
2. Создайте KV-пространство и впишите его `id` в `wrangler.toml`:
   ```bash
   npx wrangler kv namespace create STATE
   ```
3. Задайте секреты (значения вводятся интерактивно):
   ```bash
   npx wrangler secret put TELEGRAM_BOT_TOKEN
   npx wrangler secret put TELEGRAM_CHAT_ID
   ```
4. Загрузите начальный снимок в KV, чтобы первый запуск не прислал все
   модели как новые:
   ```bash
   npx wrangler kv key put state --binding=STATE --path=state/go-models.json --remote
   ```
5. Задеплойте Worker:
   ```bash
   npx wrangler deploy
   ```

Проверка вручную: `npx wrangler dev --test-scheduled` и запрос к
`http://localhost:8787/__scheduled?cron=0+*+*+*+*`. Для проверки на боевом
Worker с боевыми KV и секретами: `npx wrangler dev --remote --test-scheduled`.

## Файлы

- `worker/src/index.js` — проверка каталога и отправка уведомления.
- `wrangler.toml` — конфигурация Worker, cron и KV.
- `state/go-models.json` — начальный снимок каталога для KV.
- `scripts/watch_go_models.py` — старый вариант на Python (не используется).
