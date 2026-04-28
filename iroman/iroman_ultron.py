import cv2
import mediapipe as mp
import numpy as np
import pyttsx3
import pyautogui
import threading
import requests
import wikipedia
import datetime
import webbrowser
import subprocess
import time
import json
import platform
import psutil
import tkinter as tk
from tkinter import scrolledtext, messagebox
from fer import FER
import speech_recognition as sr
import random
import os

# --- Configuración inicial ---

# Voz
engine = pyttsx3.init()
engine.setProperty('rate', 160)
voices = engine.getProperty('voices')
engine.setProperty('voice', voices[0].id)  # Cambia a 1 o 2 para otras voces

# Emociones
emotion_detector = FER(mtcnn=True)

# Gestos (MediaPipe manos)
mp_hands = mp.solutions.hands
hands_detector = mp_hands.Hands(max_num_hands=2)
mp_draw = mp.solutions.drawing_utils

# Variables globales
camera_active = True
gesture_control_active = False
last_emotion = ""
listening = True
voice_command_queue = []
log_file = "ironman_log.txt"
system_start_time = datetime.datetime.now()

# Wikipedia idioma
wikipedia.set_lang("es")

# Reconocimiento de voz
recognizer = sr.Recognizer()
mic = sr.Microphone()

# --- Funciones básicas ---

def log(message):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")

def speak(text):
    log(f"Jarvis dice: {text}")
    engine.say(text)
    engine.runAndWait()

def listen_voice_command(timeout=5):
    global listening
    with mic as source:
        recognizer.adjust_for_ambient_noise(source)
        try:
            audio = recognizer.listen(source, timeout=timeout)
            command = recognizer.recognize_google(audio, language='es-ES')
            log(f"Comando voz reconocido: {command}")
            return command.lower()
        except Exception as e:
            log(f"Error reconocimiento voz: {str(e)}")
            return ""

def open_url(url):
    webbrowser.open(url)

def get_current_time():
    now = datetime.datetime.now()
    return now.strftime("%H:%M:%S")

def get_current_date():
    now = datetime.datetime.now()
    return now.strftime("%d/%m/%Y")

def get_system_info():
    info = {
        "Sistema": platform.system(),
        "Release": platform.release(),
        "Versión": platform.version(),
        "CPU": platform.processor(),
        "Memoria RAM": f"{round(psutil.virtual_memory().total / (1024 ** 3), 2)} GB",
        "Uso CPU": f"{psutil.cpu_percent()}%",
        "Uso RAM": f"{psutil.virtual_memory().percent}%",
        "Tiempo encendido": str(datetime.datetime.now() - system_start_time).split('.')[0]
    }
    return info

def format_system_info(info):
    lines = [f"{k}: {v}" for k,v in info.items()]
    return "\n".join(lines)

# --- Comandos personalizados ---

def command_status():
    info = get_system_info()
    status = f"Sistema operativo: {info['Sistema']} {info['Release']}\n"\
             f"CPU: {info['CPU']}\nMemoria RAM total: {info['Memoria RAM']}\n"\
             f"Uso CPU actual: {info['Uso CPU']}\nUso RAM actual: {info['Uso RAM']}\n"\
             f"Tiempo de actividad: {info['Tiempo encendido']}"
    speak("Mostrando estado del sistema.")
    insert_text(status)

def command_time():
    t = get_current_time()
    speak(f"La hora actual es {t}")
    insert_text(f"Hora actual: {t}")

def command_date():
    d = get_current_date()
    speak(f"Hoy es {d}")
    insert_text(f"Fecha actual: {d}")

def command_wikipedia(query):
    try:
        speak(f"Buscando {query} en Wikipedia")
        summary = wikipedia.summary(query, sentences=3)
        insert_text(f"Wikipedia dice:\n{summary}")
        speak(summary)
    except Exception:
        speak("No encontré información sobre eso.")
        insert_text("Wikipedia no encontró información.")

