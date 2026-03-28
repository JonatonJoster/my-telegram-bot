## Telegram-бот запису до майстра манікюру

### Встановлення

1. Створіть та активуйте віртуальне оточення (рекомендовано):

```bash
python -m venv venv
venv\Scripts\activate
```

2. Встановіть залежності:

```bash
pip install -r requirements.txt
```

3. Відредагуйте файл `config.py`:

- **BOT_TOKEN** – токен вашого бота від BotFather
- **ADMIN_ID** – ваш Telegram ID
- **CHANNEL_ID** – ID каналу для обов'язкової підписки (формат `-100...`)
- **CHANNEL_LINK** – посилання на канал
- **SCHEDULE_CHANNEL_ID** – ID каналу, куди бот буде надсилати інформацію про нові записи

4. Запустіть бота:

```bash
python bot.py
```

### Структура проєкту

- `bot.py` – точка входу, ініціалізація бота, FSM, APScheduler та запуск полінгу
- `config.py` – конфігурація (токен, ID адміністратора, канали)
- `database/db.py` – робота з базою даних SQLite (створення таблиць, CRUD-операції)
- `handlers/user.py` – хендлери для користувачів (запис, скасування, прайси, портфоліо)
- `handlers/admin.py` – адмін-панель (робочі дні, часові слоти, перегляд розкладу)
- `states/booking_states.py` – стани FSM для процесу запису
- `keyboards/common.py` – inline-клавіатури (головне меню, календар, слоти, адмін-меню)
- `requirements.txt` – список Python-залежностей

