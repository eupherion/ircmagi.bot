# comm.py
import re
import time
import shlex
import socket
import ipaddress
import maxminddb
from quot import Quotes

DB_PATH = './qdb/GeoLite2-City.mmdb'

def get_ip_info(host_or_ip, db_path=DB_PATH):
    try:
        addr = ipaddress.ip_address(host_or_ip)
    except ValueError:
        try:
            resolved_ip = socket.gethostbyname(host_or_ip)
            addr = ipaddress.ip_address(resolved_ip)
        except (socket.gaierror, ValueError):
            return None

    try:
        with maxminddb.open_database(db_path) as reader:
            record = reader.get(addr)
    except FileNotFoundError:
        return None
    except Exception:
        return None

    if record is None or not isinstance(record, dict):
        return [None, None, None, None]

    city        = record.get('city', {}).get('names', {}).get('en')          # type: ignore
    region      = record.get('subdivisions', [{}])[0].get('names', {}).get('en')  # type: ignore
    country     = record.get('country', {}).get('names', {}).get('en')       # type: ignore
    country_iso = record.get('country', {}).get('iso_code')                  # type: ignore

    return [city, region, country, country_iso]

def _looks_like_ip_or_host(s: str) -> bool:
    """
    Грубая проверка: выглядит ли строка как IP-адрес или доменное имя.
    - IP: валидный адрес (v4/v6)
    - Домен: содержит точку, состоит из допустимых символов, не начинается с '#'/'!'/'@'
    """
    if not s:
        return False
    # Отсекаем заведомо не-хосты (ники IRC не должны содержать точку как первый символ и т.п.)
    if s[0] in ('#', '!', '@', '+', '%'):
        return False
    # Проверка на IP
    try:
        ipaddress.ip_address(s)
        return True
    except ValueError:
        pass
    # Проверка на домен: хотя бы одна точка и допустимые символы
    if '.' not in s:
        return False
    # Разрешаем буквы, цифры, дефис, точку, IDN (punycode уже может быть в виде xn--...)
    return bool(re.match(r'^[A-Za-z0-9._-]+$', s))

