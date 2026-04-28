import cv2
import mediapipe as mp
import numpy as np
import pyttsx3
import tkinter as tk
from tkinter import scrolledtext
import threading
import pyautogui
from fer import FER
import time
import datetime

# --- Inicialización de voz ---
voz = pyttsx3.init()
voz.setProperty('rate', 165)
voz.setProperty('volume', 1.0)

def hablar(texto):
    consola.insert(tk.END, "💬 " + texto + "\n")
    consola.yview(tk.END)
    voz.say(texto)
    voz.runAndWait()

# --- Función de gestos ---
mp_manos = mp.solutions.hands
manos = mp_manos.Hands(max_num_hands=1)
dibujo = mp.solutions.drawing_utils

def detectar_gestos(frame):
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    resultado = manos.process(frame_rgb)
    if resultado.multi_hand_landmarks:
        for hand_landmarks in resultado.multi_hand_landmarks:
            dibujo.draw_landmarks(frame, hand_landmarks, mp_manos.HAND_CONNECTIONS)
            dedos = [8, 12, 16, 20]
            contador = 0
            for dedo in dedos:
                if hand_landmarks.landmark[dedo].y < hand_landmarks.landmark[dedo - 2].y:
                    contador += 1
            return contador  # Número de dedos extendidos
    return -1

# --- Emociones con FER ---
detector_emociones = FER()

def detectar_emocion(frame):
    emociones = detector_emociones.detect_emotions(frame)
    if emociones:
        emocion_principal = max(emociones[0]['emotions'], key=emociones[0]['emotions'].get)
        return emocion_principal
    return "Desconocida"

# --- Procesar comandos ---
def ejecutar_orden(orden):
    orden = orden.lower().strip()
    log_ordenes.append(f"[{datetime.datetime.now()}] → {orden}")
    if "pantalla" in orden:
        hablar("Capturando pantalla.")
        screenshot = pyautogui.screenshot()
        screenshot.save("captura_pantalla.png")
    elif "hora" in orden:
        hora = time.strftime("%H:%M:%S")
        hablar(f"La hora actual es {hora}")
    elif "emocion" in orden:
        emocion = detectar_emocion(ultima_frame)
        hablar(f"Detecto que estás {emocion}")
    elif "salir" in orden or "terminar" in orden:
        hablar("Cerrando el sistema JARVIS. Hasta luego.")
        ventana.destroy()
    else:
        hablar("Orden no reconocida, intenta otra.")

# --- Hilo de cámara ---
def iniciar_camara():
    global ultima_frame
    cap = cv2.VideoCapture(0)
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        ultima_frame = frame.copy()
        frame_mostrar = frame.copy()

        # Gesto
        gesto = detectar_gestos(frame_mostrar)
        if gesto != -1:
            cv2.putText(frame_mostrar, f"Gesto: {gesto} dedo(s)", (10, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
            if gesto == 1:
                hablar("Has levantado un dedo: Acción confirmada.")
            elif gesto == 5:
                hablar("Has levantado toda la mano.")

        # Mostrar cámara
        cv2.imshow("🧠 Sistema Visual - Ultra Jarvis", frame_mostrar)
        if cv2.waitKey(1) & 0xFF == 27:  # ESC
            break
    cap.release()
    cv2.destroyAllWindows()

# --- GUI (Interfaz gráfica) ---
def procesar_entrada():
    orden = entrada_usuario.get()
    entrada_usuario.delete(0, tk.END)
    ejecutar_orden(orden)

ventana = tk.Tk()
ventana.title("🧠 JARVIS - Asistente Inteligente")
ventana.geometry("700x500")
ventana.configure(bg="#1e1e1e")

titulo = tk.Label(ventana, text="J.A.R.V.I.S - Sistema Avanzado", font=("Helvetica", 18, "bold"),
                  fg="#00ffcc", bg="#1e1e1e")
titulo.pack(pady=10)

consola = scrolledtext.ScrolledText(ventana, width=80, height=20, bg="#121212", fg="#00ffcc",
                                    font=("Courier", 10))
consola.pack(pady=10)

entrada_usuario = tk.Entry(ventana, width=70, font=("Helvetica", 12))
entrada_usuario.pack(pady=5)
entrada_usuario.bind("<Return>", lambda event: procesar_entrada())

boton = tk.Button(ventana, text="Ejecutar", command=procesar_entrada,
                  font=("Helvetica", 12), bg="#333", fg="#fff")
boton.pack(pady=10)

# Log de órdenes
log_ordenes = []
ultima_frame = np.zeros((480, 640, 3), dtype=np.uint8)

# Lanzar hilos
threading.Thread(target=iniciar_camara, daemon=True).start()

hablar("Bienvenido, soy JARVIS, tu asistente visual inteligente.")

ventana.mainloop()
