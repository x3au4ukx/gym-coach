import json
import re
from typing import Optional

from openai import OpenAI

from config import settings

client = OpenAI(
    api_key=settings.polza_api_key,
    base_url=settings.polza_base_url,
)


def extract_json(text: str) -> Optional[dict]:
    """Достаёт первый JSON-объект из текста, даже если вокруг есть мусор."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def suggest_next_set(exercise_name: str, history: list[dict]) -> Optional[dict]:
    """Просит LLM предложить следующий вес/повторения."""
    if not history:
        return None

    history_lines = "\n".join(
        f"- {h['date']}: {h['weight']} кг × {h['reps']} повт. (самочувствие: {h.get('feeling') or 'не указано'})"
        for h in history
    )

    prompt = f"""Ты — персональный тренер. Вот история подходов в упражнении "{exercise_name}":
{history_lines}

Предложи вес и количество повторений на следующую тренировку.
Правила:
- Если в истории есть запись с самочувствием "тяжело" или "болит", СНИЗЬ вес или оставь прежним. Не увеличивай.
- Если все подходы были легкими и все повторения выполнены, увеличь вес на 2.5-5%.
- В поле "reason" напиши ОДНО предложение (минимум 5 слов), объясняющее решение.
- Ответь СТРОГО в формате JSON без пояснений: {{"weight": число, "reps": число, "reason": "предложение из 5+ слов"}}
"""

    response = client.chat.completions.create(
        model=settings.polza_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )

    raw = response.choices[0].message.content
    result = extract_json(raw)
    if result is None:
        return None

    # Минимальная защита от абсурда
    last = history[0]
    if float(result.get("weight", 0)) <= 0:
        result["weight"] = last["weight"]
    if int(result.get("reps", 0)) <= 0 or int(result["reps"]) > 100:
        result["reps"] = last["reps"]

    return result
