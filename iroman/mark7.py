# IronMan_Vision_3000_UltraPlusPlus.py
import cv2
import mediapipe as mp
import numpy as np
import tkinter as tk
from tkinter import scrolledtext
import pyttsx3
import threading
import pyautogui
import requests
from fer import FER
import time
import wikipedia

# Inicializar voz
engine = pyttsx3.init()
def speak(text):
    engine.say(text)
    engine.runAndWait()

# Variables globales
modo_ironman = False
modo_seguridad = False
orden_ia = ""
respuesta_ia = ""

# Función búsqueda en Wikipedia
def buscar_wikipedia(texto):
    try:
        resumen = wikipedia.summary(texto, sentences=2, auto_suggest=False)
        return resumen
    except:
        return "No se encontró información precisa."

# Emoción desde FER
def detectar_emocion(frame, detector):
    result = detector.top_emotion(frame)
    if result:
        return result[0]
    return "Neutral"

# Procesamiento de orden por texto
def procesar_orden(orden):
    global modo_ironman, modo_seguridad, respuesta_ia

    orden = orden.lower()
    respuesta_ia = ""

    if "activar ironman" in orden:
        modo_ironman = True
        respuesta_ia = "Modo Ironman activado."
    elif "desactivar ironman" in orden:
        modo_ironman = False
        respuesta_ia = "Modo Ironman desactivado."
    elif "modo seguridad" in orden:
        modo_seguridad = True
        respuesta_ia = "Modo seguridad activado."
    elif "buscar" in orden:
        tema = orden.replace("buscar", "").strip()
        respuesta_ia = buscar_wikipedia(tema)
    else:
        respuesta_ia = "Orden no reconocida."

    speak(respuesta_ia)

# 🚀 Cargar clasificador de rostro
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# 🚨 Visión mejorada con reconocimiento de rostro
def vision_loop():
    global modo_ironman, modo_seguridad

    cap = cv2.VideoCapture(0)
    detector_emocion = FER()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)
        emotion = detectar_emocion(frame, detector_emocion)

        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 255, 0), 2)

            if modo_ironman:
                cv2.putText(frame, "Bienvenido Frank", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
                speak("Identidad reconocida: Frank")
            elif modo_seguridad:
                cv2.putText(frame, "INTRUSO DETECTADO", (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                speak("Intruso detectado")

        if modo_ironman:
            cv2.putText(frame, "IRONMAN MODE ON", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 50, 50), 2)
            cv2.putText(frame, f"Emocion: {emotion}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 200, 255), 2)

        if modo_seguridad:
            cv2.putText(frame, "!! ALERTA DE SEGURIDAD ACTIVADA !!", (10, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

        cv2.imshow("IronMan_Vision_3000_UltraPlusPlus", frame)

        if cv2.waitKey(1) == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

# 🧠 Interfaz
def enviar_orden():
    global orden_ia
    orden_ia = entrada.get()
    entrada.delete(0, tk.END)
    hilo = threading.Thread(target=procesar_orden, args=(orden_ia,))
    hilo.start()

def iniciar_sistema():
    hilo = threading.Thread(target=vision_loop)
    hilo.start()

# GUI
ventana = tk.Tk()
ventana.title("IronMan Vision 3000 Ultra++")
ventana.configure(bg="#0c0c0c")

tk.Label(ventana, text="Introduce una orden:", bg="#0c0c0c", fg="white", font=("Arial", 12)).pack()
entrada = tk.Entry(ventana, width=50)
entrada.pack(pady=5)

boton_orden = tk.Button(ventana, text="Enviar", command=enviar_orden, bg="#1f1f1f", fg="white", font=("Arial", 10))
boton_orden.pack(pady=3)

boton_inicio = tk.Button(ventana, text="Iniciar Sistema Visual", command=iniciar_sistema, bg="green", fg="white", font=("Arial", 11, "bold"))
boton_inicio.pack(pady=10)

ventana.mainloop()
