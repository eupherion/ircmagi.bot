# quot.py
import json
import random
from datetime import datetime, timezone
from dateutil import parser
import re
import os

class Quotes:
    def __init__(self):
        self.quotes_fpath = "./qdb/mq.json"
        self.quotes_array = []
        self.load_quotes()

    def load_quotes(self):
        """Загружает цитаты из JSON-файла."""
        try:
            with open(self.quotes_fpath, 'r', encoding='utf-8') as f:
                self.quotes_array = json.load(f)
        except FileNotFoundError:
            # Если файл не найден, создаём пустой массив
            self.quotes_array = []
            print(f"Файл {self.quotes_fpath} не найден. Создан пустой список цитат.")
        except json.JSONDecodeError:
            # Если файл повреждён, создаём пустой массив
            self.quotes_array = []
            print(f"Файл {self.quotes_fpath} содержит некорректный JSON. Используется пустой список цитат.")

    def save_quotes(self):
        """Сохраняет цитаты обратно в JSON-файл."""
        with open(self.quotes_fpath, 'w', encoding='utf-8') as f:
            json.dump(self.quotes_array, f, ensure_ascii=False, indent=2)

    def _is_valid_text_token(self, token):
        """Проверяет, является ли токен допустимым текстовым токеном."""
        if not isinstance(token, str):
            return False
        # Длина от 3 до 64 символов
        if not (3 <= len(token) <= 64):
            return False
        # Содержит только буквы и пробелы (или другие символы, если нужно строже — можно уточнить)
        # Для простоты: не пустой, не только из пробелов, содержит хотя бы одну букву
        if not token.strip():
            return False
        # Проверим, есть ли хотя бы одна буква (для строгости)
        if not re.search(r'[a-zA-Zа-яА-ЯёЁ]', token):
            return False
        return True

    def _is_valid_id_token(self, token):
        """Проверяет, является ли токен допустимым числовым токеном (id)."""
        if isinstance(token, int):
            return 1 <= token <= 99999  # от 1 до 5 цифр
        if isinstance(token, str):
            if not token.isdigit():
                return False
            num = int(token)
            return 1 <= num <= 99999
        return False

    def search_by_token(self, token):
        """
        Ищет цитаты по токену.
        Если токен — число или строка с числом (1-5 цифр), ищет по 'id'.
        Иначе — по полю 'text'.
        Возвращает список совпадений.
        """
        if self._is_valid_id_token(token):
            target_id = int(token)
            return [q for q in self.quotes_array if q.get('id') == target_id]
        elif self._is_valid_text_token(token):
            # Приводим токен к нижнему регистру для поиска
            token_lower = token.lower()
            results = []
            for q in self.quotes_array:
                text = q.get('text', '')
                if token_lower in text.lower():
                    results.append(q)
            return results
        else:
            # Токен не соответствует ни одному из допустимых форматов
            return []

    def get_latest_quote(self):
        """
        Возвращает последнюю (самую позднюю) цитату по дате.
        """
        if not self.quotes_array:
            return None

        def parse_quote_date(entry):
            date_str = entry.get('date-posted')
            if date_str is None:
                # Если дата None, ставим её в конец (минимальное значение)
                return datetime.min.replace(tzinfo=timezone.utc)
            try:
                dt = parser.isoparse(date_str)
                if dt.tzinfo is None:
                    # Делаем offset-aware в UTC
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except ValueError:
                # Если не удалось распознать дату, ставим минимальное значение
                return datetime.min.replace(tzinfo=timezone.utc)

        # Сортируем по дате, берём последнюю
        latest = max(self.quotes_array, key=parse_quote_date)
        return latest

    def get_earliest_quote(self):
        """
        Возвращает самую раннюю цитату по дате.
        """
        if not self.quotes_array:
            return None

        def parse_quote_date(entry):
            date_str = entry.get('date-posted')
            if date_str is None:
                # Если дата None, ставим её в конец (максимальное значение)
                return datetime.max.replace(tzinfo=timezone.utc)
            try:
                dt = parser.isoparse(date_str)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except ValueError:
                # Если не удалось распознать дату, ставим максимальное значение
                return datetime.max.replace(tzinfo=timezone.utc)

        earliest = min(self.quotes_array, key=parse_quote_date)
        return earliest
    
    def get_random_quote(self):
        """Возвращает случайную цитату."""
        if self.quotes_array:
            return random.choice(self.quotes_array)
        else:
            return None

    def add_quote(self, posted_by, text):
        """
        Добавляет новую цитату в конец массива.
        Увеличивает id на 1 от максимального.
        """
        # Создаём переменную date_posted с текущим временем в формате YYYY-MM-DD HH:MM:SS
        date_posted = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        if not self.quotes_array:
            new_id = 1
        else:
            # Находим максимальный id и увеличиваем на 1
            max_id = max(q.get('id', 0) for q in self.quotes_array)
            new_id = max_id + 1

        new_entry = {
            "date-posted": date_posted,
            "id": new_id,
            "posted-by": posted_by,
            "text": text
        }
        self.quotes_array.append(new_entry)
        self.save_quotes()
        return new_entry
    
    def delete_quote(self, quote_id):
        """
        Удаляет цитату по id.
        Возвращает True, если цитата была найдена и удалена, иначе False.
        """
        original_length = len(self.quotes_array)
        # Ищем индекс элемента с заданным id
        index_to_remove = None
        for i, quote in enumerate(self.quotes_array):
            if quote.get('id') == quote_id:
                index_to_remove = i
                break

        if index_to_remove is not None:
            # Удаляем элемент по индексу
            del self.quotes_array[index_to_remove]
            # Сохраняем изменения в файл
            self.save_quotes()
            return True
        else:
            # Цитата с таким id не найдена
            return False
        
    def backup_quotes(self):
        """
        Создаёт резервную копию файла с цитатами.
        Имя файла: mq_bkp-YYYY-MM-DD-HH-MM-SS.json
        Располагается в той же директории, что и исходный файл.
        """
        # Получаем директорию и имя файла
        dir_name, base_name = os.path.split(self.quotes_fpath)
        name, ext = os.path.splitext(base_name)

        # Формируем имя резервного файла
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f"{name}_bkp_{timestamp}{ext}"
        backup_path = os.path.join(dir_name, backup_filename)

        # Копируем файл
        import shutil
        import tarfile
        shutil.copyfile(self.quotes_fpath, backup_path)
        archive_path = f"{backup_path}.tar.gz"
        with tarfile.open(archive_path, "w:gz") as tar:
            tar.add(backup_path, arcname=os.path.basename(backup_path))
            os.remove(backup_path) # Удаляем оригинальный файл
        print(f"[BACKUP] Created backup: {archive_path}")
        return archive_path

