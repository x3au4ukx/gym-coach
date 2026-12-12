import streamlit as st
import requests

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="Gym Coach", page_icon="🏋️")
st.title("🏋️ Gym Coach")
st.caption("LLM-ассистент для трекинга тренировок")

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
        st.write("Список упражнений:")
        for ex in exercises:
            st.write(f"- #{ex['id']} — {ex['name']}")
    else:
        st.info("Пока нет упражнений. Добавь первое выше.")

# --- Блок 2: добавить подход ---
st.header("2. Записать подход")

r = requests.get(f"{API_URL}/exercises")
exercises = r.json() if r.status_code == 200 else []

if exercises:
    exercise_options = {f"#{e['id']} — {e['name']}": e["id"] for e in exercises}
    selected = st.selectbox("Упражнение", list(exercise_options.keys()))
    exercise_id = exercise_options[selected]

    col1, col2, col3 = st.columns(3)
    with col1:
        weight = st.number_input("Вес, кг", min_value=0.0, step=2.5, value=60.0)
    with col2:
        reps = st.number_input("Повторения", min_value=1, max_value=100, value=8)
    with col3:
        date = st.date_input("Дата")

    feeling = st.text_input("Самочувствие (необязательно)", placeholder="нормально / тяжело / болит плечо")

    if st.button("Сохранить подход"):
        payload = {
            "exercise_id": exercise_id,
            "weight": weight,
            "reps": reps,
            "date": date.isoformat(),
            "feeling": feeling or None,
        }
        r = requests.post(f"{API_URL}/sets", json=payload)
        if r.status_code == 200:
            st.success("Подход сохранён")
        else:
            st.error(f"Ошибка: {r.json().get('detail', r.text)}")

    # --- Блок 3: история и рекомендация ---
    st.header("3. История и рекомендация")

    r = requests.get(f"{API_URL}/sets/{exercise_id}")
    if r.status_code == 200 and r.json():
        sets = r.json()
        st.write(f"Последние подходы ({len(sets)}):")
        st.table(
            [
                {
                    "Дата": s["date"],
                    "Вес": s["weight"],
                    "Повторения": s["reps"],
                    "Самочувствие": s["feeling"] or "—",
                }
                for s in sets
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