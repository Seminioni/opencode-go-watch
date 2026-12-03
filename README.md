# OpenCode Go models watch bot

Telegram-бот на базе GitHub Actions, который следит за каталогом моделей
OpenCode Go (`https://opencode.ai/inference/go/v1/models`) и присылает
уведомление, если:

- появились новые модели;
- модели убрали из каталога;
- модели стали бесплатными;
- модели перестали быть бесплатными.

Бесплатность определяется по `cost.text.input.price == 0` и
`cost.text.output.price == 0`.

## Настройка

1. Создайте бота через [@BotFather](https://t.me/BotFather), получите токен.
2. Напишите боту `/start`, затем узнайте `chat_id`:
   `https://api.telegram.org/bot<TOKEN>/getUpdates`
3. В репозитории GitHub добавьте секреты:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
4. Включите GitHub Actions для репозитория.

Проверка вручную: Actions → `opencode-go-models-watch` → Run workflow.

## Файлы

- `scripts/watch_go_models.py` — проверка каталога и отправка уведомления.
- `state/go-models.json` — сохранённый снимок каталога.
- `.github/workflows/watch.yml` — расписание (каждые 30 минут).
