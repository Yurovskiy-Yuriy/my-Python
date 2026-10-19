from flask import Flask, request, jsonify, Response
import time
import socket
from colorama import init, Fore, Style

# Инициализируем colorama для цветного вывода
init(autoreset=True)

app = Flask(__name__)

# Размер тестового файла для измерения скорости (в байтах)
DOWNLOAD_SIZE = 10 * 1024 * 1024  # 10 МБ
UPLOAD_SIZE = 10 * 1024 * 1024    # 10 МБ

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

@app.route('/')
def index():
    """Главная страница с интерфейсом"""
    html = '''
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SpeedTest - Измерение скорости сети</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }
        .container {
            background: white;
            border-radius: 20px;
            padding: 40px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            max-width: 500px;
            width: 100%;
        }
        h1 { text-align: center; color: #667eea; margin-bottom: 30px; font-size: 32px; }
        .result-box { background: #f8f9fa; border-radius: 10px; padding: 20px; margin: 20px 0; }
        .result-item { display: flex; justify-content: space-between; align-items: center; padding: 15px 0; border-bottom: 1px solid #e0e0e0; }
        .result-item:last-child { border-bottom: none; }
        .label { font-size: 18px; color: #555; font-weight: 500; }
        .value { font-size: 24px; font-weight: bold; color: #667eea; }
        .value.testing { color: #ffa500; animation: pulse 1s infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        button {
            width: 100%; padding: 15px; font-size: 18px; font-weight: bold; color: white;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border: none; border-radius: 10px; cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s; margin-top: 20px;
        }
        button:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 10px 20px rgba(102, 126, 234, 0.4); }
        button:disabled { opacity: 0.6; cursor: not-allowed; }
        .status { text-align: center; margin-top: 15px; font-size: 14px; color: #888; }
    </style>
</head>
<body>
    <div class="container">
        <h1> SpeedTest</h1>
        <div class="result-box">
            <div class="result-item">
                <span class="label">📥 Загрузка (Download)</span>
                <span class="value" id="download-speed">— Мбит/с</span>
            </div>
            <div class="result-item">
                <span class="label">📤 Отдача (Upload)</span>
                <span class="value" id="upload-speed">— Мбит/с</span>
            </div>
        </div>
        <button id="start-btn" onclick="startTest()">▶️ Начать тест</button>
        <div class="status" id="status">Нажмите кнопку для начала измерения</div>
    </div>

    <script>
        let isTesting = false;

        async function startTest() {
            if (isTesting) return;
            isTesting = true;
            const btn = document.getElementById('start-btn');
            const status = document.getElementById('status');
            const downloadEl = document.getElementById('download-speed');
            const uploadEl = document.getElementById('upload-speed');
            
            btn.disabled = true;
            btn.textContent = '⏳ Тестирование...';
            
            // Download тест
            downloadEl.textContent = '...';
            downloadEl.classList.add('testing');
            status.textContent = 'Измерение скорости загрузки...';
            
            try {
                const startTime = performance.now();
                const response = await fetch('/download');
                const blob = await response.blob();
                const endTime = performance.now();
                
                const duration = (endTime - startTime) / 1000;
                const speedMbps = (blob.size * 8 / duration / 1000000).toFixed(2);
                
                downloadEl.textContent = speedMbps + ' Мбит/с';
                downloadEl.classList.remove('testing');
                
                // Upload тест
                uploadEl.textContent = '...';
                uploadEl.classList.add('testing');
                status.textContent = 'Измерение скорости отдачи...';
                
                const testData = new Blob([new ArrayBuffer(10 * 1024 * 1024)]); // 10 МБ
                const uploadStartTime = performance.now();
                
                await fetch('/upload', { method: 'POST', body: testData });
                
                const uploadEndTime = performance.now();
                const uploadDuration = (uploadEndTime - uploadStartTime) / 1000;
                const uploadSpeedMbps = (testData.size * 8 / uploadDuration / 1000000).toFixed(2);
                
                uploadEl.textContent = uploadSpeedMbps + ' Мбит/с';
                uploadEl.classList.remove('testing');
                status.textContent = '✅ Тест завершён';
                
            } catch (error) {
                status.textContent = '❌ Ошибка: ' + error.message;
                downloadEl.classList.remove('testing');
                uploadEl.classList.remove('testing');
            }
            
            btn.disabled = false;
            btn.textContent = '🔄 Повторить тест';
            isTesting = false;
        }
    </script>
</body>
</html>
    '''
    return html

