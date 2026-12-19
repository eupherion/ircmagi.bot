# core.py
import socket
import random
import time
import sys
import re
import os
from datetime import datetime, timedelta

from conf import config_load

# ==============================
# Класс для парсинга префиксов IRC сообщений
# ==============================
class IRCPrefix:
    def __init__(self, raw_prefix: str):
        self.raw = raw_prefix # Полный префикс IRC сообщения
        self.nick = "" # Ник отправителя IRC сообщения  
        self.ident = "" # Идентификатор отправителя IRC сообщения
        self.host = "" # Хост отправителя IRC сообщения

        if "!" in self.raw and "@" in self.raw:
            nick_part, host_part = raw_prefix.split("@", 1)
            nick_ident = nick_part.split("!", 1)
            if len(nick_ident) == 2:
                self.nick = nick_ident[0]
                self.ident = nick_ident[1]
                self.host = host_part
            else:
                self.nick = nick_ident[0]
                self.ident = ""
                self.host = host_part
        elif "!" in self.raw:
            nick_rest = raw_prefix.split("!", 1)
            self.nick = nick_rest[0]
            self.ident = nick_rest[1]
            self.host = ""
        elif "@" in self.raw:
            nick_rest = raw_prefix.split("@", 1)
            self.nick = nick_rest[0]
            self.host = nick_rest[1]
            self.ident = ""
        else:
            self.nick = self.raw
            self.ident = ""
            self.host = ""

# ==============================
# Класс для парсинга IRC сообщений
# ==============================
class IRCMessage:
    def __init__(self, raw_line: str):
        self.raw: str = raw_line.strip() # Строка с полным сообщением
        self.prefix = IRCPrefix("") # Префикс сообщения
        self.command = "" # Команда IRC сообщения (например PRIVMSG)
        self.params = [] # Параметры IRC сообщения (например список каналов)
        self.trailing = "" # Трейлинг IRC сообщения (например сообщение)
        self._parse() # Парсинг сообщения

    def _parse(self):
        line = self.raw

        # Парсинг префикса
        prefix_match = re.match(r'^:(\S+) ', line)
        if prefix_match:
            prefix_str = prefix_match.group(1)
            self.prefix = IRCPrefix(prefix_str)
            line = line[len(prefix_match.group(0)):]

        # Команда — первое слово
        parts = line.split(" ", 1)
        self.command = parts[0]

        rest = parts[1] if len(parts) > 1 else ""

        # Разделение параметров и trailing
        if " :" in rest:
            params_part, trailing_part = rest.split(" :", 1)
            self.trailing = trailing_part
        else:
            params_part = rest
            self.trailing = ""

        self.params = params_part.split() if params_part else []

    def __repr__(self):
        return (
            f"<IRCMessage command={self.command} "
            f"prefix={{nick='{self.prefix.nick}', ident='{self.prefix.ident}', host='{self.prefix.host}'}} "
            f"params={self.params} trailing='{self.trailing}'>"
        )

