#!/usr/bin/env bash
# Запуск НЕ от root!

set -uo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

section() { echo -e "\n${GREEN}=== $1 ===${NC}"; }
warn()    { echo -e "${YELLOW}[WARN] $1${NC}"; }
bad()     { echo -e "${RED}[BAD]  $1${NC}"; }

section "Python-бот: статус"
BOT_PID=$(pgrep -f 'python main.py' | head -1)
if [[ -n "$BOT_PID" ]]; then
    echo "PID: $BOT_PID"
    echo "RSS Memory: $(awk '/VmRSS/{print $2}' /proc/$BOT_PID/status 2>/dev/null || echo 'N/A') kB"
    echo "Open FDs: $(ls /proc/$BOT_PID/fd 2>/dev/null | wc -l)"
    echo "CWD: $(readlink /proc/$BOT_PID/cwd 2>/dev/null || echo 'N/A')"
    echo "stdout -> $(readlink /proc/$BOT_PID/fd/1 2>/dev/null || echo 'N/A')"
    echo "stderr -> $(readlink /proc/$BOT_PID/fd/2 2>/dev/null || echo 'N/A')"
else
    warn "Python-бот не найден!"
fi

# --- Диск и inodes ---
section "Диск"
df -hT / | tail -1
df -i / | tail -1

# --- UFW ---
#section "UFW: открытые порты"
#sudo ufw status numbered || true

# --- NTP ---
section "Синхронизация времени"
timedatectl status --no-pager | grep -E "synchronized|NTP service"

echo -e "\n${GREEN}=== Проверка завершена ===${NC}"
