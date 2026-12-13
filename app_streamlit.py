"""Streamlit-интерфейс для REST API Gym Coach."""

import os

import streamlit as st
import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Gym Coach", page_icon="🏋️")
st.title("🏋️ Gym Coach")
st.caption("LLM-ассистент для трекинга тренировок")

st.header("Мой профиль")

r = requests.get(f"{API_URL}/profile")
if r.status_code == 200:
    profile = r.json()
else:
    profile = {"goal": "hypertrophy", "sex": "male", "height_cm": 178, "weight_kg": 72, "age": 36}

with st.form("profile_form"):
    goal = st.selectbox(
        "Цель",
        options=["strength", "hypertrophy", "endurance", "fat_loss"],
        index=["strength", "hypertrophy", "endurance", "fat_loss"].index(profile["goal"]),
        format_func=lambda x: {
            "strength": "Сила",
            "hypertrophy": "Гипертрофия (масса)",
            "endurance": "Выносливость",
            "fat_loss": "Жиросжигание",
        }[x],
    )
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        sex = st.selectbox("Пол", ["male", "female"], index=0 if profile["sex"] == "male" else 1, format_func=lambda x: "Мужской" if x == "male" else "Женский")
    with col2:
        height_cm = st.number_input("Рост, см", min_value=100, max_value=250, value=profile.get("height_cm") or 180)
    with col3:
        weight_kg = st.number_input("Вес, кг", min_value=30.0, max_value=300.0, value=float(profile.get("weight_kg") or 80.0))
    with col4:
        age = st.number_input("Возраст", min_value=10, max_value=100, value=profile.get("age") or 25)

    if st.form_submit_button("Сохранить профиль"):
        payload = {"goal": goal, "sex": sex, "height_cm": height_cm, "weight_kg": weight_kg, "age": age}
        r = requests.put(f"{API_URL}/profile", json=payload)
        if r.status_code == 200:
            st.success("Профиль сохранён")
        else:
            st.error(f"Ошибка: {r.json().get('detail', r.text)}")

st.header("Недельная программа")
if st.button("Сгенерировать программу"):
    with st.spinner("LLM составляет план..."):
        r = requests.get(f"{API_URL}/program")
        if r.status_code == 200:
            plan = r.json()["weekly_plan"]
            st.session_state["plan"] = plan
            for day in plan:
                st.subheader(day["day"])
                st.table([{"Упражнение": e["name"], "Подходы": e["sets"], "Повторения": e["reps"]} for e in day["exercises"]])
        else:
            st.error(r.json().get("detail", r.text))

if "plan" in st.session_state:
    if st.button("Добавить все упражнения в мой список"):
        added = 0
        for day in st.session_state["plan"]:
            day_label = day["day"]
            short_day = day_label.split("—")[-1].strip() if "—" in day_label else day_label
            for e in day["exercises"]:
                res = requests.post(
                    f"{API_URL}/exercises",
                    json={
                        "name": e["name"],
                        "day": short_day,
                        "target_reps": e.get("reps"),  # "8-12"
                    },
                )
                if res.status_code == 200:
                    added += 1
        st.success(f"Добавлено {added} упражнений")

# --- Блок 1: добавить упражнение ---
st.header("1. Упражнения")

with st.form("add_exercise"):
    name = st.text_input("Название упражнения", placeholder="Жим лёжа")
    submitted = st.form_submit_button("Добавить")
    if submitted and name:
        r = requests.post(f"{API_URL}/exercises", json={"name": name})
        if r.status_code == 200:
            st.success(f"Добавлено: {r.json()['name']}")
        else:
            st.error(f"Ошибка: {r.json().get('detail', r.text)}")

r = requests.get(f"{API_URL}/exercises")
if r.status_code == 200:
    exercises = r.json()
    if exercises:
        days_order = ["Push", "Pull", "Legs", None]
        day_titles = {"Push": "День 1 — Push (грудь/плечи/трицепс)", "Pull": "День 2 — Pull (спина/бицепс)", "Legs": "День 3 — Legs (ноги/кор)", None: "Другие упражнения"}
        for day_key in days_order:
            group = [e for e in exercises if e.get("day") == day_key]
            if group:
                st.subheader(day_titles[day_key])
                for ex in group:
                    st.write(f"- #{ex['id']} — {ex['name']}")
    else:
        st.info("Пока нет упражнений.")

# --- Блок 2: добавить подход ---
st.header("2. Записать подход")

r = requests.get(f"{API_URL}/exercises")
exercises = r.json() if r.status_code == 200 else []

if exercises:
    options = {}
    for day_key in ["Push", "Pull", "Legs", None]:
        group = [e for e in exercises if e.get("day") == day_key]
        for e in group:
            label = f"[{day_key or '—'}] #{e['id']} — {e['name']}"
            options[label] = e["id"]
    selected = st.selectbox("Упражнение", list(options.keys()))
    exercise_id = options[selected]

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        weight = st.number_input("Вес, кг", min_value=0.0, step=2.5, value=60.0)
    with col2:
        reps = st.number_input("Повторения", min_value=1, max_value=100, value=8)
    with col3:
        sets_count = st.number_input("Подходов", min_value=1, max_value=20, value=3)
    with col4:
        date = st.date_input("Дата")

    feeling = st.text_input(
        "Самочувствие (необязательно)", placeholder="нормально / тяжело / болит плечо"
    )

    if st.button("Сохранить запись"):
        payload = {
            "exercise_id": exercise_id,
            "weight": weight,
            "reps": reps,
            "sets_count": sets_count,
            "date": date.isoformat(),
            "feeling": feeling or None,
        }
        r = requests.post(f"{API_URL}/entries", json=payload)
        if r.status_code == 200:
            st.success("Запись сохранена")
        else:
            st.error(f"Ошибка: {r.json().get('detail', r.text)}")

    st.header("3. История и рекомендация")

    r = requests.get(f"{API_URL}/entries/{exercise_id}")
    if r.status_code == 200 and r.json():
        entries = r.json()
        st.write(f"Последние записи ({len(entries)}):")
        st.table(
            [
                {
                    "Дата": e["date"],
                    "Вес": e["weight"],
                    "Повторения": e["reps"],
                    "Подходов": e["sets_count"],
                    "Самочувствие": e["feeling"] or "—",
                }
                for e in entries
            ]
        )
    else:
        st.info("Истории пока нет.")

    if st.button("🤖 Что делать дальше?"):
        with st.spinner("LLM думает..."):
            r = requests.get(f"{API_URL}/suggest/{exercise_id}")
            print("STATUS:", r.status_code)
            print("TEXT:", r.text[:500])  # первые 500 символов
            if r.status_code == 200:
                data = r.json()
                s = data["suggestion"]
                st.success(f"Рекомендация для «{data['exercise']}»")
                st.metric("Вес", f"{s['weight']} кг")
                st.metric("Повторения", s["reps"])
                st.info(f"Почему: {s['reason']}")
            else:
                st.error(f"Ошибка: {r.json().get('detail', r.text)}")
else:
    st.warning("Сначала добавь хотя бы одно упражнение.")
