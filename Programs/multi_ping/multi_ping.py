import os
import sys
import asyncio
import ctypes
from ctypes import wintypes

# ================= НАСТРОЙКИ ПО УМОЛЧАНИЮ =================
DEFAULT_CELL_W = 46
DEFAULT_CELL_H = 6
FAIL_THRESHOLD = 2

# ================= API КОНСОЛИ WINDOWS =================
kernel32 = ctypes.windll.kernel32
STD_OUTPUT_HANDLE = -11
hConsole = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)

class COORD(ctypes.Structure):
    _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]

class CONSOLE_CURSOR_INFO(ctypes.Structure):
    _fields_ = [('dwSize', wintypes.DWORD), ('bVisible', wintypes.BOOL)]

SetConsoleCursorPosition = kernel32.SetConsoleCursorPosition
WriteConsoleOutputCharacterW = kernel32.WriteConsoleOutputCharacterW
WriteConsoleOutputCharacterW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, COORD, wintypes.LPDWORD]
FillConsoleOutputAttribute = kernel32.FillConsoleOutputAttribute
FillConsoleOutputAttribute.argtypes = [wintypes.HANDLE, wintypes.WORD, wintypes.DWORD, COORD, wintypes.LPDWORD]

# Цвета
FG_WHITE_BRIGHT = 0x0F
FG_BLACK        = 0x00
BG_GRAY         = 0x70
BG_GREEN        = 0x20
BG_RED          = 0x40
BG_INITIAL      = 0x20

# Символы для рамок
BORDER_BL = '└'
BORDER_BR = '┘'
BORDER_H = '─'
BORDER_V = '│'

# ================= КЛАСС ЯЧЕЙКИ =================
class PingCell:
    def __init__(self, row, col, ip, name, cell_w, cell_h):
        self.row = row
        self.col = col
        self.ip = ip
        self.name = name
        self.cell_w = cell_w
        self.cell_h = cell_h
        
        self.x = col * (cell_w + 2)
        self.y = row * (cell_h + 2)
        
        self.buffer = []
        self.consecutive_fails = 0
        
        self.bg_color = BG_INITIAL
        self.attr_border = FG_WHITE_BRIGHT | self.bg_color
        self.attr_title_bg = FG_BLACK | BG_GRAY
        self.attr_title_text = FG_BLACK | BG_GRAY
        self.attr_text = FG_WHITE_BRIGHT | self.bg_color

    def _write_char(self, x, y, char, attr):
        coord = COORD(x, y)
        written = wintypes.DWORD()
        SetConsoleCursorPosition(hConsole, coord)
        WriteConsoleOutputCharacterW(hConsole, char, 1, coord, ctypes.byref(written))
        FillConsoleOutputAttribute(hConsole, attr, 1, coord, ctypes.byref(written))

    def _write_line(self, x, y, text, attr):
        coord = COORD(x, y)
        written = wintypes.DWORD()
        WriteConsoleOutputCharacterW(hConsole, text, len(text), coord, ctypes.byref(written))
        FillConsoleOutputAttribute(hConsole, attr, len(text), coord, ctypes.byref(written))

    def draw_frame(self):
        bottom_line = BORDER_BL + BORDER_H * self.cell_w + BORDER_BR
        self._write_line(self.x, self.y + self.cell_h + 1, bottom_line, self.attr_border)
        
        for i in range(self.cell_h + 1):
            self._write_char(self.x, self.y + i, BORDER_V, self.attr_border)
            self._write_char(self.x + self.cell_w + 1, self.y + i, BORDER_V, self.attr_border)

    def draw_title(self):
        title_y = self.y
        title_bg = ' ' * self.cell_w
        self._write_line(self.x + 1, title_y, title_bg, self.attr_title_bg)
        
        title_text = f" {self.name}  {self.ip} "
        title_text = title_text.ljust(self.cell_w)[:self.cell_w]
        self._write_line(self.x + 1, title_y, title_text, self.attr_title_text)

    def draw(self):
        self.draw_frame()
        self.draw_title()
        
        for i in range(self.cell_h):
            if i < len(self.buffer):
                text = f" {self.buffer[i]}"
                text = text.ljust(self.cell_w)[:self.cell_w]
                self._write_line(self.x + 1, self.y + 1 + i, text, self.attr_text)
            else:
                self._write_line(self.x + 1, self.y + 1 + i, " " * self.cell_w, self.attr_text)

    def update_color(self):
        self.attr_border = FG_WHITE_BRIGHT | self.bg_color
        self.attr_text = FG_WHITE_BRIGHT | self.bg_color
        self.draw()

    def add_line(self, line):
        # ВАЖНО: сначала проверяем наличие ОШИБКИ, потом УСПЕХА!
        # Иначе строка "Ответ от X.X.X.X. Заданный узел не доступен."
        # будет считаться успешной из-за наличия "Ответ от"
        
        # Маркеры ошибок (включая "Ответ от X.X.X.X. Заданный узел не доступен.")
        is_fail = ("Превышен интервал" in line or "Request timed out" in line or 
                   "не удается найти" in line or "Could not find" in line or 
                   "недоступен" in line or "unreachable" in line or
                   "General failure" in line or "Общий сбой" in line or
                   "failed" in line)
        
        # Успех — только если НЕТ ошибки и есть "Ответ от"
        is_success = (not is_fail) and ("Ответ от" in line or "Reply from" in line)

        if is_fail:
            self.consecutive_fails += 1
            if self.consecutive_fails >= FAIL_THRESHOLD and self.bg_color != BG_RED:
                self.bg_color = BG_RED
                self.update_color()
        elif is_success:
            self.consecutive_fails = 0
            if self.bg_color != BG_GREEN:
                self.bg_color = BG_GREEN
                self.update_color()
        
        if is_success or is_fail:
            self.buffer.append(line)
            if len(self.buffer) > self.cell_h:
                self.buffer.pop(0)
            self.draw()

