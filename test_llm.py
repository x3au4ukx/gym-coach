"""Ручной пример запроса к локальной модели Ollama."""

from ollama import chat

response = chat(
    model="llama3.2:3b",
    messages=[
        {
            "role": "user",
            "content": "Пользователь сделал жим лёжа 60кг на 8,8,7 повторений. Предложи следующий вес и количество повторений. Ответь СТРОГО в формате JSON: {'weight': число, 'reps': число, 'reason': 'строка'}",
        }
    ],
)

print("Сырой ответ модели:")
print(response.message.content)