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
    # 1. Папка 'ftp' рядом со скриптом
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ftp_dir = os.path.join(base_dir, 'ftp')
    os.makedirs(ftp_dir, exist_ok=True)

    # 2. Авторизация
    authorizer = DummyAuthorizer()
    print(f"{Fore.RED}Настройка безопасности:{Style.RESET_ALL}")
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
    print("\n" + "=" * 55)
    print(f"{Fore.GREEN}FTP-сервер успешно запущен!{Style.RESET_ALL}")
    print(f"   {Fore.CYAN}Папка для обмена:{Style.RESET_ALL} {ftp_dir}")
    print(f"   {Fore.CYAN}Порт:{Style.RESET_ALL} 2121")
    print(f"   {Fore.CYAN}Логин:{Style.RESET_ALL} root")
    print("-" * 55)
    print(f"{Fore.CYAN}Доступные IP-адреса вашего компьютера:{Style.RESET_ALL}")
    for ip in all_ips:
        print(f"   • {ip}")
    print("-" * 55)
    print(f"{Fore.GREEN}Подключайтесь через Проводник по адресу:{Style.RESET_ALL} ")
    print("   ftp://<ваш_IP_адрес>:2121")
    print("=" * 55)
    
    # 6. Запуск в отдельном потоке
    server_thread = threading.Thread(target=server.serve_forever)
    server_thread.daemon = True  # Поток автоматически завершится при выходе из основной программы
    server_thread.start()
    
    print(f"{Fore.MAGENTA}{Style.BRIGHT}Нажмите клавишу Enter для корректной остановки сервера.{Style.RESET_ALL}")
    
    try:
        input()  # Программа просто ждёт, пока вы нажмёте Enter
    except KeyboardInterrupt:
        pass # На случай, если Ctrl+C всё же сработает
        
    print(f"\n{Fore.MAGENTA}{Style.BRIGHT}Остановка сервера и закрытие соединений...{Style.RESET_ALL}")
    server.close_all()  # Корректно освобождаем порт и файлы
    print(f"{Fore.RED}Сервер успешно остановлен!{Style.RESET_ALL}")

if __name__ == "__main__":
    main()