# ==============================
# Класс для хранения контекста пользователей каналов
# ==============================
class IRCContext:
    """
    Хранит данные пользователей по каналам.
    Иерархия: channel -> nick -> {"user": str, "host": str}
    Данные берутся из ответа WHO (RPL_WHOREPLY 352).
    """

    def __init__(self):
        # channel (str) -> nick (str) -> {"user": str, "host": str}
        self._data: dict[str, dict[str, dict[str, str]]] = {}

    # ---------- Обновление ----------
    def update(self, channel: str, nick: str, user: str, host: str) -> None:
        """Добавить или обновить запись пользователя на канале."""
        if channel not in self._data:
            self._data[channel] = {}
        self._data[channel][nick] = {"user": user, "host": host}

    def ensure_nick(self, channel: str, nick: str) -> None:
        """
        Зарегистрировать ника на канале без данных user/host.
        Вызывается, например, при JOIN, пока WHO ещё не пришёл.
        """
        if channel not in self._data:
            self._data[channel] = {}
        if nick not in self._data[channel]:
            self._data[channel][nick] = {"user": "", "host": ""}

    # ---------- Получение ----------
    def get_host(self, nick: str, channel: str | None = None) -> str | None:
        """
        Возвращает хост пользователя.
        Если channel задан — ищет только на нём.
        Иначе — по всем каналам (первое совпадение).
        """
        if channel is not None:
            return self._data.get(channel, {}).get(nick, {}).get("host") or None

        for ch_data in self._data.values():
            if nick in ch_data:
                host = ch_data[nick].get("host")
                if host:
                    return host
        return None

    def get_user(self, nick: str, channel: str | None = None) -> str | None:
        """Аналогично get_host, но для ident (user)."""
        if channel is not None:
            return self._data.get(channel, {}).get(nick, {}).get("user") or None

        for ch_data in self._data.values():
            if nick in ch_data:
                user = ch_data[nick].get("user")
                if user:
                    return user
        return None

    def is_nick_present(self, nick: str, channel: str) -> bool:
        """Проверяет, зарегистрирован ли ник на канале (независимо от наличия user/host)."""
        return nick in self._data.get(channel, {})
    
    def get_entry(self, nick: str, channel: str | None = None) -> dict | None:
        """Возвращает полную запись {"user": ..., "host": ...} или None."""
        if channel is not None:
            entry = self._data.get(channel, {}).get(nick)
            # Убираем проверку на непустые user/host - возвращаем entry если ник есть
            return entry if entry else None
        
        for ch_data in self._data.values():
            if nick in ch_data:
                entry = ch_data[nick]
                # Здесь тоже убираем проверку, чтобы вернуть entry даже с пустыми данными
                return entry
        return None

    # ---------- Удаление / переименование ----------
    def remove_nick(self, channel: str, nick: str) -> None:
        """Удалить ника с конкретного канала (PART / QUIT)."""
        if channel in self._data:
            self._data[channel].pop(nick, None)
            if not self._data[channel]:
                del self._data[channel]

    def remove_nick_all(self, nick: str) -> None:
        """Удалить ника со всех каналов (QUIT)."""
        for channel in list(self._data.keys()):
            self._data[channel].pop(nick, None)
            if not self._data[channel]:
                del self._data[channel]

    def rename_nick(self, old_nick: str, new_nick: str) -> None:
        """Переименовать ника на всех каналах (событие NICK)."""
        for channel, nicks in self._data.items():
            if old_nick in nicks:
                nicks[new_nick] = nicks.pop(old_nick)

    def clear_channel(self, channel: str) -> None:
        """Удалить все данные канала (когда бот ушёл с канала)."""
        self._data.pop(channel, None)

    # ---------- Вспомогательные ----------
    def get_channel_nicks(self, channel: str) -> list[str]:
        """Список ников на канале."""
        return list(self._data.get(channel, {}).keys())

    def __repr__(self) -> str:
        total = sum(len(v) for v in self._data.values())
        return f"<IRCContext channels={len(self._data)} users={total}>"

