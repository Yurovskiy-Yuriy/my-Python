# tasks.py
# Настраиваем связь с Redis и описываем фоновую задачу
import os
from celery import Celery
from upscale.upscale import upscale

# Инициализация Celery (подключаемся к локальному Redis)
celery_app = Celery('tasks', broker='redis://localhost:6379/0', backend='redis://localhost:6379/0')

# Абсолютные пути к папкам (важно для корректной работы из любой директории)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, 'upscale', 'EDSR_x2.pb')

@celery_app.task
def process_upscale_task(input_filename):
    """
    Фоновая задача апскейлинга.
    """
    input_path = os.path.join(BASE_DIR, 'uploads', input_filename)
    # Имя выходного файла (добавляем _processed к имени)
    name, ext = os.path.splitext(input_filename)
    output_filename = f"{name}_processed{ext}"
    output_path = os.path.join(BASE_DIR, 'processed', output_filename)

    # Вызываем функцию ML-специалиста
    upscale(input_path, output_path, model_path=MODEL_PATH)
    
    return output_filename