def load_commands(bot):
    """
    Функция для регистрации команд бота.
    Принимает экземпляр Bot и регистрирует на нём команды через декораторы.
    """
    quotes_db = Quotes()


    @bot.bot_command(['q', 'й'])
    def cmd_q(msg, *args):
        """Выводит цитату по выражению или id, без аргументов выводит рандомную"""

        if not args:
            # Получить случайную цитату
            quote = quotes_db.get_random_quote()
            qdb_size = len(quotes_db.quotes_array)
            if quote:
                quote_date = quote['date-posted'] if quote['date-posted'] is not None else 'дата утеряна'
                last_quote_id = quotes_db.quotes_array[-1]['id'] if qdb_size > 0 else 0
                bot.reply(msg, f"[{quote['id']}/{last_quote_id}] {quote['text']} ({quote['posted-by']}, {quote_date})")
                return True
            else:
                bot.reply(msg, f"База цитат пуста")
                return False

        # Объединяем аргументы обратно в строку
        full_query = ' '.join(args)

        try:
            # Разбиваем строку с учётом кавычек
            parts = shlex.split(full_query)
        except ValueError:
            # Если кавычки не закрыты — возвращаем всю строку как токен
            token = full_query
            selector = None
        else:
            if not parts:
                token = ""
                selector = None
            elif len(parts) == 1:
                # Один элемент — это токен
                token = parts[0]
                selector = None
            else:
                # Последний элемент может быть селектором, если это число
                last_part = parts[-1]
                if last_part.isdigit():
                    selector = int(last_part)
                    token = ' '.join(parts[:-1])  # всё остальное — токен
                else:
                    # последний элемент — часть токена
                    token = ' '.join(parts)
                    selector = None

        # Теперь у нас есть token и selector (или None)
        results = quotes_db.search_by_token(token)
        if results:
            if selector:
                if selector > len(results):
                    bot.reply(msg, f"Выбрано {selector}, это больше чем цитат по запросу '{token}', всего их {len(results)}")
                    return False
                if selector < 1:
                    bot.reply(msg, f"Выбор {selector} за пределами диапазона, минимальный - 1")
                    return False
                else:
                    quote = results[selector - 1]
            else:
                quote = results[0]

            quote_selected = selector if selector is not None else 1
            quote_date = quote['date-posted'] if quote['date-posted'] is not None else 'дата утеряна'
            bot.reply(msg, f"[{quote_selected}/{len(results)}] {quote['text']} ({quote['posted-by']}, id:{quote['id']}, {quote_date})")
            return True
        else:
            bot.reply(msg, f"Нет цитат по запросу: {token}")
        return True
    
    @bot.bot_command(['aq', 'фй'])
    def cmd_aq(msg, *args):
        """Добавляет цитату в базу"""
        if args:
            if len(args) >= 2:
                quote_text = ' '.join(args)
                posted_by = msg.prefix.nick
                new_quote = quotes_db.add_quote(posted_by, quote_text)
                if new_quote:
                    new_quote_trunc = new_quote['text'][:50] + '...' if len(new_quote['text']) > 50 else new_quote['text']
                    bot.reply(msg, f"Цитата добавлена: {new_quote_trunc} ({new_quote['posted-by']}, id:{new_quote['id']})")
    
    @bot.bot_command(['dq', 'вй'])
    def cmd_dq(msg, *args):
        """Удаляет цитату из базы по id"""
        if not msg.prefix.nick in bot.config.admi:
            # bot.reply(msg, f"Команда 'dq' только для админов бота!")
            return False
        else:
            if args:
                if args[0].isdigit():
                    quote_id = int(args[0])
                    if quotes_db.delete_quote(quote_id):
                        bot.reply(msg, f"Цитата с id {quote_id} удалена")
                    else:
                        bot.reply(msg, f"Цитата с id {quote_id} не найдена")

    @bot.bot_command(['ql', 'йд'])
    def cmd_ql(msg, *args):
        """Выводит последнюю цитату по порядку в базе"""
        if not args:
            if quotes_db.quotes_array:
                quote = quotes_db.quotes_array[-1]
                quote_date = quote['date-posted'] if quote['date-posted'] is not None else 'дата утеряна'
                bot.reply(msg, f"[{quote['id']}] {quote['text']} ({quote['posted-by']}, {quote_date})")
                return True
            else:
                bot.reply(msg, "База цитат пуста")
                return False
        else:
            bot.reply(msg, f"Usage: {bot.config.csym}ql")
            return False
        
    @bot.bot_command('qdb')
    def cmd_qdb(msg, *args):
        """Выводит количество цитат в базе"""
        if not args:
            quotesdb_size = len(quotes_db.quotes_array)
            last_quote_id = quotes_db.quotes_array[-1]['id'] if quotesdb_size > 0 else 0
            removed_count = last_quote_id - quotesdb_size
            bot.reply(msg, f"Всего цитат в базе: {quotesdb_size}, id последней: {last_quote_id}, вычищено цитат: {removed_count}")
            return True
        else:
            bot.reply(msg, f"Usage: {bot.config.csym}qdb")
            return False
        
    @bot.bot_command('qld')
    def cmd_qld(msg, *args):
        """Выводит последнюю цитату по дате в базе"""
        if not args:
            if quotes_db.get_latest_quote():
                last_quote = quotes_db.get_latest_quote()
                if last_quote:
                    if last_quote['date-posted']:
                        bot.reply(msg, f"[{last_quote['id']}/{len(quotes_db.quotes_array)}] {last_quote['text']} ({last_quote['posted-by']}, {last_quote['date-posted']})")
                        return True
                else:
                    bot.reply(msg, "База цитат пуста")
                    return False
                
    @bot.bot_command('bkp')
    def cmd_bkp(msg, *args):
        """Создаёт бэкап базы цитат в директории бота"""
        if not msg.prefix.nick in bot.config.admi:
            # bot.reply(msg, f"Команда только для админов бота!")
            return False
        else:
            if not args:
                if quotes_db.backup_quotes():
                    backup_path = quotes_db.backup_quotes()
                    bot.reply(msg, f"Создан бэкап базы цитат: {backup_path}")
                    return True
                else:
                    bot.reply(msg, f"Ошибка бэкапа базы цитат")
                    return False

    @bot.bot_command(['loc', 'лок'])
    def cmd_loc(msg, *args):
        """
        Возвращает геолокацию пользователя.
        Без аргументов — локация отправителя команды.
        С аргументом <nick|ip|host> — локация указанного ника/хоста.
        """
        target_nick: str | None = None
        host_to_resolve: str | None = None
        query_arg: str | None = None

        # --- Определяем, что резолвить ---
        if not args:
            sender_nick = msg.prefix.nick
            channel = msg.params[0] if msg.params and msg.params[0].startswith('#') else None
            
            # Проверяем присутствие ника в контексте
            if not bot.context.is_nick_present(sender_nick, channel):
                # Если ника нет в контексте, запрашиваем WHO для всего канала
                bot.send_raw(f"WHO {channel}")
                bot.reply(msg, f"Получаю информацию о {sender_nick}, повторите команду через секунду")
                return False
            
            host_to_resolve = bot.context.get_host(sender_nick, channel)
            if not host_to_resolve:
                bot.reply(msg, f"Не удалось определить хост для {sender_nick} (попробуйте позже)")
                return False
            target_nick = sender_nick

        else:
            query_arg = args[0]

            channel = msg.params[0] if msg.params and msg.params[0].startswith('#') else None
            ctx_host = bot.context.get_host(query_arg, channel)

            if ctx_host:
                target_nick = query_arg
                host_to_resolve = ctx_host
            else:
                # Проверка на None перед вызовом функции
                if query_arg is None:
                    bot.reply(msg, "Неизвестный ник и не похоже на IP/домен")
                    return False
                    
                looks_like_host = _looks_like_ip_or_host(query_arg)
                if not looks_like_host:
                    bot.reply(msg, f"Неизвестный ник '{query_arg}' и не похоже на IP/домен")
                    return False
                host_to_resolve = query_arg
                target_nick = query_arg

        if not host_to_resolve:
            bot.reply(msg, "Не удалось определить целевой хост")
            return False

        # --- Запрос к GeoIP ---
        info = get_ip_info(host_to_resolve)
        if info is None:
            bot.reply(msg, f"Не удалось определить локацию для {host_to_resolve}")
            return False

        city, region, country, country_iso = info

        if not any([city, region, country]):
            bot.reply(msg, f"Локация для {host_to_resolve} не определена")
            return False

        # --- Формируем читаемый ответ ---
        # Явно приводим к str, чтобы Pylance не ругался
        city_str = str(city) if city else None
        region_str = str(region) if region else None
        country_str = str(country) if country else None
        
        parts: list[str] = [p for p in (city_str, region_str, country_str) if p]
        location_str = ", ".join(parts)
        cc_tag = f" [{country_iso}]" if country_iso else ""

        # Определяем, что показывать в ответе
        if query_arg and target_nick == query_arg and not _looks_like_ip_or_host(query_arg):
            display = target_nick
        else:
            display = host_to_resolve
            
        bot.reply(msg, f"{display}: {location_str}{cc_tag}")
        return True

    @bot.bot_command('join') # admin only
    def cmd_join(msg, *args):
        """Join - joins a channel."""
        if not msg.prefix.nick in bot.config.admi:
            # bot.reply(msg, f"Команда только для админов бота!")
            return False
        target = msg.params[0] if msg.params[0].startswith('#') else msg.prefix.nick
        if not args:
            bot.send("PRIVMSG", target, f":Usage: {bot.config.csym}join <channel>")
            bot.logwrite(f"[CMD] {msg.prefix.nick} requested usage for 'join' in {target}")
            return False
        else:
            chan_to_join = args[0]
            if not chan_to_join in bot.chans_joined:
                bot.send("JOIN", chan_to_join)
                bot.logwrite(f"[CMD] {msg.prefix.nick} used 'join' to join {chan_to_join}")
                bot.reply(msg, f"\x01ACTION joined {chan_to_join}\x01")
                return True
            else:
                bot.reply(msg, f"Channel {chan_to_join} is already joined!")
                bot.logwrite(f"[CMD] Nothing to execute: channel already joined")
                return False

    @bot.bot_command('part') # admin only
    def cmd_part(msg, *args):
        """Part - part a channel."""
        target = msg.params[0] if msg.params[0].startswith('#') else msg.prefix.nick
        if not msg.prefix.nick in bot.config.admi:
            # bot.reply(msg, f"Команда только для админов бота!")
            return False
        if not args:
            if target.startswith('#'):
                bot.send("PART", target)
                bot.logwrite(f"[CMD] {msg.prefix.nick} used 'part' to leave {target}")
            else:
                bot.send("PRIVMSG", target, f":Usage: {bot.config.csym}part <channel>")
                bot.logwrite(f"[CMD] {msg.prefix.nick} requested usage for 'part' in {target}")
            return True
        else:
            channel_to_part = args[0]
            if channel_to_part in bot.chans_joined:
                bot.send("PART", channel_to_part)
                bot.logwrite(f"[CMD] {msg.prefix.nick} used 'part' to leave {channel_to_part}")
                bot.reply(msg, f"\x01ACTION parted {channel_to_part}\x01")
                return True
            else:
                bot.reply(msg, f"Channel {channel_to_part} is not joined!")
                return True
        
    @bot.bot_command('chan') # admin only
    def cmd_chan(msg, *args):
        """Shows joined channels."""
        if not msg.prefix.nick in bot.config.admi:
            # bot.reply(msg, f"Команда только для админов бота!")
            return False
        if not args:
            chan_str = ' '.join(bot.chans_joined)
            bot.reply(msg, f"Joined channels: {chan_str}")
            return True
        else:
            bot.reply(msg, f"This command has no args")
            return False
        
    @bot.bot_command('rawlog') # Переключение логирования IRC raw сообщений
    def cmd_rawlog(msg, *args):
        """Switches raw logging on/off."""
        if not msg.prefix.nick in bot.config.admi:
            return False
        if not args:
            if bot.config.lraw:
                bot.reply(msg, "Raw logging is on")
                return True
            else:
                bot.reply(msg, "Raw logging is off")
                return True
        if args[0].lower() == 'on':
            if not bot.config.lraw:
                bot.config.lraw = True
                bot.logwrite(f"[CMD] {msg.prefix.nick} switched raw logging on")
                bot.reply(msg, "Raw logging is now on")
                return True
            else:
                bot.reply(msg, "Raw logging is already on")
                return False
        if args[0].lower() == 'off':
            if bot.config.lraw:
                bot.config.lraw = False
                bot.logwrite(f"[CMD] {msg.prefix.nick} switched raw logging off")
                bot.reply(msg, "Raw logging is now off")
                return True
            else:
                bot.reply(msg, "Raw logging is already off")
                return False

    @bot.bot_command('uptime') # uptime соединения бота
    def cmd_uptime(msg, *args):
        if not args:
            bot.reply(msg, f"Uptime: {bot.uptime()}")
            return True
        else:
            bot.reply(msg, f"This command has no args")
            return False

    @bot.bot_command('quit') # Команда quit, только для админов бота
    def cmd_quit(msg, *args):
        """Quit - quits the bot."""
        if not msg.prefix.nick in bot.config.admi:
            return False
        bot.logwrite(f"[CMD] {msg.prefix.nick} used 'quit' in {msg.params[0]}")
        reason = ' '.join(args) if args else 'By request'
        bot.reply(msg, f"\x01ACTION leaving the chat: {reason}\x01")
        bot.send("QUIT", f":{reason}")
        bot.bot_quit()

    @bot.bot_command('help') # Команда help, показывает доступные команды
    def cmd_help(msg, *args):
        """Help - shows available commands."""
        if not msg.prefix.nick in bot.config.admi:
            help_messages = ['!q - рандомная цитата', '!q <фраза> или !q <id> - цитата по фразе или id', 
                             '!q <фраза> <n> - вывод n цитаты из найденных по фразе <фраза>',
                             '!ql - последняя цитата', '!aq <цитата> - добавить цитату']
            for message in help_messages:
                bot.send("PRIVMSG", msg.prefix.nick, f":{message}")
                time.sleep(0.5)
            return True

        bot.logwrite(f"[CMD] {msg.prefix.nick} used 'help' command")
        
        if not args:
            all_string = ", ".join(bot.bot_commset.keys())
            bot.reply(msg, f"Commands: {all_string}")
            return True
        else:
            command_name = args[0].lower()
            if command_name in bot.bot_commset:
                func = bot.bot_commset[command_name]
                description = (
                    ' '.join(func.__doc__.strip().splitlines())
                    if func.__doc__
                    else f"No description available for '{command_name}'"
                )
                bot.reply(msg, f"{command_name}: {description}")
                return True
            else:
                bot.reply(msg, f"Command '{command_name}' not found.")
                return False
                
    @bot.bot_command('say') # admin only
    def cmd_say(msg, *args):
        """Say - sends a message to the channel or user."""
        if not msg.prefix.nick in bot.config.admi:
            return False
        target = msg.params[0] if msg.params[0].startswith('#') else msg.prefix.nick
        if not args:
            bot.send("PRIVMSG", target, f":Usage: {bot.config.csym}say <message>")
            bot.logwrite(f"[CMD] {msg.prefix.nick} requested usage for 'say' in {target}")
            return False
        message_to_send = ' '.join(args)
        bot.send("PRIVMSG", target, f":{message_to_send}")
        bot.logwrite(f"[CMD] {msg.prefix.nick} used 'say' in {target}: {message_to_send}")
        return True    