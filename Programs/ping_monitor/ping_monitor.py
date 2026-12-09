import sys
import os
import time
import re
import subprocess
import concurrent.futures
import ctypes
from datetime import datetime

# === Настройка Windows Console API ===
STD_OUTPUT_HANDLE = -11
kernel32 = ctypes.windll.kernel32
handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)

# Цвета консоли Windows (Foreground)
COLORS = {
    'bright_green': 10,
    'green': 2,
    'yellow': 14,
    'orange': 6,
    'bright_red': 12,
    'red': 4,
    'white': 7,
    'gray': 8,
    'cyan': 11
}

# === Ширина столбцов ===
COL_NAME = 20
COL_PREFIX = 15
COL_IP = 15
COL_STATUS = 10
COL_DELAY = 10
COL_LOSS = 8
COL_GRAPH = 13

# Полная ширина таблицы
TABLE_WIDTH = (COL_NAME + COL_PREFIX + COL_IP + COL_STATUS + 
               COL_DELAY + COL_LOSS + COL_GRAPH + 7 * 3)

class COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]

def set_cursor_pos(x, y):
    kernel32.SetConsoleCursorPosition(handle, COORD(x, y))

def print_color(text, color='white'):
    kernel32.SetConsoleTextAttribute(handle, COLORS.get(color, 7))
    sys.stdout.write(text)
    sys.stdout.flush()

def delay_to_digit(delay):
    """Шкала качества пинга."""
    if delay <= 0:
        return 0
    elif delay <= 10:
        return 9
    elif delay <= 30:
        return 8
    elif delay <= 100:
        return 7
    elif delay <= 200:
        return 6
    elif delay <= 400:
        return 5
    elif delay <= 700:
        return 4
    elif delay <= 1000:
        return 3
    elif delay <= 2000:
        return 2
    else:
        return 1

def get_digit_color(digit):
    """Цветовая схема:
    0 - красный (нет связи)
    1-3 (свыше 700мс) - оранжевый
    4-6 (200-700мс) - желтый
    7-9 (до 200мс) - зеленый
    """
    if digit == 0:
        return 'bright_red'
    elif digit <= 3:
        return 'orange'
    elif digit <= 6:
        return 'yellow'
    else:
        return 'green'

class Host:
    def __init__(self, name, prefix, ip, is_separator=False):
        self.name = name
        self.prefix = prefix
        self.ip = ip
        self.is_separator = is_separator
        self.status = "UNKNOWN"
        self.delay = 0
        self.graph = [-1] * 13
        self.down_time = None
        self.fail_count = 0
        self.total_pings = 0
        self.failed_pings = 0

def ping_host(host, timeout_ms):
    if host.is_separator:
        return
    
    ping_ok = False
    current_delay = 0
    
    try:
        result = subprocess.run(
            ['ping', '-n', '1', '-w', str(timeout_ms), host.ip],
            capture_output=True, 
            creationflags=subprocess.CREATE_NO_WINDOW,
            encoding='cp866'
        )
        output = result.stdout
        
        if result.returncode == 0:
            match = re.search(r'(?:time|время)\s*[=<]\s*(\d+)', output, re.IGNORECASE)
            if match:
                current_delay = int(match.group(1))
                ping_ok = True
            else:
                match2 = re.search(r'(\d+)\s*(?:ms|мс)', output, re.IGNORECASE)
                if match2:
                    current_delay = int(match2.group(1))
                    ping_ok = True
                else:
                    ping_ok = True
                    current_delay = 0
    except Exception as e:
        ping_ok = False
        current_delay = 0

    host.total_pings += 1
    if not ping_ok:
        host.failed_pings += 1

    if ping_ok:
        host.fail_count = 0
        host.delay = current_delay
        host.status = "ONLINE"
        host.down_time = None
    else:
        host.fail_count += 1
        host.delay = 0
        
        if host.fail_count >= 2:
            if host.status != "OFFLINE":
                host.down_time = datetime.now()
            host.status = "OFFLINE"

    host.graph.pop(0)
    if ping_ok:
        host.graph.append(current_delay)
    else:
        host.graph.append(-1)

def load_config(filename='config.txt'):
    hosts = []
    if not os.path.exists(filename):
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("# Пример секции\n")
            f.write("Google DNS,Публичный,8.8.8.8\n")
            f.write("Cloudflare,Публичный,1.1.1.1\n")
        return hosts

    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith('#'):
                name = line[1:].strip()
                hosts.append(Host(name, "", "", is_separator=True))
            else:
                parts = [p.strip() for p in line.replace(';', ',').split(',')]
                if len(parts) >= 3:
                    hosts.append(Host(parts[0], parts[1], parts[2]))
                elif len(parts) == 2:
                    hosts.append(Host(parts[0], "", parts[1]))
                elif len(parts) == 1:
                    hosts.append(Host("Host", "", parts[0]))
    return hosts

