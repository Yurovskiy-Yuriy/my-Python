import os
import sys
import shutil
import string

from colorama import init, Fore, Style
from tqdm import tqdm

init(autoreset=True)


def wait_for_key(message="Нажмите любую клавишу для выхода..."):
    """Ждёт нажатия ЛЮБОЙ клавиши. Enter не нужен."""
    print()
    print(f"{Fore.CYAN}{message}{Style.RESET_ALL}", flush=True)

    try:
        if os.name == "nt":
            import msvcrt  # встроенный модуль Windows

            key = msvcrt.getch()  # блокирует выполнение до нажатия

            # служебные клавиши (стрелки, F1-F12) приходят двумя кодами
            if key in (b"\x00", b"\xe0"):
                msvcrt.getch()
        else:
            # для Linux/macOS, если вдруг запустить там
            input()
    except (KeyboardInterrupt, EOFError):
        pass


def format_size(size_bytes):
    """Форматирует размер в читаемый вид."""
    size_bytes = float(size_bytes)
    for unit in ['Б', 'КБ', 'МБ', 'ГБ', 'ТБ']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} ПБ"


def get_available_drives():
    """Список доступных дисков."""
    drives = []
    for letter in string.ascii_uppercase:
        drive_path = f"{letter}:\\"
        try:
            if os.path.exists(drive_path):
                drives.append(drive_path)
        except OSError:
            continue
    return drives


def get_directory_size_with_progress(path):
    """Общий размер дерева файлов, без предварительного подсчёта."""
    total_size = 0

    with tqdm(desc="Сканирование", unit="файл",
              colour='green', ncols=100) as pbar:
        try:
            for dirpath, _, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    try:
                        if not os.path.islink(fp):
                            total_size += os.path.getsize(fp)
                    except (OSError, PermissionError):
                        pass
                    pbar.update(1)
        except (PermissionError, OSError):
            pass

    return total_size


def scan_directory_with_progress(path):
    """Анализирует элементы указанной папки (без рекурсии наверх)."""
    results = []

    try:
        entries_list = list(os.scandir(path))
    except (PermissionError, OSError):
        return results

    with tqdm(total=len(entries_list), desc="Анализ папок",
              unit="объект", colour='cyan', ncols=100) as pbar:

        for entry in entries_list:
            try:
                if entry.is_dir(follow_symlinks=False):
                    size = 0
                    try:
                        for dirpath, _, filenames in os.walk(entry.path):
                            for f in filenames:
                                fp = os.path.join(dirpath, f)
                                try:
                                    if not os.path.islink(fp):
                                        size += os.path.getsize(fp)
                                except (OSError, PermissionError):
                                    pass
                    except (PermissionError, OSError):
                        pass

                    results.append({
                        'name': entry.name,
                        'path': entry.path,
                        'size': size,
                        'is_dir': True
                    })

                elif entry.is_file(follow_symlinks=False):
                    results.append({
                        'name': entry.name,
                        'path': entry.path,
                        'size': entry.stat(follow_symlinks=False).st_size,
                        'is_dir': False
                    })
            except (PermissionError, OSError):
                pass

            pbar.update(1)

    results.sort(key=lambda x: x['size'], reverse=True)
    return results


def print_tree(entries, total_size, top_count):
    """Выводит топ элементов с полными путями."""
    if not entries:
        print(f"{Fore.YELLOW}[!] Нет данных для отображения{Style.RESET_ALL}")
        return

    print(f"\n{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}")
    print(f"{Fore.GREEN}Топ-{min(top_count, len(entries))} самых больших элементов:"
          f"{Style.RESET_ALL}")
    print(f"{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}\n")

    for i, entry in enumerate(entries[:top_count], 1):
        percentage = (entry['size'] / total_size * 100) if total_size > 0 else 0

        if percentage > 50:
            color = Fore.RED + Style.BRIGHT
        elif percentage > 20:
            color = Fore.YELLOW
        elif percentage > 5:
            color = Fore.CYAN
        else:
            color = Fore.WHITE

        type_label = "[DIR] " if entry['is_dir'] else "[FILE] "

        print(f"{Fore.WHITE}{i:3d}.{Style.RESET_ALL} "
              f"{color}{type_label}{entry['name']}{Style.RESET_ALL}")
        print(f"       {Fore.MAGENTA}Путь:{Style.RESET_ALL} "
              f"{Style.BRIGHT}{entry['path']}{Style.RESET_ALL}")
        print(f"       {Fore.CYAN}Размер:{Style.RESET_ALL} "
              f"{color}{format_size(entry['size'])}{Style.RESET_ALL} "
              f"({color}{percentage:.2f}%{Style.RESET_ALL} от общего объёма)")
        print()