def command_open_website(site):
    url = ""
    if "youtube" in site:
        url = "https://www.youtube.com"
    elif "google" in site:
        url = "https://www.google.com"
    elif "facebook" in site:
        url = "https://www.facebook.com"
    elif "twitter" in site:
        url = "https://www.twitter.com"
    else:
        url = f"https://www.{site}.com"
    speak(f"Abriendo {site}")
    open_url(url)
    insert_text(f"Abriendo sitio: {url}")

def command_play_music():
    speak("Reproduciendo música predeterminada")
    # Cambia ruta a una carpeta con mp3s en tu PC
    music_folder = os.path.expanduser("~/Music")
    if os.path.exists(music_folder):
        files = [f for f in os.listdir(music_folder) if f.endswith(".mp3")]
        if files:
            song = random.choice(files)
            song_path = os.path.join(music_folder, song)
            speak(f"Reproduciendo {song}")
            if platform.system() == "Windows":
                os.startfile(song_path)
            else:
                subprocess.Popen(["open", song_path])
        else:
            speak("No encontré canciones en la carpeta Música.")
    else:
        speak("No pude encontrar la carpeta Música.")

def command_take_screenshot():
    speak("Tomando captura de pantalla")
    screenshot = pyautogui.screenshot()
    filename = f"screenshot_{int(time.time())}.png"
    screenshot.save(filename)
    insert_text(f"Captura guardada como {filename}")

def command_open_app(app):
    speak(f"Intentando abrir {app}")
    # Solo ejemplos básicos para Windows
    app_paths = {
        "notepad": "notepad.exe",
        "calculadora": "calc.exe",
        "paint": "mspaint.exe",
        "explorador": "explorer.exe",
    }
    path = app_paths.get(app.lower())
    if path:
        try:
            subprocess.Popen(path)
            insert_text(f"{app} abierto")
        except Exception as e:
            speak(f"No pude abrir {app}")
            insert_text(f"Error abrir {app}: {str(e)}")
    else:
        speak("Aplicación no reconocida")

def command_close_app(app):
    speak(f"Intentando cerrar {app}")
    # Ejemplo básico para Windows con nombre de proceso
    process_names = {
        "notepad": "notepad.exe",
        "calculadora": "Calculator.exe",
        "paint": "mspaint.exe",
        "explorador": "explorer.exe",
    }
    pname = process_names.get(app.lower())
    if pname:
        for proc in psutil.process_iter():
            if proc.name().lower() == pname.lower():
                proc.terminate()
                insert_text(f"{app} cerrado")
                speak(f"{app} cerrado")
                break
    else:
        speak("Aplicación no reconocida")

def command_news():
    # Usa un API de noticias o página RSS - simplificado
    url = "https://newsapi.org/v2/top-headlines?country=us&apiKey=tu_api_key"
    # Necesitas una API key real para esto, aquí solo placeholder
    try:
        r = requests.get(url)
        news = r.json()
        if news["status"] == "ok":
            articles = news["articles"][:5]
            for art in articles:
                insert_text(f"Noticia: {art['title']}")
                speak(art['title'])
        else:
            speak("No pude obtener noticias.")
    except Exception:
        speak("Error al obtener noticias.")

def command_clima(ciudad):
    try:
        api_key = "tu_api_clima_api_key"  # Consigue tu API key en openweathermap.org
        url = f"http://api.openweathermap.org/data/2.5/weather?q={ciudad}&appid={api_key}&lang=es&units=metric"
        r = requests.get(url)
        data = r.json()
        if data.get("weather"):
            desc = data["weather"][0]["description"]
            temp = data["main"]["temp"]
            speak(f"El clima en {ciudad} es {desc} con {temp} grados centígrados")
            insert_text(f"Clima en {ciudad}: {desc}, {temp}°C")
        else:
            speak("No encontré el clima para esa ciudad.")
    except Exception:
        speak("Error consultando el clima.")

# --- Gestos ---

