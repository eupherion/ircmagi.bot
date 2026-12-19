#!/usr/bin/env python3
"""
Скрипт для перенумерации полей 'id' в JSON-массиве в последовательные значения, начиная с 1.

Скрипт читает JSON-файл, перенумеровывает поле 'id' каждого объекта в массиве
в соответствии с его позицией (начиная с 1), и сохраняет результат в новый файл.

Имя выходного файла по умолчанию — 'id_sorted_<input_file>', но может быть изменено
через ввод пользователя во время выполнения.

Использование:
    python quote_setid.py <input_file.json>
"""
import json
import sys
import os

def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)

    input_file = sys.argv[1]

    # Проверяем, существует ли файл
    if not os.path.isfile(input_file):
        print(f"Error: File '{input_file}' does not exist.")
        sys.exit(1)

    # Формируем имя выходного файла по умолчанию
    dir_name, base_name = os.path.split(input_file)
    name, ext = os.path.splitext(base_name)
    default_output_file = os.path.join(dir_name, f"id_sorted_{name}{ext}")

    # Запрашиваем имя выходного файла у пользователя с предложением по умолчанию
    output_file_input = input(f"Enter output filename (default: {default_output_file}): ").strip()

    # Если пользователь ничего не ввёл, используем значение по умолчанию
    if not output_file_input:
        output_file = default_output_file
    else:
        # Если пользователь указал только имя файла, сохраняем в той же директории
        if os.path.dirname(output_file_input) == '':
            output_file = os.path.join(dir_name, output_file_input)
        else:
            output_file = output_file_input

    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError:
        print(f"Error: File '{input_file}' contains invalid JSON.")
        sys.exit(1)
    except Exception as e:
        print(f"Error reading file '{input_file}': {e}")
        sys.exit(1)

    # Проверяем, что data — это список
    if not isinstance(data, list):
        print(f"Error: JSON root element in '{input_file}' is not an array.")
        sys.exit(1)

    # Перенумеруем id
    for index, item in enumerate(data, start=1):
        item['id'] = index

    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error writing to file '{output_file}': {e}")
        sys.exit(1)

    print(f"Successfully created '{output_file}' with renumbered IDs.")

if __name__ == "__main__":
    main()