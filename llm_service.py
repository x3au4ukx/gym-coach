"""Расчёт прогрессии и интеграция с LLM для текстовых рекомендаций."""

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
    """Извлечь первый JSON-объект из ответа модели.

    Args:
        text: Текст ответа, который может содержать Markdown или другие символы.

    Returns:
        Распарсенный словарь или ``None``, если JSON найти не удалось.
    """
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


def _parse_target_reps(target: str | None) -> tuple[int, int] | None:
    """Разобрать диапазон повторений в пару нижней и верхней границы."""
    if not target:
        return None
    match = re.match(r"^\s*(\d+)\s*[-–]\s*(\d+)\s*$", target)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.match(r"^\s*(\d+)\s*$", target)
    if match:
        n = int(match.group(1))
        return n, n
    return None


def _can_increase_weight(history: list[dict], target_reps: str | None) -> tuple[bool, str]:
    """Определить возможность увеличения веса по последней тренировке.

    Args:
        history: История упражнений, отсортированная от новой к старой.
        target_reps: Целевой диапазон повторений.

    Returns:
        Кортеж из флага возможности прогрессии и объяснения решения.
    """
    if not history:
        return False, "нет истории"

    last = history[0]  # самая свежая запись

    # 1. Плохое самочувствие — блокируем рост
    feeling = (last.get("feeling") or "").lower()
    if any(w in feeling for w in ("тяжело", "болит", "боль", "плохо", "устал")):
        return False, "в прошлый раз было тяжело или боль"

    # 2. Если целевые повторения известны — проверяем достижение верхней границы
    parsed = _parse_target_reps(target_reps)
    if parsed:
        _, upper = parsed
        if last["reps"] < upper:
            return False, f"не достигнута верхняя граница повторений ({last['reps']} < {upper})"

    # 3. Всё хорошо
    return True, "все условия для прогрессии выполнены"


def recommend_next_set(
    history: list[dict],
    target_reps: str | None,
    goal: str | None = None,
) -> dict:
    """Рассчитать следующую нагрузку без обращения к LLM.

    Args:
        history: История упражнений, отсортированная от новой к старой.
        target_reps: Целевой диапазон повторений.
        goal: Цель пользователя, влияющая на шаг увеличения веса.

    Returns:
        Словарь с весом, повторениями, типом решения и объяснением.

    Raises:
        ValueError: Если история тренировок пуста.
    """
    if not history:
        raise ValueError("no history")

    last = history[0]
    last_weight = float(last["weight"])
    last_reps = int(last["reps"])

    # 1. Плохое самочувствие — снижаем или держим
    feeling = (last.get("feeling") or "").lower()
    if any(w in feeling for w in ("болит", "боль")):
        new_weight = round(last_weight * 0.9 / 2.5) * 2.5
        return {
            "weight": max(new_weight, 2.5),
            "reps": last_reps,
            "decision": "decrease",
            "reason": f"В прошлый раз отмечена боль, поэтому вес снижен до {new_weight} кг.",
        }
    if any(w in feeling for w in ("тяжело", "плохо", "устал")):
        return {
            "weight": last_weight,
            "reps": last_reps,
            "decision": "hold",
            "reason": f"В прошлый раз было тяжело, поэтому вес сохраняется на {last_weight} кг.",
        }

    # 2. Проверяем достижение верхней границы повторений
    parsed = _parse_target_reps(target_reps)
    if parsed:
        lower, upper = parsed
        if last_reps < upper:
            return {
                "weight": last_weight,
                "reps": min(last_reps + 1, upper),
                "decision": "hold",
                "reason": (
                    f"Не достигнута верхняя граница повторений ({last_reps} < {upper}), "
                    f"поэтому вес сохраняется, а цель — {min(last_reps + 1, upper)} повторений."
                ),
            }

    # 3. Прогресс возможен — шаг зависит от цели
    step = 5.0 if goal in ("strength",) else 2.5
    new_weight = last_weight + step
    # Не больше 10% за раз
    if new_weight > last_weight * 1.10:
        new_weight = round(last_weight * 1.10 / 2.5) * 2.5

    new_reps = parsed[0] if parsed else last_reps
    return {
        "weight": new_weight,
        "reps": new_reps,
        "decision": "increase",
        "reason": (
            f"Все подходы достигли верхней границы повторений, поэтому вес увеличен "
            f"с {last_weight} до {new_weight} кг."
        ),
    }


def polish_reason(
    base: dict, exercise_name: str, profile: dict | None = None
) -> str:
    """Улучшить текст объяснения через LLM с безопасным откатом.

    Args:
        base: Результат детерминированного расчёта прогрессии.
        exercise_name: Название упражнения.
        profile: Профиль пользователя для контекстного текста.

    Returns:
        Отредактированное объяснение либо исходный текст при ошибке LLM.
    """
    profile_block = ""
    if profile:
        profile_block = f"Цель пользователя: {profile.get('goal')}. "

    prompt = f"""Перепиши объяснение для упражнения "{exercise_name}" одним предложением на русском.
{profile_block}Исходное объяснение: {base['reason']}
Решение: вес {base['weight']} кг, повторения {base['reps']}.
Не меняй цифры. Не добавляй новую информацию. Ответь ТОЛЬКО текстом предложения, без кавычек и JSON."""

    try:
        response = client.chat.completions.create(
            model=settings.polza_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
        )
        text = (response.choices[0].message.content or "").strip()
        # Защита: если модель вернула что-то странное — откат
        if len(text) < 10 or len(text) > 300:
            return base["reason"]
        return text
    except Exception:
        return base["reason"]


def generate_weekly_plan(profile: dict) -> Optional[dict]:
    """Сгенерировать трёхдневную недельную программу через LLM.

    Args:
        profile: Данные пользователя для персонализации программы.

    Returns:
        Словарь с ключом ``weekly_plan`` либо ``None`` при некорректном JSON.
    """

    goal_map = {
        "strength": "сила", "hypertrophy": "гипертрофия",
        "endurance": "выносливость", "fat_loss": "жиросжигание",
    }
    prompt = f"""Ты — персональный тренер. Составь недельную программу для новичка.
Профиль: пол {profile.get('sex')}, рост {profile.get('height_cm')} см, вес {profile.get('weight_kg')} кг, возраст {profile.get('age')} лет, цель — {goal_map.get(profile.get('goal'), profile.get('goal'))}.
Требования:
- 3 тренировочных дня: День 1 — Push (грудь/плечи/трицепс), День 2 — Pull (спина/бицепс), День 3 — Legs (ноги/кор).
- Каждый день 4 упражнения, для каждого: название, подходы (3), повторения (8-12).
- Упражнения должны быть базовыми и доступными в обычном тренажёрном зале.
- Ответь СТРОГО в JSON: {{"weekly_plan": [{{"day": "День 1 — Push", "exercises": [{{"name": "Жим лёжа", "sets": 3, "reps": "8-12"}}]}}]}}
"""
    response = client.chat.completions.create(
        model=settings.polza_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5,
    )
    return extract_json(response.choices[0].message.content)
