# Quick Start Guide

Get your Telegram Wrapped bot running in 5 steps!

## 1. Install Dependencies

```bash
pip install -r requirements.txt
```

## 2. Get a Bot Token

1. Open Telegram and message [@BotFather](https://t.me/botfather)
2. Send `/newbot`
3. Follow the prompts to create your bot
4. Copy the token you receive

## 3. Configure the Bot

Create a `.env` file:

```bash
cp .env.example .env
```

Edit `.env` and paste your bot token:

```env
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
DB_PATH=data/chat_stats.db
```

## 4. Process Your Chat Export

Export your Telegram chat:
- Open Telegram Desktop
- Go to your chat → Menu → Export chat history
- Select JSON format
- Save the file (e.g. as `data/result.json`)

Process the export and calculate all stats/achievements in one go:

```bash
python process_data.py data/result.json
```

## 5. Start the Bot

```bash
python -m src.bot
```

Then open Telegram, find your bot, and send `/start`!

## Troubleshooting

**"No stats found"**: Make sure you completed step 4 and the database file exists.

**Bot doesn't respond**: Check that your bot token in `.env` is correct.

**Import errors**: Run `pip install -r requirements.txt` again.

---

For more details, see the full [README.md](../README.md)