class Bot:
    def __init__(self, config_path):
        self.config = config_load(config_path) # Загрузка конфигурации
        self.sock = None # Сокет для подключения к серверу
        self.bot_commset = {} # Словарь для хранения команд
        self.server_name = "" # Имя текущего сервера
        self.auth_rusnet = False # Авторизация на сервере RusNetNS
        self.who_request = False # Запрос на получение списка пользователей
        self.time_connect = 0.0 # Время подключения к серверу
        self.should_quit = False # Флаг для сигнализации о необходимости завершения
        self.current_server_index = 0
        self.current_server_info = None # {'host': ..., 'port': ..., 'pswd': ...}
        self.chans_joined = [] # Список каналов, к которым успешно подключились
        self.context = IRCContext()
        self.pending_joins = []      # Очередь каналов для отложенного входа
        self.last_join_time = 0.0    # Время последнего отправленного JOIN
        self.last_data_received = 0.0 # Время последнего получения данных от сервера

        # === Настройка логирования ===
        # Определяем путь к директории, где находится основной скрипт (main.py)
        # sys.argv[0] содержит путь к запущенному скрипту
        if getattr(sys, 'frozen', False): # Поддержка PyInstaller
            script_dir = os.path.dirname(sys.executable)
        else:
            script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
        
        self.log_dir = os.path.join(script_dir, "log")
        self.ensure_log_dir() # Создаем директорию, если её нет

        # Путь к файлу лога
        self.log_file_name = getattr(self.config, 'logf', "bot.log")  # Фолбэк, если не в конфиге
        self.log_file_path = os.path.join(self.log_dir, self.config.logf) \
                             if hasattr(self.config, 'logf') and self.config.logf \
                             else os.path.join(self.log_dir, "bot.log") # Фолбэк, если не указано в конфиге
        self.console_output = True # По умолчанию выводим в консоль

    @staticmethod
    def bot_quit(code=0):
        """Вспомогательный метод для выхода (не для вызова из команд напрямую)"""
        # В демоне sys.exit не завершает процесс, а просто выкидывает из bot.run()
        sys.exit(code)

    def on_exit(self):
        self.logwrite("[ ! ] Exiting...\n")
        self.config.save()

    def ensure_log_dir(self):
        """Проверяет наличие директории log и создает её при необходимости."""
        if not os.path.exists(self.log_dir):
            try:
                os.makedirs(self.log_dir)
                print(f"[LOG] Created log directory: {self.log_dir}")
            except OSError as e:
                print(f"[ERROR] Failed to create log directory '{self.log_dir}': {e}")
                # raise # Выбросить исключение для отладки

    def logwrite(self, entry, to_console=None):
        """
        Записывает строку в лог-файл и/или выводит в консоль.
        Добавляет временную метку.
        Проверяет размер файла и ротирует его при превышении 200 КБ.

        Args:
            entry (str): Сообщение для логирования.
            to_console (bool, optional): Флаг вывода в консоль.
                                        Если None (по умолчанию), используется self.console_output.
                                        Если True/False, переопределяет self.console_output для этой записи.
        """
        if not entry:
            return # Нечего записывать

        # Определяем, выводить ли в консоль
        # Приоритет: явный аргумент to_console > self.console_output > True (фолбэк)
        use_console = to_console if to_console is not None else getattr(self, 'console_output', True)

        # Вывод в консоль (если требуется)
        if use_console:
             # Простой print, можно добавить цвет или форматирование
             print(entry) 

        # === Проверка размера и ротация ===
        self._rotate_log()
        # ==================================

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Формат лога в файле может отличаться от консоли, добавим уровень, например [LOG]
        # Но для простоты оставим как есть, можно модифицировать позже
        log_line = f"[{timestamp}] {entry}\n" 

        try:
            with open(self.log_file_path, "a", encoding="utf-8") as log_file:
                log_file.write(log_line)
        except IOError as e:
            # Критично, если не можем писать в лог, но не останавливаем бота
            error_msg = f"[ERROR] Failed to write to log file '{self.log_file_path}': {e}"
            if use_console: # Пытаемся вывести ошибку логирования в консоль
                print(error_msg)
            # Можно также попытаться записать ошибку в отдельный файл или stderr
        except Exception as e:
            error_msg = f"[ERROR] Unexpected error while writing to log: {e}"
            if use_console:
                print(error_msg)

    def _rotate_log(self):
        """
        Проверяет размер текущего лог-файла.
        Если он больше 200 КБ, переименовывает его, добавляя дату/время,
        и создает новый пустой файл.
        """
        MAX_SIZE_BYTES = 200 * 1024 # 200 KB

        # Проверяем, существует ли файл и получаем его размер
        if os.path.exists(self.log_file_path):
            try:
                file_size = os.path.getsize(self.log_file_path)
            except OSError as e:
                print(f"[ERROR] Could not get size of log file '{self.log_file_path}': {e}")
                return # Не продолжаем, если не можем получить размер

            if file_size > MAX_SIZE_BYTES:
                # Генерируем новое имя файла с датой/временем
                # Используем путь к директории и базовое имя файла из конфига
                base_name = os.path.basename(self.log_file_path) # e.g., 'rizon.irc.log'
                dir_name = os.path.dirname(self.log_file_path)   # e.g., '/path/to/log'

                # Разделяем имя файла и расширение
                file_name_part, file_extension = os.path.splitext(base_name) # 'rizon.irc', '.log'

                # Добавляем дату/время к имени
                timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
                new_file_name = f"{file_name_part}_{timestamp_str}{file_extension}" # 'rizon.irc_20231027_153045.log'
                rotated_file_path = os.path.join(dir_name, new_file_name)

                try:
                    # Переименовываем текущий файл
                    os.rename(self.log_file_path, rotated_file_path)
                    print(f"[LOG] LOG file rotates: '{self.log_file_path}' -> '{rotated_file_path}'")
                    self.logwrite(f"[LOG]Log rotated to '{new_file_name}'") # Записываем в новый файл уведомление о ротации
                except OSError as e:
                    print(f"[ERROR] Failed to rotate log file '{self.log_file_path}' to '{rotated_file_path}': {e}")
                    # Если переименование не удалось, продолжаем писать в старый файл
        # Если файла нет, он будет создан при первой записи

    def uptime(self):
        if self.time_connect:
            uptime_seconds = time.time() - self.time_connect
            uptime_str = str(timedelta(seconds=int(uptime_seconds)))
            return f"{uptime_str} (since {datetime.fromtimestamp(self.time_connect).strftime('%Y-%m-%d %H:%M:%S')})"
        else:
            return "Unknown"

    def bot_command(self, name_or_list_of_names):
        """
        Декоратор для регистрации команд.
        Может принимать строку (одно имя команды) или список строк (имя + алиасы).
        """
        def decorator(func):
            # Проверяем, является ли аргумент списком (или другим итерируемым, кроме строки)
            # isinstance(name_or_list_of_names, str) важен, потому что строки тоже итерируемые
            if isinstance(name_or_list_of_names, str):
                # Если строка, регистрируем под одним именем
                names_to_register = [name_or_list_of_names]
            else:
                # Предполагаем, что это итерируемый объект (например, список)
                # Регистрируем под всеми указанными именами
                names_to_register = name_or_list_of_names

            # Проходим по списку имён и регистрируем функцию под каждым из них
            for name in names_to_register:
                self.bot_commset[name.lower()] = func # Приводим к нижнему регистру для единообразия

            return func
        return decorator
    
    def handle_command(self, msg):
        if not msg.trailing.startswith(self.config.csym):
            return
        # Разбиваем строку на команду и аргументы
        parts = msg.trailing[1:].split()
        if not parts:
            return
            
        cmd = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []
        
        # Ищем зарегистрированную команду
        if cmd in self.bot_commset:
            try:
                # Вызываем функцию с msg и аргументами
                result = self.bot_commset[cmd](msg, *args)
                if result is None or result is True:
                    self.logwrite(f"[ + ] {msg.prefix.nick} executed '{cmd}' with args: {args}")
                else:
                    self.logwrite(f"[ - ] {msg.prefix.nick} failed to execute '{cmd}'")
            except Exception as e:
                self.logwrite(f"[ERROR] Command '{cmd}' failed: {e}")

    def connect(self):
        """Подключение к серверу"""
        self.logwrite("[ + ] Connecting to server...")

        for idx, server_details in enumerate(self.config.servers):
            host = server_details['host']
            port = server_details['port']
            pswd = server_details.get('pswd', '') # Пароль может отсутствовать

            self.logwrite(f"[ + ] Attempting to connect to server {idx + 1}: {host}:{port}")

            try:
                if self.sock:
                    self.sock.close()
                    self.sock = None
                    self.logwrite("[ - ] Disconnected from previous server.")
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.sock.settimeout(10)
                self.sock.connect((host, port))
                self.sock.settimeout(1.0)
                self.current_server_index = idx
                self.current_server_info = server_details
                self.logwrite(f"[ + ] Successfully connected to {host}:{port}")
                self.time_connect = time.time()
                return True
            except socket.timeout:
                self.logwrite(f"[ ! ] Connection timeout when trying to connect to {host}:{port}")
            except Exception as e:
                self.logwrite(f"[ ! ] Connection error to {host}:{port} - {e}")

        self.logwrite("[ ! ] Failed to connect to any server in the list.")
        sys.exit(1)

    def send_low(self, message):
        if self.sock is None:
            self.logwrite("[ERR] Cannot quietly send: socket is not connected.")
            return
        # Отправка сообщения без записи в лог (для PING? PONG!)
        self.sock.sendall((message + "\r\n").encode('utf-8'))

    def send_raw(self, message):
        if self.sock is None:
            self.logwrite("[ERR] Cannot send message: socket is not connected.")
            return
        # Отправка сообщения с префиксом и переводом строки
        self.logwrite(f"[>>>] {message}")
        self.sock.sendall((message + "\r\n").encode('utf-8'))

    def send(self, command, *params):
        """
        Отправляет IRC-команду через сокет.
        Пример: bot.send("PRIVMSG", "#channel", ":Hello world")
        """
        trailing = ""
        if params and params[-1].startswith(":"):
            trailing = params[-1]
            params = params[:-1]

        if trailing:
            line = f"{command} {' '.join(params)} {trailing}"
        else:
            line = f"{command} {' '.join(params)}"
        try:
            if self.sock is None:
                self.logwrite(f"[ ! ] Cannot send message [{line}] : socket is not connected.")
                return
            self.logwrite(f"[>>>] {line}")
            self.sock.sendall((line + "\r\n").encode("utf-8"))
        except Exception as e:
            self.logwrite(f"[ERROR] Failed to send message: {e}")

    def reply(self, msg, text):
        """
        Отправляет ответ в тот же канал или приват, откуда пришло сообщение.
        """
        target = msg.params[0] if msg.params[0].startswith('#') else msg.prefix.nick
        self.send("PRIVMSG", target, f":{text}")

    def register(self):
        """Регистрация бота на сервере"""
        if self.current_server_info is not None:
            if self.current_server_info['pswd']: # Проверяем, не пустая ли строка
                self.send_raw(f"PASS {self.current_server_info['pswd']}")
                self.logwrite(f"[ + ] Sent PASS command for server {self.current_server_info['host']}:{self.current_server_info['port']}")
            else:
                self.logwrite(f"[ + ] No password required for server {self.current_server_info['host']}:{self.current_server_info['port']}. Skipping PASS command.")
        else:
            self.logwrite("[ ! ] Cannot register: current_server_info is not set.")
            # Логично завершить работу или вызвать connect, если это ошибка
            raise RuntimeError("current_server_info is not initialized before register() call.")

        self.send_raw(f"NICK {self.config.nick}")
        self.send_raw(f"USER {self.config.user} 0 * :{self.config.rnam}")

    def reconnect(self):
        """Переподключение"""
        self.logwrite("[ ! ] Lost connection. Reconnecting...")
        time.sleep(5)
        if self.sock is None:
            return
        self.sock.close()
        
        # Сброс состояния перед новым подключением
        self.pending_joins = []
        self.chans_joined = []
        self.context = IRCContext()
        
        self.connect()
        self.register()

    def handle_ctcp(self, msg):
        """Обработка CTCP-команд"""
        if not msg.trailing.startswith('\x01') or not msg.trailing.endswith('\x01'):
            return False
        ctcp_content = msg.trailing[1:-1]
        ctcp_parts = ctcp_content.split(" ", 1)
        ctcp_cmd = ctcp_parts[0].upper()
        ctcp_args = ctcp_parts[1] if len(ctcp_parts) > 1 else ""

        if ctcp_cmd == "VERSION": # CTCP VERSION
            self.send_raw(f"NOTICE {msg.prefix.nick} :\x01VERSION {self.config.dccv}\x01")
        elif ctcp_cmd == "PING": # CTCP PING
            self.send_raw(f"NOTICE {msg.prefix.nick} :\x01PING {ctcp_args}\x01")
        elif ctcp_cmd == "TIME": # CTCP TIME
            current_time = time.strftime("%c")
            self.send_raw(f"NOTICE {msg.prefix.nick} :\x01TIME {current_time}\x01")
        elif ctcp_cmd == "CLIENTINFO": # CTCP CLIENTINFO
            supported = "VERSION TIME PING CLIENTINFO"
            self.send_raw(f"NOTICE {msg.prefix.nick} :\x01CLIENTINFO {supported}\x01")
        else: # Unknown CTCP command
            self.logwrite(f"[CTCP] Unknown CTCP command: {ctcp_cmd}")
        return True

    def parse_message(self, msg):
        # PING/PONG
        if msg.command == "PING":
            ping_server = msg.params[0] if msg.params else ""
            self.send_low(f"PONG {ping_server}")

        if msg.command == "001": # RPL_WELCOME
            self.server_name = msg.prefix.nick
            self.logwrite(f"[ + ] Server name set to {self.server_name}")

        # RusNet server detection
        if msg.command == '020' and 'rusnet' in msg.trailing.lower():
            self.auth_rusnet: bool = True
            self.send_raw(f"MODE {self.config.nick} +ix")
            self.logwrite("[ i ] RusNet server detected. ")

        # Parse 433 ERR_NICKNAMEINUSE
        if msg.command == "433":
            new_nick = f"{self.config.nick}_{random.randint(1000, 9999)}"
            self.config.nick = new_nick
            self.send_raw(f"NICK {self.config.nick}")

        # Parse 375 RPL_MOTDSTART
        if msg.command == "375":
            self.logwrite(f"[ + ] Receiving MOTD from {self.server_name} ...") # получаем приветствие сервера

        # Parse 376 RPL_ENDOFMOTD or 422 ERR_NOMOTD
        if msg.command in ("376", "422"):
            if self.config.nspw:
                self.logwrite("[ + ] Authenticating via NickServ...")
                if self.auth_rusnet:
                    self.send_raw(f"Nickserv :IDENTIFY {self.config.nspw}")
                else:
                    self.send_raw(f"PRIVMSG Nickserv :IDENTIFY {self.config.nspw}")

            self.logwrite("[ + ] Scheduling JOIN to channels...")
            # Вместо цикла со sleep, просто заполняем очередь
            self.pending_joins = list(self.config.chan)
            self.last_join_time = 0.0  # Разрешаем первый JOIN отправиться сразу

        # Success auth
        if msg.command == "NOTICE" and msg.prefix.nick == "NickServ":
            if any(word in msg.trailing.lower() for word in ["identified", "accepted"]):
                self.logwrite("[ + ] NickServ auth passed successfully")

        # Parse JOIN
        if msg.command == "JOIN":
            channel = msg.params[0].lstrip(":")
            nick = msg.prefix.nick
            self.context.ensure_nick(channel, nick)
            # Запрашиваем WHO по каналу и нику для более надежного ответа
            self.send_raw(f"WHO {channel} {nick}")

        # Parse 352 RPL_WHOREPLY
        if msg.command == "352" and len(msg.params) >= 6:
            channel = msg.params[1]
            user    = msg.params[2]
            host    = msg.params[3]
            nick    = msg.params[5]
            
            # Проверяем, есть ли уже запись
            existing = self.context.get_entry(nick, channel)
            if existing:
                self.logwrite(f"[WHO] Updating {nick} on {channel}: {user}@{host}")
            else:
                self.logwrite(f"[WHO] Adding {nick} on {channel}: {user}@{host}")
            
            self.context.update(channel, nick, user, host)

        # Parse 315 RPL_ENDOFWHO — конец пачки WHO-ответов
        if msg.command == "315":
            self.who_request = False
            self.logwrite("[ + ] WHO request completed.")

        # Parse 353 RPL_NAMREPLY
        if msg.command == "353":
            self.logwrite(f"[ + ] Obtaining channel {msg.params[2]} nicks...")

        # Parse 366 RPL_ENDOFNAMES
        if msg.command == "366":
            channel = msg.params[1]  # Второй параметр — это имя канала
            if channel not in self.chans_joined:
                self.chans_joined.append(channel)
                self.logwrite(f"[ + ] Channel {channel} joined.")
            # Запрашиваем WHO, чтобы узнать user/host всех присутствующих
            self.send_raw(f"WHO {channel}")
            self.who_request = True

        # Parse 403 ERR_NOSUCHCHANNEL
        if msg.command == "403":
            self.logwrite(f"[ ! ] Channel {msg.params[0]} does not exist (403 ERR_NOSUCHCHANNEL)")
            if self.auth_rusnet:
                self.send_raw(f"ChanServ :OP {msg.params[0]}")
            else:
                self.send_raw(f"PRIVMSG ChanServ :OP {msg.params[0]}")

        # Parse 405 ERR_TOOMANYCHANNELS
        if msg.command == "405":
            self.logwrite(f"[ ! ] You have joined too many channels (405 ERR_TOOMANYCHANNELS)")

        # Parse 465 ERR_YOUREBANNEDCREEP
        if msg.command == "465":
            self.logwrite(f"[ ! ] You are banned from this server (465 ERR_YOUREBANNEDCREEP)")
            self.logwrite(f"[ ! ] Got K-Line from {msg.prefix.nick}. Exiting...")
            self.bot_quit()

        # Parse 471 ERR_CHANNELISFULL
        if msg.command == "471":
            self.logwrite(f"[ ! ] Channel {msg.params[0]} is full (471 ERR_CHANNELISFULL)")

        # Parse 472 ERR_UNKNOWNMODE
        if msg.command == "472":
            self.logwrite(f"[ ! ] Unknown command {msg.params[0]} (472 ERR_UNKNOWNMODE)")

        # Parse 473 ERR_INVITEONLYCHAN
        if msg.command == "473":
            self.logwrite(f"[ ! ] Channel {msg.params[0]} is invite-only (473 ERR_INVITEONLYCHAN)")

        # Parse 474 ERR_BANNEDFROMCHAN
        if msg.command == "474":
            self.logwrite(f"[ ! ] You are banned from channel {msg.params[0]} (474 ERR_BANNEDFROMCHAN)")
            if self.auth_rusnet:
                self.send_raw(f"ChanServ :UNBAN {msg.params[0]}")
            else:
                self.send_raw(f"PRIVMSG ChanServ :UNBAN {msg.params[0]}")

        # Parse 475 ERR_BADCHANNELKEY
        if msg.command == "475":
            self.logwrite(f"[ ! ] Bad channel key for channel {msg.params[0]} (475 ERR_BADCHANNELKEY)")

        # Parse 479 ERR_BADCHANNAME
        if msg.command == "479":
            self.logwrite(f"[ ! ] Erroneus channel name {msg.params[0]} (479 ERR_BADCHANNAME)")

        # Parse PART command
        if msg.command == "PART":
            channel = msg.params[0]
            nick = msg.prefix.nick
            self.context.remove_nick(channel, nick)
            if nick == self.config.nick and channel in self.chans_joined:
                self.chans_joined.remove(channel)
                self.context.clear_channel(channel)
                self.logwrite(f"[ - ] Left channel {channel}")

        # Parse QUIT
        if msg.command == "QUIT":
            self.context.remove_nick_all(msg.prefix.nick)

        # Parse NICK
        if msg.command == "NICK":
            old_nick = msg.prefix.nick
            new_nick = msg.trailing.lstrip(":") if msg.trailing else msg.params[0]
            self.context.rename_nick(old_nick, new_nick)
            # Если сам бот сменил ник — обновим config.nick
            if old_nick == self.config.nick:
                self.config.nick = new_nick

        # Bot command handling
        if msg.command == "PRIVMSG":
            if self.handle_ctcp(msg):
                return # CTCP handled, дальше не обрабатывать
            self.logwrite(f"[<<<] <{msg.prefix.nick}> 🠮 <{msg.params[0]}>:{msg.trailing}")
            if msg.trailing.startswith(self.config.csym):
                self.logwrite(f"[ 🠳 ] {msg.prefix.nick} sent command: {msg.trailing}")
                self.handle_command(msg)

    def run(self):
        """Основной цикл работы бота"""
        self.connect()
        self.register()

        while not self.should_quit: # Проверяем флаг
            try:
                if self.sock is None:
                    self.logwrite("[ ! ] Cannot receive message: socket is not connected.")
                    if not self.should_quit: # Проверить снова перед reconnect
                        self.reconnect()
                    continue
                data = self.sock.recv(4096).decode("utf-8", errors="ignore")
                self.last_data_received = time.time() # Обновляем время получения данных

                if self.should_quit:
                    break # Проверить флаг сразу после recv

                if not data:
                    self.logwrite("[ ! ] Received empty data, server likely closed connection.")
                    if not self.should_quit: # Проверить снова перед reconnect
                        self.reconnect()
                    continue

                lines = data.strip().split("\r\n")
                for line in lines:
                    if self.should_quit: # Проверить внутри обработки строк тоже
                        break
                    msg = IRCMessage(line)
                    if not 'PING' in msg.command:
                        if self.config.lraw:
                            self.logwrite(f"[ ⇩ ] {line}")
                    self.parse_message(msg)

                if self.pending_joins and (time.time() - self.last_join_time >= 2.0):
                    chan = self.pending_joins.pop(0)
                    self.send_raw(f"JOIN {chan}")
                    self.last_join_time = time.time()

            except socket.timeout:
                # Проверить флаг и выйти, если установлен
                if self.should_quit:
                    break

                # Отправляем PING, если давно не было данных (больше 120 секунд)
                if time.time() - self.last_data_received > 120:
                    self.send_raw(f"PING {self.server_name}")
                    self.last_data_received = time.time() # Сбрасываем таймер, чтобы не спам

                # === Обработка отложенных JOIN (при таймауте сокета) ===
                if self.pending_joins and (time.time() - self.last_join_time >= 2.0):
                    chan = self.pending_joins.pop(0)
                    self.send_raw(f"JOIN {chan}")
                    self.last_join_time = time.time()

                continue

            except KeyboardInterrupt:
                self.logwrite("\n[ i ] Shutting down gracefully...")
                self.shutdown() # Вызов shutdown при KeyboardInterrupt
                break # Выйти из цикла

            except Exception as e:
                self.logwrite(f"[ERROR] Critical error: {e}")
                # Не вызываем sys.exit здесь, если хотим управлять через shutdown
                # Если это критическая ошибка, можно установить флаг и выйти
                # или решить, стоит ли переподключаться.
                # Для простоты, можно вызвать shutdown и выйти:
                self.shutdown()
                break # Выйти из цикла

        # Закрытие сокета в любом случае при выходе из цикла
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass # Игнорировать ошибки при закрытии
            self.sock = None
        self.logwrite("[ - ] Bot run loop ended.")

    def shutdown(self):
        """Метод для явного завершения работы бота."""
        self.logwrite("[ i ] Shutdown signal received.")
        self.should_quit = True # Установить флаг для выхода из run()
        # Закрытие сокета может помочь выйти из recv раньше
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass # Игнорировать ошибки при shutdown
        # Вызов on_exit для сохранения конфига и прочих действий
        self.on_exit()

    # Метод __del__ можно оставить как резервное средство,
    # но основное завершение должно происходить через shutdown
    def __del__(self):
        """Закрытие соединения при удалении объекта."""
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            finally:
                self.sock.close()
                self.sock = None
