import os
import socket
import getpass
import threading
from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.handlers import FTPHandler
from pyftpdlib.servers import FTPServer
from colorama import init, Fore, Style

# autoreset=True автоматически сбрасывает цвет в конце каждой строки print!
init(autoreset=True)

def get_ftp_directory():
    """
    Находит лучший диск для создания папки FTP.
    Приоритет: первый доступный диск после C: (например, D:).
    Фолбэк: папка в профиле пользователя на C: (если других дисков нет).
    """
    # 1. Ищем первый доступный диск, кроме C:
    for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
        drive = f"{letter}:\\"
        # Проверяем, существует ли диск и доступен ли он
        if os.path.exists(drive) and os.path.ismount(drive):
            target_dir = os.path.join(drive, "FTP_Exchange")
            try:
                # Пробуем создать папку
                os.makedirs(target_dir, exist_ok=True)
                return target_dir
            except PermissionError:
                # Если нет прав на запись на этот диск, пробуем следующий
                continue
    
    # 2. Если второго диска нет или нет прав на запись, 
    # создаем папку в профиле текущего пользователя на диске C:
    # (Это надежнее, чем корень C:\, так как не требует запуска от админа)
    user_profile = os.environ.get('USERPROFILE', 'C:\\Users\\Public')
    target_dir = os.path.join(user_profile, "FTP_Exchange")
    os.makedirs(target_dir, exist_ok=True)
    return target_dir

def get_all_ips():
    """Получаем все IP-адреса компьютера (LAN и WAN интерфейсы)"""
    ips = set()
    hostname = socket.gethostname()
    try:
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith('127.'):
                ips.add(ip)
    except Exception:
        pass
    
    if not ips:
        ips.add('127.0.0.1')
    return sorted(ips)

def main():
    # 1. Определяем путь для папки обмена (теперь это НЕ временная папка!)
    ftp_dir = get_ftp_directory()

    # 2. Авторизация
    authorizer = DummyAuthorizer()
    print(f"\n{Fore.RED}Настройка безопасности:{Style.RESET_ALL}")
    passwd = getpass.getpass("Введите пароль для пользователя 'root': ")
    authorizer.add_user("root", passwd, ftp_dir, perm="elradfmw")

    # 3. Настройка обработчика
    handler = FTPHandler
    handler.authorizer = authorizer
    handler.encoding = 'utf-8'
    handler.passive_ports = range(60000, 60100)
    
    # 4. Создаем сервер
    server = FTPServer(("0.0.0.0", 2121), handler)

    # 5. Вывод информации
    all_ips = get_all_ips()
    print("\n" + "=" * 60)
    print(f"{Fore.GREEN}FTP-сервер успешно запущен!{Style.RESET_ALL}")
    print(f"   {Fore.CYAN}Папка для обмена:{Style.RESET_ALL} {Style.BRIGHT}{ftp_dir}{Style.RESET_ALL}")
    print(f"   {Fore.CYAN}Порт:{Style.RESET_ALL} 2121")
    print(f"   {Fore.CYAN}Логин:{Style.RESET_ALL} root")
    print("-" * 60)
    print(f"{Fore.CYAN}Доступные IP-адреса вашего компьютера:{Style.RESET_ALL}")
    for ip in all_ips:
        print(f"   * {ip}")
    print("-" * 60)
    print(f"{Fore.GREEN}Подключайтесь через Проводник по адресу:{Style.RESET_ALL}")
    print("   ftp://<ваш_IP_адрес>:2121")
    print("=" * 60)
    
    # 6. Запуск в отдельном потоке
    server_thread = threading.Thread(target=server.serve_forever)
    server_thread.daemon = True  # Поток автоматически завершится при выходе из основной программы
    server_thread.start()
    
    print(f"\n{Fore.MAGENTA}{Style.BRIGHT}Нажмите клавишу Enter для корректной остановки сервера.{Style.RESET_ALL}")
    
    try:
        input()  # Программа просто ждёт, пока вы нажмёте Enter
    except KeyboardInterrupt:
        pass # На случай, если Ctrl+C всё же сработает
        
    print(f"\n{Fore.MAGENTA}{Style.BRIGHT}Остановка сервера и закрытие соединений...{Style.RESET_ALL}")
    server.close_all()  # Корректно освобождаем порт и файлы
    print(f"{Fore.GREEN}Сервер успешно остановлен!{Style.RESET_ALL}\n")

if __name__ == "__main__":
    main()