@app.route('/download')
def download():
    print(f"{Fore.CYAN}[{time.strftime('%H:%M:%S')}] Начало передачи файла для download-теста...{Style.RESET_ALL}")
    data = b'\x00' * DOWNLOAD_SIZE
    start_time = time.time()
    
    def generate():
        chunk_size = 64 * 1024
        for i in range(0, len(data), chunk_size):
            yield data[i:i + chunk_size]
    
    response = Response(
        generate(),
        mimetype='application/octet-stream',
        headers={'Content-Length': str(DOWNLOAD_SIZE), 'Content-Disposition': 'attachment; filename=test.bin'}
    )
    
    @response.call_on_close
    def log_download():
        duration = time.time() - start_time
        size_mb = DOWNLOAD_SIZE / (1024 * 1024)
        speed_mbps = (DOWNLOAD_SIZE * 8 / duration / 1000000) if duration > 0 else 0
        print(f"{Fore.GREEN}[{time.strftime('%H:%M:%S')}]Download-тест завершён:{Style.RESET_ALL}")
        print(f"   {Fore.CYAN}Размер:{Style.RESET_ALL} {size_mb:.2f} МБ")
        print(f"   {Fore.CYAN}Время:{Style.RESET_ALL} {duration:.3f} сек")
        print(f"   {Fore.YELLOW}Скорость:{Style.RESET_ALL} {speed_mbps:.2f} Мбит/с")
    
    return response

@app.route('/upload', methods=['POST'])
def upload():
    print(f"{Fore.CYAN}[{time.strftime('%H:%M:%S')}] Начало приёма данных для upload-теста...{Style.RESET_ALL}")
    start_time = time.time()
    data = request.get_data()
    end_time = time.time()
    duration = end_time - start_time
    
    size_mb = len(data) / (1024 * 1024)
    speed_mbps = (len(data) * 8 / duration / 1000000) if duration > 0 else 0
    
    print(f"{Fore.GREEN}[{time.strftime('%H:%M:%S')}]Upload-тест завершён:{Style.RESET_ALL}")
    print(f"   {Fore.CYAN}Размер:{Style.RESET_ALL} {size_mb:.2f} МБ")
    print(f"   {Fore.CYAN}Время:{Style.RESET_ALL} {duration:.3f} сек")
    print(f"   {Fore.YELLOW}Скорость:{Style.RESET_ALL} {speed_mbps:.2f} Мбит/с")
    
    return jsonify({'status': 'ok', 'size': len(data), 'duration': duration, 'speed_mbps': speed_mbps})

if __name__ == '__main__':
    all_ips = get_all_ips()
    port = 5000
    
    print(f"\n{Fore.GREEN}{'=' * 60}{Style.RESET_ALL}")
    print(f"{Fore.GREEN}SpeedTest сервер запущен!{Style.RESET_ALL}")
    print(f"{'-' * 60}")
    print(f"{Fore.YELLOW}Откройте в браузере на другом компьютере:{Style.RESET_ALL}")
    for ip in all_ips:
        print(f"   {Fore.WHITE}•{Style.RESET_ALL} {Style.BRIGHT}http://{ip}:{port}{Style.RESET_ALL}")
    
    print(f"{'-' * 60}")
    print(f"{Fore.MAGENTA}Нажмите Ctrl+C (или закройте окно) для остановки{Style.RESET_ALL}")
    print(f"{Fore.GREEN}{'=' * 60}{Style.RESET_ALL}\n")
    
    app.run(host='0.0.0.0', port=port, threaded=True)