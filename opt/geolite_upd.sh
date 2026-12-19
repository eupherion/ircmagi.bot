#!/bin/bash

# === НАСТРОЙКИ ===
# Замените на вашу актуальную прямую ссылку
URL="https://github.com/P3TERX/GeoLite.mmdb/raw/download/GeoLite2-City.mmdb" 
LOCAL_FILE="../qdb/GeoLite2-City.mmdb"
TEMP_FILE="../qdb/GeoLite2-City.mmdb.tmp"

# === 1. Получаем размер удаленного файла (в байтах) из HTTP-заголовков ===
# -s: тихий режим, -I: только заголовки, -L: следовать за редиректами
# tail -n 1 гарантирует, что мы возьмем размер конечного файла, а не редиректа
REMOTE_SIZE=$(curl -sI -L "$URL" | grep -i '^Content-Length:' | tail -n 1 | awk '{print $2}' | tr -d '\r')

# === 2. Получаем размер локального файла ===
if [ -f "$LOCAL_FILE" ]; then
    LOCAL_SIZE=$(stat -c %s "$LOCAL_FILE")
else
    LOCAL_SIZE=0
fi

echo "Удаленный размер: $REMOTE_SIZE байт"
echo "Локальный размер: $LOCAL_SIZE байт"

# === 3. Сравниваем и скачиваем при необходимости ===
if [ "$REMOTE_SIZE" != "$LOCAL_SIZE" ] && [ -n "$REMOTE_SIZE" ]; then
    echo "Размеры отличаются (или файл отсутствует). Начинаем загрузку..."
    
    # Скачиваем во временный файл (защита от повреждения текущего файла при обрыве связи)
    curl -s -L -o "$TEMP_FILE" "$URL"
    
    # Проверяем успешность загрузки (файл существует и не пустой)
    if [ -f "$TEMP_FILE" ] && [ -s "$TEMP_FILE" ]; then
        # Атомарно заменяем старый файл новым. Имя остается строго тем же.
        mv "$TEMP_FILE" "$LOCAL_FILE"
        echo "✅ Файл успешно обновлен."
    else
        echo "❌ Ошибка загрузки или файл пустой. Старый файл не тронут."
        rm -f "$TEMP_FILE"
    fi
else
    if [ -n "$REMOTE_SIZE" ]; then
        echo "✅ Файл актуален. Загрузка не требуется."
    else
        echo "⚠️ Не удалось получить заголовки удаленного файла. Проверьте URL, доступность сети или то, что сервер отдает Content-Length."
    fi
fi