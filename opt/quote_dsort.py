#!/usr/bin/env python3
"""
Скрипт для сортировки JSON-файла с цитатами по дате.

Скрипт загружает JSON-файл, содержащий массив объектов с полями:
- "date-posted": может быть null, строкой в формате "YYYY-MM-DD" или "YYYY-MM-DD HH:MM:SS.microseconds+TZ"
- "id", "posted-by", "text" и другие поля

Сортировка производится следующим образом:
- Записи с "date-posted": null остаются в начале в исходном порядке.
- Остальные записи сортируются по возрастанию даты/времени.
- Даты с разными форматами и таймзонами приводятся к единому формату (offset-naive UTC) для корректного сравнения.

Выходной файл сохраняется с префиксом "date_sorted_" перед именем входного файла,
но пользователю предлагается ввести имя выходного файла вручную (с возможностью изменения).

Пример структуры JSON:
[
  {
    "date-posted": null,
    "id": 1,
    "posted-by": "user1",
    "text": "Цитата 1"
  },
  {
    "date-posted": "2024-08-29 16:41:19.194354+00:00",
    "id": 2,
    "posted-by": "user2",
    "text": "Цитата 2"
  },
  {
    "date-posted": "2021-10-13",
    "id": 3,
    "posted-by": "user3",
    "text": "Цитата 3"
  }
]

Пример использования:
    python quote_dsort.py input_quotes.json
    ./quote_dsort.py input_quotes.json
"""
import json
import sys
from datetime import datetime, timezone
from dateutil import parser
import os

def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)

    input_filename = sys.argv[1]

    # Проверяем существование входного файла
    try:
        with open(input_filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: File '{input_filename}' does not exist.")
        exit(1)
    except json.JSONDecodeError:
        print(f"Error: File '{input_filename}' contains invalid JSON.")
        exit(1)
    except Exception as e:
        print(f"Error reading file '{input_filename}': {e}")
        exit(1)

    # Проверяем, что data — это список
    if not isinstance(data, list):
        print(f"Error: JSON root element in '{input_filename}' is not an array.")
        sys.exit(1)

    # Разделяем на null и не-null
    null_entries = []
    other_entries = []

    for entry in data:
        date_str = entry.get('date-posted')
        if date_str is None:
            null_entries.append(entry)
        else:
            other_entries.append(entry)

    # Функция для парсинга даты и приведения к offset-naive UTC
    def parse_date(entry):
        date_str = entry.get('date-posted')
        dt = parser.isoparse(date_str)
        # Если дата offset-aware, конвертируем в UTC и убираем tzinfo (делаем offset-naive)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt

    # Сортируем остальные записи по дате
    other_entries.sort(key=parse_date)

    # Объединяем: null + отсортированные
    sorted_data = null_entries + other_entries

    # Формируем имя выходного файла по умолчанию
    dir_name, base_name = os.path.split(input_filename)
    name, ext = os.path.splitext(base_name)
    default_output_filename = os.path.join(dir_name, f"date_sorted_{name}{ext}")

    # Запрашиваем имя выходного файла
    output_filename = input(f"Enter output filename (default: {default_output_filename}): ").strip()
    if not output_filename:
        output_filename = default_output_filename

    # Сохраняем в новый файл
    try:
        with open(output_filename, 'w', encoding='utf-8') as f:
            json.dump(sorted_data, f, ensure_ascii=False, indent=2)
        print(f"Файл успешно отсортирован и сохранён как '{output_filename}'")
    except Exception as e:
        print(f"Error writing to file '{output_filename}': {e}")
        exit(1)

if __name__ == "__main__":
    main()