def get_finger_states(hand_landmarks):
    fingers = []
    tips = [4, 8, 12, 16, 20]
    # Pulgar
    if hand_landmarks.landmark[tips[0]].x < hand_landmarks.landmark[tips[0]-1].x:
        fingers.append(1)
    else:
        fingers.append(0)
    # Otros dedos
    for tip in tips[1:]:
        if hand_landmarks.landmark[tip].y < hand_landmarks.landmark[tip - 2].y:
            fingers.append(1)
        else:
            fingers.append(0)
    return fingers

def interpret_gesture(fingers):
    total = sum(fingers)
    if total == 5:
        return "mano_abierta"
    elif total == 0:
        return "puño"
    elif fingers[1] == 1 and total == 1:
        return "dedo_indice"
    elif fingers[1] == 1 and fingers[2] == 1 and total == 2:
        return "victoria"
    else:
        return "ninguno"

# --- Cámara y detección ---

def process_camera():
    global camera_active, last_emotion, gesture_control_active
    cap = cv2.VideoCapture(0)
    prev_x, prev_y = 0, 0
    smooth_factor = 0.3

    while True:
        if not camera_active:
            time.sleep(0.1)
            continue
        ret, frame = cap.read()
        if not ret:
            break

        img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands_detector.process(img_rgb)

        # Emociones
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        emotion_results = emotion_detector.detect_emotions(frame)
        if emotion_results:
            dominant_emotion = max(emotion_results[0]["emotions"], key=emotion_results[0]["emotions"].get)
            if dominant_emotion != last_emotion:
                last_emotion = dominant_emotion
                speak(f"Detecto emoción: {dominant_emotion}")

        # Dibujar manos y procesar gestos
        if results.multi_hand_landmarks:
            for handLms in results.multi_hand_landmarks:
                mp_draw.draw_landmarks(frame, handLms, mp_hands.HAND_CONNECTIONS)
                if gesture_control_active:
                    fingers = get_finger_states(handLms)
                    gesture = interpret_gesture(fingers)
                    if gesture == "mano_abierta":
                        speak("Mano abierta detectada")
                    elif gesture == "puño":
                        speak("Puño detectado")
                    elif gesture == "dedo_indice":
                        pyautogui.click()
                        speak("Click simulado")
                    elif gesture == "victoria":
                        pyautogui.scroll(100)
                        speak("Scroll hacia arriba")

        cv2.imshow("Ironman VISION", frame)
        if cv2.waitKey(1) & 0xFF == 27:  # ESC para salir cámara
            camera_active = False
            break
    cap.release()
    cv2.destroyAllWindows()

# --- Interfaz gráfica ---

root = tk.Tk()
root.title("IRONMAN AI SYSTEM")
root.geometry("1100x700")
root.configure(bg="black")

# Área texto salida con scroll
output = scrolledtext.ScrolledText(root, bg="black", fg="cyan", font=("Courier", 14), state="disabled", wrap="word")
output.pack(fill="both", expand=True, padx=10, pady=10)

def insert_text(text):
    output.config(state="normal")
    output.insert("end", text + "\n")
    output.see("end")
    output.config(state="disabled")
    log(text)

# Entrada y botón para comandos IA
frame_entry = tk.Frame(root, bg="black")
frame_entry.pack(fill="x", padx=10, pady=5)

entry = tk.Entry(frame_entry, bg="gray20", fg="white", font=("Courier", 14))
entry.pack(side="left", fill="x", expand=True, padx=(0,10))