def format_duration(seconds):
    """Форматирует длительность с пробелами перед единицами измерения."""
    if seconds < 60:
        return f"{int(seconds)} сек"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        return f"{minutes} мин"
    else:
        hours = int(seconds // 3600)
        return f"{hours} ч"

def draw_table(hosts, prev_lines, tick):
    set_cursor_pos(0, 0)
    lines_drawn = 0
    
    header = (f"{'Имя':<{COL_NAME}} | {'Префикс':<{COL_PREFIX}} | {'IP-адрес':<{COL_IP}} | "
              f"{'Статус':<{COL_STATUS}} | {'Задержка':<{COL_DELAY}} | {'Потери':<{COL_LOSS}} | График")
    print_color(header + "\n", 'cyan')
    print_color("-" * TABLE_WIDTH + "\n", 'gray')
    lines_drawn += 2
    
    for host in hosts:
        if host.is_separator:
            sep_text = f"--- {host.name} "
            sep_line = sep_text + "-" * max(0, TABLE_WIDTH - len(sep_text))
            print_color(sep_line + "\n", 'yellow')
            lines_drawn += 1
            continue
        
        print_color(f"{host.name:<{COL_NAME}} | ", 'white')
        print_color(f"{host.prefix:<{COL_PREFIX}} | ", 'white')
        print_color(f"{host.ip:<{COL_IP}} | ", 'white')
        
        # Статус по центру столбика
        if host.status == "ONLINE":
            print_color(f"{'В СЕТИ':^{COL_STATUS}} | ", 'bright_green')
        elif host.status == "OFFLINE":
            if tick % 2 == 0:
                print_color(f"{'НЕ В СЕТИ':^{COL_STATUS}} | ", 'bright_red')
            else:
                print_color(f"{'НЕ В СЕТИ':^{COL_STATUS}} | ", 'red')
        else:
            print_color(f"{'...':^{COL_STATUS}} | ", 'gray')
            
        # Задержка без пробела (26мс)
        if host.status == "ONLINE":
            delay_text = f"{host.delay}мс"
        elif host.status == "OFFLINE":
            if tick % 2 == 0:
                if host.down_time:
                    time_str = host.down_time.strftime("%H:%M:%S")
                    delay_text = f"с {time_str}"
                else:
                    delay_text = "-"
            else:
                if host.down_time:
                    elapsed = (datetime.now() - host.down_time).total_seconds()
                    delay_text = format_duration(elapsed)
                else:
                    delay_text = "-"
        else:
            delay_text = "-"
        
        if len(delay_text) > COL_DELAY:
            delay_text = delay_text[:COL_DELAY]
        else:
            delay_text = delay_text.ljust(COL_DELAY)
        
        if host.status == "ONLINE":
            print_color(f"{delay_text} | ", 'white')
        elif host.status == "OFFLINE":
            print_color(f"{delay_text} | ", 'bright_red')
        else:
            print_color(f"{delay_text} | ", 'gray')
        
        if host.total_pings > 0:
            loss_percent = (host.failed_pings / host.total_pings) * 100
            loss_text = f"{loss_percent:.0f}%"
            
            if loss_percent == 0:
                loss_color = 'bright_green'
            elif loss_percent < 10:
                loss_color = 'green'
            elif loss_percent < 30:
                loss_color = 'yellow'
            elif loss_percent < 50:
                loss_color = 'orange'
            else:
                loss_color = 'bright_red'
            
            print_color(f"{loss_text:<{COL_LOSS}} | ", loss_color)
        else:
            print_color(f"{'-':<{COL_LOSS}} | ", 'gray')
            
        for val in host.graph:
            if val < 0:
                print_color("0", 'bright_red')
            else:
                digit = delay_to_digit(val)
                color = get_digit_color(digit)
                print_color(str(digit), color)
        print_color("\n")
        lines_drawn += 1
        
    while lines_drawn < prev_lines:
        print_color(" " * TABLE_WIDTH + "\n", 'white')
        lines_drawn += 1
        
    return lines_drawn

def get_user_input(prompt, default_value, min_val, max_val):
    """Запрашивает числовое значение у пользователя с дефолтом и строгими ограничениями."""
    while True:
        user_input = input(prompt).strip()
        if user_input == "":
            return default_value
        try:
            value = float(user_input)
            if value < min_val or value > max_val:
                print(f"Значение должно быть в диапазоне от {min_val} до {max_val}. Попробуйте снова.")
            else:
                return value
        except ValueError:
            print("Некорректное значение. Введите число или нажмите Enter для использования стандартного значения.")

def main():
    print("=" * 60)
    print("Мониторинг сети - Настройка параметров")
    print("=" * 60)
    print()
    
    # Запрос частоты опроса с ограничением 1-5 секунд
    poll_interval = get_user_input(
        "Частота опроса в секундах [1] (рекомендуется 1-5): ",
        1.0,
        1.0,
        5.0
    )
    
    # Запрос таймаута с ограничением 1000-3000 мс
    timeout_ms = get_user_input(
        "Таймаут ожидания ответа в мс [1000] (рекомендуется 1000-3000): ",
        1000.0,
        1000.0,
        3000.0
    )
    
    print()
    print(f"Настройки: опрос каждые {poll_interval} сек, таймаут {int(timeout_ms)} мс")
    print("Запуск мониторинга...")
    print()
    time.sleep(1)
    
    os.system('cls' if os.name == 'nt' else 'clear')
    hosts = load_config()
    if not hosts:
        print("Нет хостов для пинга. Проверьте config.txt")
        time.sleep(3)
        return

    prev_lines = 0
    tick = 0
    try:
        while True:
            tick += 1
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(hosts)) as executor:
                executor.map(lambda h: ping_host(h, int(timeout_ms)), hosts)
            
            prev_lines = draw_table(hosts, prev_lines, tick)
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()