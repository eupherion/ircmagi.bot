#!/usr/bin/env bash

# Путь к директории проекта
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$PROJECT_DIR"

# 1. Проверяем наличие виртуального окружения
if [ ! -d ".venv" ]; then
    echo "Виртуальное окружение не найдено. Создаём .venv..."
    python3 -m venv .venv
    if [ $? -ne 0 ]; then
        echo "Ошибка: не удалось создать виртуальное окружение."
        exit 1
    fi
fi

# 2. Активируем виртуальное окружение
echo "Активируем виртуальное окружение..."
source ./.venv/bin/activate

# 3. Проверяем и устанавливаем зависимости
if [ -f "./requirements.txt" ]; then
    echo "Проверяем установленные зависимости..."
    pip list --format=freeze | grep -f ./requirements.txt > /dev/null
    if [ $? -ne 0 ]; then
        echo "Устанавливаю зависимости из requirements.txt..."
        pip install -r ./requirements.txt
        if [ $? -ne 0 ]; then
            echo "Ошибка: не удалось установить зависимости."
            exit 1
        fi
    else
        echo "Зависимости уже установлены."
    fi
else
    echo "Файл requirements.txt не найден."
    exit 1
fi

# 4. Проверяем наличие конфигурационного файла
CONFIG_PATH="./cfg/conf.toml"
if [ ! -f "$CONFIG_PATH" ]; then
    echo "Конфигурационный файл $CONFIG_PATH не найден."
    exit 1
fi

# 5. Запускаем бота
echo "Запускаем бота в фоне..."
python main.py "$CONFIG_PATH"

echo "Бот запущен."
