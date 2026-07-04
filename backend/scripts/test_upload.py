import httpx
import time

API_URL = "http://127.0.0.1:8000/api/v1/documents"

# Тестовый файл: анализ хвостов (сырые данные для поиска зависимостей)
FILE_PATH = r"D:\Semyon\programming\python\ai-agent\Задача 1. Фабрика гипотез\Задача 1. Фабрика гипотез\Задача 1\Пример 2\Хвосты НОФ Вкр.xlsx"
FILENAME = "Хвосты НОФ Вкр.xlsx"
CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

def main():
    print("1. Загрузка файла...")
    with open(FILE_PATH, "rb") as f:
        # FastAPI ожидает поле "files"
        files = {"files": (FILENAME, f, CONTENT_TYPE)}
        
        response = httpx.post(f"{API_URL}/upload", files=files, timeout=30.0)
        
    if response.status_code != 202:
        print(f"Ошибка загрузки: {response.status_code} - {response.text}")
        return
        
    data = response.json()
    task_id = data["task_id"]
    print(f"✅ Файл успешно принят. Установлен task_id: {task_id}")
    
    print(f"\nВы можете проверить статус вручную, выполнив GET-запрос:")
    print(f"curl {API_URL}/status/{task_id}")
    print(f"Или просто откройте в браузере: {API_URL}/status/{task_id}")

if __name__ == "__main__":
    main()
