# Реализуем 3 роута
# app.py
import os
from flask import Flask, request, jsonify, send_from_directory, url_for
from tasks import process_upscale_task, celery_app

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
PROCESSED_FOLDER = os.path.join(BASE_DIR, 'processed')

# Создаем папки, если их нет
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)

@app.route('/upscale', methods=['POST'])
def upscale_image():
    # 1. Проверяем, что файл передан
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    # 2. Сохраняем файл локально
    input_filename = file.filename
    input_path = os.path.join(UPLOAD_FOLDER, input_filename)
    file.save(input_path)

    # 3. Ставим задачу в очередь Celery
    task = process_upscale_task.delay(input_filename)
    # task = process_upscale_task.apply_async(args=[input_filename])
    
    # 4. Возвращаем ID задачи
    return jsonify({"task_id": task.id}), 202

@app.route('/tasks/<task_id>', methods=['GET'])
def get_task_status(task_id):
    # Получаем статус задачи из Celery
    task = celery_app.AsyncResult(task_id)
    
    response = {
        "task_id": task_id,
        "status": task.state,
    }

    # Если задача успешно выполнена, добавляем ссылку на файл
    if task.state == 'SUCCESS':
        output_filename = task.result
        # Формируем ссылку на роут скачивания
        file_url = url_for('get_processed_file', filename=output_filename, _external=True)
        response["result_url"] = file_url
        
    elif task.state == 'FAILURE':
        response["error"] = str(task.info)

    return jsonify(response)

@app.route('/processed/<filename>', methods=['GET'])
def get_processed_file(filename):
    # Отдаем готовый файл из папки processed
    return send_from_directory(PROCESSED_FOLDER, filename)

if __name__ == '__main__':
    app.run(debug=True, port=5000)