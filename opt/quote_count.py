#!/usr/bin/env python3
"""
Скрипт для подсчёта количества цитат в JSON-файле.
Использование: quote_count.py <input_file.json>
Выход:
- Количество цитат в файле
"""
import json
import sys

# Проверяем, передан ли аргумент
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

quote_count = 0
for item in data:
    quote_count += 1

print(f"Total quote count: {quote_count}")