# Используем легкий образ Python 3.11
FROM python:3.11-slim

# Отключаем создание .pyc файлов и буферизацию вывода (чтобы логи шли сразу)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Рабочая директория внутри контейнера
WORKDIR /app

# Сначала копируем зависимости (для кэширования слоев Docker)
COPY requirements.txt .

# Устанавливаем библиотеки
# --no-cache-dir уменьшает размер образа
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Копируем остальной код проекта
COPY . .

# Команда запуска (как и локально)
CMD ["python", "-m", "bot.main"]
