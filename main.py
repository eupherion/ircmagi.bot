#!/usr/bin/env python3
import sys
import os
import atexit
import daemon
from daemon import pidfile
from core import Bot
import comm

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    # Определяем базовое имя конфига
    config_path = sys.argv[1] if len(sys.argv) > 1 else "./cfg/conf.toml"

    # Если указано имя без расширения, добавляем .toml
    if not config_path.endswith(".toml"):
        config_path += ".toml"

    # Проверяем существование
    if not os.path.isfile(config_path):
        print(f"[!] Config file {config_path} not found!")
        sys.exit(1)

    bot_temp = Bot(config_path)
    comm.load_commands(bot_temp)
    print("[i] Available commands:", list(bot_temp.bot_commset.keys()))

    bot_temp.config.print_config()

    if not bot_temp.config.servers:
        bot_temp.logwrite("[ ! ] No servers configured. Exiting.")
        sys.exit(1)

    if not bot_temp.config.daemon:
        bot = Bot(config_path)
        comm.load_commands(bot)
        try:
            bot.run() # Теперь run возвращает управление при выходе
        except KeyboardInterrupt:
            # Обработка KeyboardInterrupt возможна и тут,
            # но лучше сделать это внутри run()
            print("\n[ i ] Caught KeyboardInterrupt in main, shutting down...") # Вывод в консоль
            bot.shutdown() # Вызвать явное завершение
        except SystemExit:
            # sys.exit был вызван внутри run (например, ошибка)
            # или явно, просто логируем, если нужно.
            bot.logwrite("[ ! ] SystemExit caught in main.")
            # bot.on_exit() уже мог быть вызван через atexit или shutdown
        finally:
            # Убедиться, что on_exit вызывается хотя бы раз при нормальном завершении
            # bot.on_exit() # Это может вызвать дублирование, если shutdown уже вызвал on_exit
            pass
        sys.exit(0) # Завершить процесс
    else:
                # Определяем путь к PID-файлу
        pidfile_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot.pid")

        # Демонизируем и запускаем бота уже в фоне
        print(f"[ i ] Forking bot into background...\n[ i ] PID file: {pidfile_path}")
        with daemon.DaemonContext(
            working_directory=os.path.dirname(os.path.abspath(__file__)),
            pidfile=pidfile.TimeoutPIDLockFile(pidfile_path)
            ):
            bot = Bot(config_path)
            atexit.register(bot.on_exit) # Вызываем on_exit() при завершении работы демона
            comm.load_commands(bot)
            bot.run() # В демоне run тоже должен корректно завершаться, например, по сигналу