# ================= ЧТЕНИЕ КОНФИГА =================
def load_config(filename='config.txt'):
    config = {
        'cols': 0, 
        'rows': 0,
        'cell_w': DEFAULT_CELL_W,
        'cell_h': DEFAULT_CELL_H
    }
    targets = []
    
    if not os.path.exists(filename):
        print(f"Ошибка: Файл {filename} не найден!")
        sys.exit(1)

    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            if '#' in line:
                line = line[:line.index('#')]
            
            line = line.strip()
            if not line:
                continue
            
            parts = [p.strip() for p in line.split(',')]
            
            if len(parts) == 2:
                key, value = parts[0], parts[1]
                if key == 'cols':
                    config['cols'] = int(value)
                elif key == 'rows':
                    config['rows'] = int(value)
                elif key == 'cell_w':
                    config['cell_w'] = int(value)
                elif key == 'cell_h':
                    config['cell_h'] = int(value)
            elif len(parts) == 4:
                targets.append({
                    'row': int(parts[0]),
                    'col': int(parts[1]),
                    'ip': parts[2],
                    'name': parts[3]
                })
    
    return config, targets

# ================= АСИНХРОННЫЙ ПИНГ =================
async def ping_task(cell):
    proc = await asyncio.create_subprocess_exec(
        'ping', cell.ip, '-t',
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    while True:
        line_bytes = await proc.stdout.readline()
        if not line_bytes:
            break
            
        try:
            line = line_bytes.decode('cp866').strip()
        except UnicodeDecodeError:
            line = line_bytes.decode('utf-8', errors='ignore').strip()
            
        if line:
            cell.add_line(line)

async def main():
    config, targets = load_config()
    cols = config['cols']
    rows = config['rows']
    cell_w = config['cell_w']
    cell_h = config['cell_h']
    
    if cols == 0 or rows == 0:
        print("Ошибка: Не указаны cols или rows в config.txt")
        sys.exit(1)

    total_w = cols * (cell_w + 2)
    total_h = rows * (cell_h + 2)
    os.system(f'mode con cols={total_w} lines={total_h}')
    os.system('cls')
    
    cursor_info = CONSOLE_CURSOR_INFO()
    kernel32.GetConsoleCursorInfo(hConsole, ctypes.byref(cursor_info))
    cursor_info.bVisible = False
    kernel32.SetConsoleCursorInfo(hConsole, ctypes.byref(cursor_info))

    cells = []
    for t in targets:
        if t['row'] < rows and t['col'] < cols:
            cell = PingCell(t['row'], t['col'], t['ip'], t['name'], cell_w, cell_h)
            cell.draw()
            cells.append(cell)

    tasks = [asyncio.create_task(ping_task(cell)) for cell in cells]
    
    try:
        await asyncio.gather(*tasks)
    except KeyboardInterrupt:
        pass
    finally:
        cursor_info.bVisible = True
        kernel32.SetConsoleCursorInfo(hConsole, ctypes.byref(cursor_info))
        os.system('color 07')

if __name__ == '__main__':
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass