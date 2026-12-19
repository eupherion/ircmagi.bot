# conf.py
import toml
import os

class Config:
    def __init__(self, config_dict, config_path):
        self.config_path = config_path
        servers_list = config_dict.get("ircServer", [])
        self.servers = []
        for server_entry in servers_list:
            host = server_entry.get("ircServerHost")
            port = server_entry.get("ircServerPort")
            pswd = server_entry.get("ircServerPass") or "" # пароль может быть уникальным для сервера
            if host and port:
                self.servers.append({'host': host, 'port': int(port), 'pswd': pswd})
            else:
                print(f"[ERR] Invalid server entry in config, missing host or port: {server_entry}")

        self.user = config_dict.get("ircClient", {}).get("ircBotUser")
        self.nick = config_dict.get("ircClient", {}).get("ircBotNick")
        self.rnam = config_dict.get("ircClient", {}).get("ircBotRnam")
        self.nspw = config_dict.get("ircClient", {}).get("ircBotNspw")       
        self.acon = config_dict.get("ircClient", {}).get("ircBotAcon")
        self.csym = config_dict.get("ircClient", {}).get("ircBotCsym")
        self.dccv = config_dict.get("ircClient", {}).get("ircBotDccv")
        self.chan = config_dict.get("ircClient", {}).get("ircBotChan", [])
        self.admi = config_dict.get("ircClient", {}).get("ircBotAdmi", [])
        self.logf = config_dict.get("ircClient", {}).get("ircBotLogs", "bot.log")
        self.lraw = config_dict.get("ircClient", {}).get("ircRawLogs", False)
        self.daemon = config_dict.get("ircClient", {}).get("daemonMode", True)

    def save(self, save_path=None):
        """Сохраняет текущие значения конфига в файл"""
        servers_toml = [
            {"ircServerHost": s["host"], "ircServerPort": s["port"], "ircServerPass": s["pswd"]}
            for s in self.servers
        ]
        data = {
            "ircServer": servers_toml,
            "ircClient": {
                "ircBotUser": self.user,
                "ircBotNick": self.nick,
                "ircBotRnam": self.rnam,
                "ircBotNspw": self.nspw,
                "ircBotAcon": self.acon,
                "ircBotCsym": self.csym,
                "ircBotDccv": self.dccv,
                "ircBotChan": self.chan,
                "ircBotAdmi": self.admi,
                "ircBotLogs": self.logf,
                "ircRawLogs": self.lraw,
                "daemonMode": self.daemon,
            }
        }

        # Если save_path не передан, используем путь по умолчанию
        save_path = save_path or self.config_path

        with open(save_path, "w") as f:
            toml.dump(data, f)

        print(f"[CFG] Saving config to {save_path}")

    def print_config(self):
        # Максимальная длина строки до двоеточия
        max_key_length = max(
            len("Host"),
            len("Port"),
            len("Password"),
            len("User"),
            len("Nickname"),
            len("Real Name"),
            len("Nickserv Password"),
            len("Auto Connect"),
            len("Command Symbol"),
            len("DCC Version"),
            len("Channels"),
            len("Admins"),
            len("Log file"),
            len("Raw Logs"),
            len("Daemon mode"),
        )

        print("=== IRC Servers Configuration ===")
        if not self.servers:
             print(f"{'No servers configured':<{max_key_length}}")
        else:
            for i, server in enumerate(self.servers):
                print(f"Server #{i+1}: {server['host']}:{server['port']} ({'with PASS' if server.get('pswd') else 'no PASS'})")

        print("\n=== IRC Client Configuration ===")
        print(f"{'User':<{max_key_length}}: {self.user}")
        print(f"{'Nickname':<{max_key_length}}: {self.nick}")
        print(f"{'Real Name':<{max_key_length}}: {self.rnam}")
        print(f"{'Nickserv Password':<{max_key_length}}: {self.nspw}")
        print(f"{'Auto Connect':<{max_key_length}}: {self.acon}")
        print(f"{'Command Symbol':<{max_key_length}}: {self.csym}")
        print(f"{'DCC Version':<{max_key_length}}: {self.dccv}")
        print(f"{'Channels':<{max_key_length}}: {self.chan}")
        print(f"{'Admins':<{max_key_length}}: {self.admi}")
        print(f"{'Log file':<{max_key_length}}: {self.logf}")
        print(f"{'Raw Logs':<{max_key_length}}: {self.lraw}")
        print(f"{'Daemon mode':<{max_key_length}}: {self.daemon}")

# Дополнительный метод для получения списка серверов
def get_servers(self):
    """Возвращает список серверов [{'host': str, 'port': int, 'pswd': str}, ...]"""
    return self.servers

# Метод для выбора случайного сервера, если нужно
def get_random_server(self):
    """Возвращает случайный сервер из списка."""
    if not self.servers:
        return None
    import random
    return random.choice(self.servers)


def config_load(config_path):
    """
    Загружает конфигурацию из файла TOML.
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file '{config_path}' not found.")

    try:
        with open(config_path, "r") as f:
            config_data = toml.load(f)
        return Config(config_data, config_path)
    except Exception as e:
        raise RuntimeError(f"Error loading configuration from '{config_path}': {e}") from e
