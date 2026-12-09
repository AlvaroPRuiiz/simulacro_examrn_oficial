"""Frontend Streamlit (HECHO, no tocar).

Arranque, desde la raiz del proyecto:  uv run streamlit run frontend/app.py
Necesita la API en marcha (uv run uvicorn app.main:app).
"""
import streamlit as st

import cliente_api

COLORES = {"bajo": "green", "medio": "orange", "alto": "red"}

st.set_page_config(page_title="Riesgo de falta", page_icon="🩺")
st.title("🩺 ¿Faltará el paciente a su cita?")
st.caption("Datos sintéticos · Simulacro de examen · Operación de Modelos (MUIAAp)")

with st.form("cita"):
    col1, col2 = st.columns(2)
    edad = col1.number_input("Edad", min_value=0, max_value=150, value=45)
    especialidad = col2.selectbox("Especialidad", ["general", "pediatria", "dermatologia", "traumatologia"])
    antelacion = col1.number_input("Días de antelación", min_value=0, max_value=400, value=10)
    distancia = col2.number_input("Distancia (km)", min_value=0.0, max_value=500.0, value=5.0)
    previas = col1.number_input("Citas previas", min_value=0, max_value=500, value=4)
    faltas = col2.number_input("Faltas previas", min_value=0, max_value=500, value=0)
    sms = st.checkbox("Se le ha enviado un recordatorio por SMS", value=True)
    enviado = st.form_submit_button("Calcular riesgo", type="primary")

if enviado:
    valores = {
        "edad": edad,
        "especialidad": especialidad,
        "dias_antelacion": antelacion,
        "distancia_km": distancia,
        "recordatorio_sms": sms,
        "citas_previas": previas,
        "faltas_previas": faltas,
    }
    with st.spinner("Consultando la API..."):
        respuesta = cliente_api.consultar(valores)

    if respuesta.ok:
        prediccion = respuesta.prediccion
        st.metric("Probabilidad de falta", f"{prediccion.probabilidad_falta:.0%}")
        st.markdown(f"Riesgo: :{COLORES[prediccion.riesgo]}[**{prediccion.riesgo.upper()}**]")
        st.caption(f"Modelo {prediccion.version_modelo}")
    else:
        st.error("No se ha podido calcular el riesgo:")
        for mensaje in respuesta.errores:
            st.markdown(f"- {mensaje}")
