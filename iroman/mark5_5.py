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

# --- Inicialización de voz ---
engine = pyttsx3.init()
engine.setProperty("rate", 160)

def speak(text):
    engine.say(text)
    engine.runAndWait()

# --- Reconocimiento facial y gestual ---
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1)
mp_draw = mp.solutions.drawing_utils
detector_emocion = FER()

mostrar_video = False
procesando = False

# --- Funciones principales ---
def analizar_gestos(frame):
    global procesando
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(frame_rgb)
    if results.multi_hand_landmarks:
        for hand_landmarks in results.multi_hand_landmarks:
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            dedos = []
            for id in [8, 12, 16, 20]:
                if hand_landmarks.landmark[id].y < hand_landmarks.landmark[id - 2].y:
                    dedos.append(1)
                else:
                    dedos.append(0)
            total = sum(dedos)
            if not procesando:
                procesando = True
                if total == 0:
                    hablar("Modo combate activado")
                elif total == 5:
                    hablar("Sistema detenido")
                elif total == 1:
                    hablar("Explorando área")
                procesando = False
    return frame

def detectar_emocion(frame):
    emociones = detector_emocion.detect_emotions(frame)
    if emociones:
        emocion_principal = max(emociones[0]["emotions"], key=emociones[0]["emotions"].get)
        hablar(f"Detecto emoción: {emocion_principal}")

def mostrar_camara():
    global mostrar_video
    mostrar_video = True
    cap = cv2.VideoCapture(0)
    while mostrar_video:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)
        detectar_emocion(frame)
        frame = analizar_gestos(frame)
        cv2.imshow("CAMARA IRONMAN", frame)
        if cv2.waitKey(5) & 0xFF == 27:
            break
    cap.release()
    cv2.destroyAllWindows()

def hablar(texto):
    consola.insert(tk.END, "IA: " + texto + "\n")
    consola.see(tk.END)
    threading.Thread(target=speak, args=(texto,)).start()

def procesar_orden():
    orden = entrada.get().lower().strip()
    entrada.delete(0, tk.END)
    consola.insert(tk.END, "Tú: " + orden + "\n")
    consola.see(tk.END)

    comandos = {
        "luces": "Encendiendo luces",
        "exploración": "Modo exploración activado",
        "combate": "Modo combate activado",
        "emergencia": "Modo emergencia activado",
        "mostrar cámara": "Iniciando visión asistida",
        "ocultar cámara": "Desactivando visión asistida"
    }

    if orden in comandos:
        hablar(comandos[orden])
        if orden == "mostrar cámara":
            threading.Thread(target=mostrar_camara).start()
        elif orden == "ocultar cámara":
            global mostrar_video
            mostrar_video = False
    else:
        # Buscar en Wikipedia si no es comando
        try:
            url = f"https://es.wikipedia.org/api/rest_v1/page/summary/{orden.replace(' ', '_')}"
            res = requests.get(url).json()
            if 'extract' in res:
                hablar(res['extract'])
            else:
                hablar("No encontré información.")
        except:
            hablar("Error al buscar en Wikipedia.")

# --- Interfaz gráfica (Tkinter) ---
ventana = tk.Tk()
ventana.title("IA Ironman Fluida")
ventana.geometry("620x460")
ventana.configure(bg="#121212")

etiqueta = tk.Label(ventana, text="IRONMAN IA", font=("Segoe UI", 16), fg="cyan", bg="#121212")
etiqueta.pack(pady=10)

consola = scrolledtext.ScrolledText(ventana, width=72, height=16, bg="black", fg="lime", font=("Consolas", 10))
consola.pack(padx=10, pady=5)

entrada = tk.Entry(ventana, font=("Consolas", 12), bg="#1e1e1e", fg="white", insertbackground="white", width=50)
entrada.pack(pady=5)
entrada.bind("<Return>", lambda e: procesar_orden())

boton_enviar = tk.Button(ventana, text="Ejecutar", command=procesar_orden, bg="cyan", fg="black", font=("Segoe UI", 10))
boton_enviar.pack()

hablar("Sistema Ironman cargado. Introduce una orden.")

ventana.mainloop()