def analyze_disk(disk_path, top_count):
    """Полный анализ выбранного диска."""
    print(f"\n{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}")
    print(f"{Fore.GREEN}Анализ диска: {disk_path}{Style.RESET_ALL}")
    print(f"{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}\n")

    total_size = get_directory_size_with_progress(disk_path)
    print(f"\n{Fore.GREEN}[OK] Общий размер файлов: {format_size(total_size)}"
          f"{Style.RESET_ALL}\n")

    entries = scan_directory_with_progress(disk_path)

    if not entries:
        print(f"\n{Fore.RED}[ERROR] Нет доступа к содержимому диска"
              f"{Style.RESET_ALL}")
        return

    print_tree(entries, total_size, top_count)

    total_files = sum(1 for e in entries if not e['is_dir'])
    total_dirs = sum(1 for e in entries if e['is_dir'])
    files_size = sum(e['size'] for e in entries if not e['is_dir'])
    dirs_size = sum(e['size'] for e in entries if e['is_dir'])

    print(f"{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}")
    print(f"{Fore.GREEN}Дополнительная статистика:{Style.RESET_ALL}")
    print(f"{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}")
    print(f"{Fore.CYAN}Папок в корне:{Style.RESET_ALL} {total_dirs}")
    print(f"{Fore.CYAN}Файлов в корне:{Style.RESET_ALL} {total_files}")
    print(f"{Fore.CYAN}Размер файлов в корне:{Style.RESET_ALL} "
          f"{format_size(files_size)}")
    print(f"{Fore.CYAN}Размер подкаталогов (рекурсивно):{Style.RESET_ALL} "
          f"{format_size(dirs_size)}")
    print(f"{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}\n")


def get_top_count():
    """Сколько элементов показать в топе."""
    while True:
        try:
            choice = input(
                f"{Fore.CYAN}Сколько элементов показать в топе "
                f"(по умолчанию 10): {Style.RESET_ALL}"
            ).strip()

            if not choice:
                return 10

            count = int(choice)
            if count <= 0:
                print(f"{Fore.RED}[ERROR] Число должно быть больше нуля"
                      f"{Style.RESET_ALL}")
                continue
            if count > 100:
                print(f"{Fore.YELLOW}[!] Ограничиваем до 100 элементов"
                      f"{Style.RESET_ALL}")
                return 100
            return count

        except ValueError:
            print(f"{Fore.RED}[ERROR] Введите корректное число{Style.RESET_ALL}")
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}[!] Отменено пользователем{Style.RESET_ALL}")
            sys.exit(0)


def choose_drive(drives):
    """Запрашивает у пользователя номер диска."""
    while True:
        try:
            choice = input(
                f"{Fore.CYAN}Выберите номер диска для анализа "
                f"(1-{len(drives)}): {Style.RESET_ALL}"
            ).strip()

            number = int(choice)
            if 1 <= number <= len(drives):
                return drives[number - 1]

            print(f"{Fore.RED}[ERROR] Введите число от 1 до {len(drives)}"
                  f"{Style.RESET_ALL}")

        except ValueError:
            print(f"{Fore.RED}[ERROR] Введите корректное число{Style.RESET_ALL}")
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}[!] Анализ отменён{Style.RESET_ALL}")
            sys.exit(0)


def main():
    print(f"\n{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}")
    print(f"{Fore.GREEN}Анализатор занятого места на диске{Style.RESET_ALL}")
    print(f"{Fore.GREEN}{'=' * 90}{Style.RESET_ALL}\n")

    drives = get_available_drives()
    if not drives:
        print(f"{Fore.RED}[ERROR] Не найдено ни одного доступного диска"
              f"{Style.RESET_ALL}")
        return

    print(f"{Fore.YELLOW}Доступные диски:{Style.RESET_ALL}")

    for i, drive in enumerate(drives, 1):
        try:
            usage = shutil.disk_usage(drive)
            used_percent = (usage.used / usage.total * 100) if usage.total else 0

            if used_percent > 90:
                color = Fore.RED
            elif used_percent > 70:
                color = Fore.YELLOW
            else:
                color = Fore.GREEN

            print(
                f"   {Fore.WHITE}{i:2d}.{Style.RESET_ALL} {drive} - "
                f"{color}{format_size(usage.used)}{Style.RESET_ALL} из "
                f"{format_size(usage.total)} "
                f"({color}{used_percent:.1f}%{Style.RESET_ALL} занято, "
                f"{Fore.GREEN}{format_size(usage.free)}{Style.RESET_ALL} свободно)"
            )
        except OSError:
            print(f"   {Fore.WHITE}{i:2d}.{Style.RESET_ALL} {drive} - недоступен")

    print()

    selected_drive = choose_drive(drives)
    top_count = get_top_count()
    analyze_disk(selected_drive, top_count)

    print(f"{Fore.GREEN}[OK] Анализ завершён.{Style.RESET_ALL}")


if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}[!] Программа прервана пользователем{Style.RESET_ALL}")

    except Exception as exc:
        # Если что-то пошло не так — тоже не даём окну мгновенно закрыться
        print(f"\n{Fore.RED}[ERROR] {type(exc).__name__}: {exc}{Style.RESET_ALL}")

    finally:
        # Срабатывает ВСЕГДА: и после успеха, и после ошибки, и после отмены
        wait_for_key()