def handle_command(text):
    text = text.lower()
    insert_text(f"Comando recibido: {text}")

    if "hora" in text:
        command_time()
    elif "fecha" in text:
        command_date()
    elif "estado" in text or "sistema" in text:
        command_status()
    elif "wikipedia" in text:
        query = text.replace("wikipedia", "").strip()
        if query:
            command_wikipedia(query)
        else:
            speak("Por favor, dime qué quieres buscar en Wikipedia.")
    elif "abrir" in text:
        site = text.replace("abrir", "").strip()
        command_open_website(site)
    elif "música" in text or "musica" in text:
        command_play_music()
    elif "captura" in text or "pantalla" in text or "screenshot" in text:
        command_take_screenshot()
    elif "abrir aplicación" in text or "abrir app" in text:
        app = text.replace("abrir aplicación", "").replace("abrir app", "").strip()
        command_open_app(app)
    elif "cerrar aplicación" in text or "cerrar app" in text:
        app = text.replace("cerrar aplicación", "").replace("cerrar app", "").strip()
        command_close_app(app)
    elif "noticias" in text or "news" in text:
        command_news()
    elif "clima" in text:
        city = text.replace("clima", "").strip()
        command_clima(city)
    elif "activar control gestos" in text:
        global gesture_control_active
        gesture_control_active = True
        insert_text("Control gestos ACTIVADO")
        speak("Control por gestos activado")
    elif "desactivar control gestos" in text:
        gesture_control_active = False
        insert_text("Control gestos DESACTIVADO")
        speak("Control por gestos desactivado")
    elif "abrir cámara" in text:
        global camera_active
        camera_active = True
        insert_text("Cámara ACTIVADA")
        speak("Cámara activada")
    elif "cerrar cámara" in text:
        camera_active = False
        insert_text("Cámara DESACTIVADA")
        speak("Cámara desactivada")
    elif "salir" in text or "cerrar sistema" in text:
        speak("Cerrando sistema Ironman. Hasta luego.")
        root.quit()
    else:
        speak("Comando no reconocido. Intenta otra vez.")
        insert_text("Comando no reconocido.")

btn_send = tk.Button(frame_entry, text="Enviar Comando", bg="gray20", fg="white", font=("Courier", 12),
                     command=lambda: handle_command(entry.get()))
btn_send.pack(side="right")

entry.bind("<Return>", lambda event: handle_command(entry.get()))

# Botones rápidos
frame_buttons = tk.Frame(root, bg="black")
frame_buttons.pack(fill="x", padx=10, pady=5)

def quick_cmd(cmd):
    insert_text(f"Comando rápido: {cmd}")
    handle_command(cmd)

buttons = [
    ("Hora", "hora"),
    ("Fecha", "fecha"),
    ("Estado", "estado del sistema"),
    ("Abrir YouTube", "abrir youtube"),
    ("Abrir Google", "abrir google"),
    ("Reproducir Música", "reproducir música"),
    ("Captura Pantalla", "tomar captura"),
    ("Activar Control Gestos", "activar control gestos"),
    ("Desactivar Control Gestos", "desactivar control gestos"),
    ("Abrir Cámara", "abrir cámara"),
    ("Cerrar Cámara", "cerrar cámara"),
    ("Salir", "salir")
]

for (text, cmd) in buttons:
    b = tk.Button(frame_buttons, text=text, bg="gray20", fg="white", font=("Courier", 12), command=lambda c=cmd: quick_cmd(c))
    b.pack(side="left", padx=5)

# --- Hilo para cámara ---
camera_thread = threading.Thread(target=process_camera, daemon=True)
camera_thread.start()

# --- Hilo para reconocimiento voz (opcional) ---
def voice_listener():
    global listening
    while listening:
        command = listen_voice_command(timeout=7)
        if command:
            voice_command_queue.append(command)
            insert_text(f"Comando por voz: {command}")
            handle_command(command)
        time.sleep(0.5)

voice_thread = threading.Thread(target=voice_listener, daemon=True)
voice_thread.start()

# --- Mensaje bienvenida ---
insert_text("🧠 Ironman AI iniciado y listo para recibir comandos.")
speak("Sistema Ironman activado y listo para ayudarte.")

# --- Ejecutar GUI ---
root.mainloop()

# --- Finalización ---
listening = False
camera_active = False
speak("Sistema cerrado. Hasta luego.")
log("Sistema cerrado con éxito.")
