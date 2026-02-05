tiktok_mod_bot/
├── alembic/                 # Миграции базы данных (автосоздается Alembic)
│   └── versions/            # Файлы версий миграций
├── bot/                     # Основной код приложения
│   ├── __init__.py
│   ├── main.py              # Точка входа (Entry point)
│   ├── config.py            # Загрузка .env и конфигурация Pydantic
│   ├── const.py             # Константы (списки серверов, тексты ошибок)
│   │
│   ├── callbacks/           # Фабрики колбэков (типизация кнопок)
│   │   ├── __init__.py
│   │   └── payout.py        # PayoutCallback(action, id, value)
│   │
│   ├── filters/             # Кастомные фильтры
│   │   ├── __init__.py
│   │   ├── role.py          # IsCurator, IsModerator
│   │   └── chat_type.py     # Фильтр ЛС/Группы
│   │
│   ├── handlers/            # Бизнес-логика (контроллеры)
│   │   ├── __init__.py
│   │   ├── auth.py          # Регистрация по коду + Правила
│   │   ├── admin.py         # Панель куратора (создание объявлений, баны)
│   │   ├── moderator.py     # Профиль, статистика (1-2 лвл)
│   │   ├── payouts.py       # Вся логика сделки (Выбор валюты -> Сервер -> Аппрув)
│   │   └── common.py        # Обработка /start, отмены и ошибок
│   │
│   ├── infrastructure/      # Работа с данными и внешними сервисами
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   ├── models.py    # ORM модели (User, Payout, AccessCode)
│   │   │   ├── engine.py    # Настройка сессии (async_sessionmaker)
│   │   │   └── requests.py  # DAL (Функции запросов: add_user, get_payout)
│   │   └── logger.py        # Настройка loguru/logging
│   │
│   ├── keyboards/           # Клавиатуры
│   │   ├── __init__.py
│   │   ├── builders.py      # Генераторы (пагинация, сервера)
│   │   ├── inline.py        # Статичные инлайн-кнопки
│   │   └── reply.py         # Главное меню
│   │
│   ├── middlewares/         # Прослойки
│   │   ├── __init__.py
│   │   ├── db.py            # Инъекция сессии БД в хендлеры
│   │   └── role.py          # Определение роли юзера перед хендлером
│   │
│   └── states/              # FSM (Машины состояний)
│       ├── __init__.py
│       ├── auth.py          # AuthSG (waiting_code, reading_rules)
│       └── payout.py        # PayoutSG (состояния куратора при создании)
│
├── .env                     # Токены, пароли БД (в git не добавлять!)
├── .gitignore
├── alembic.ini              # Конфиг миграций
├── docker-compose.yml       # Бот + Postgres + Redis (если нужен)
├── Dockerfile
└── requirements.txt