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
from tkinter import ttk, scrolledtext, messagebox, filedialog
from fer import FER
import speech_recognition as sr
import random
import os
import openai
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# --- Configuración y carga config.json ---
CONFIG_FILE = "config.json"

def load_config():
    if not os.path.exists(CONFIG_FILE):
        messagebox.showerror("Error", f"No se encontró {CONFIG_FILE}. Crea el archivo con las API keys.")
        exit(1)
    with open(CONFIG_FILE, "r") as f:
        return json.load(f)

config = load_config()

# --- Inicialización OpenAI ---
openai.api_key = config.get("openai_api_key")

# --- Voz ---
engine = pyttsx3.init()
engine.setProperty('rate', config.get("voice_rate", 160))
engine.setProperty('volume', config.get("voice_volume", 1.0))
voices = engine.getProperty('voices')
voice_id = config.get("voice_id", 0)
if 0 <= voice_id < len(voices):
    engine.setProperty('voice', voices[voice_id].id)

def speak(text):
    log(f"Jarvis dice: {text}")
    engine.say(text)
    engine.runAndWait()

# --- Variables globales ---
emotion_detector = FER(mtcnn=True)
mp_hands = mp.solutions.hands
hands_detector = mp_hands.Hands(max_num_hands=2)
mp_draw = mp.solutions.drawing_utils
camera_active = False
gesture_control_active = False
last_emotion = ""
listening = True
voice_command_queue = []
system_start_time = datetime.datetime.now()
wikipedia.set_lang("es")

# --- Log ---
LOG_FILE = "ironman_log.txt"
def log(message):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")

# --- Reconocimiento de voz ---
recognizer = sr.Recognizer()
mic = sr.Microphone()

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
            return ""

# --- Funciones de sistema ---
def get_system_info():
    info = {
        "Sistema": platform.system(),
        "Release": platform.release(),
        "Versión": platform.version(),
        "CPU": platform.processor(),
        "Memoria RAM Total": f"{round(psutil.virtual_memory().total / (1024 ** 3), 2)} GB",
        "Uso CPU": f"{psutil.cpu_percent(interval=1)}%",
        "Uso RAM": f"{psutil.virtual_memory().percent}%",
        "Tiempo encendido": str(datetime.datetime.now() - system_start_time).split('.')[0]
    }
    return info

def format_system_info(info):
    return "\n".join([f"{k}: {v}" for k,v in info.items()])

# --- Comandos IA OpenAI ---
def ask_openai(prompt):
    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[
                {"role":"system","content":"Eres un asistente inteligente, cordial y profesional."},
                {"role":"user","content":prompt}
            ],
            max_tokens=300,
            temperature=0.7,
        )
        answer = response['choices'][0]['message']['content'].strip()
        return answer
    except Exception as e:
        return f"Error consultando la IA: {str(e)}"

# --- Funciones comando ---
def command_status():
    info = get_system_info()
    status = format_system_info(info)
    speak("Mostrando estado del sistema.")
    insert_text(status)
    update_system_graphs()

def command_time():
    t = datetime.datetime.now().strftime("%H:%M:%S")
    speak(f"La hora actual es {t}")
    insert_text(f"Hora actual: {t}")

def command_date():
    d = datetime.datetime.now().strftime("%d/%m/%Y")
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

def open_url(url):
    webbrowser.open(url)

def command_play_music():
    speak("Reproduciendo música predeterminada")
    music_folder = config.get("music_folder", os.path.expanduser("~/Music"))
    if os.path.exists(music_folder):
        files = [f for f in os.listdir(music_folder) if f.lower().endswith(".mp3")]
        if files:
            song = random.choice(files)
            song_path = os.path.join(music_folder, song)
            speak(f"Reproduciendo {song}")
            if platform.system() == "Windows":
                os.startfile(song_path)
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", song_path])
            else:
                subprocess.Popen(["xdg-open", song_path])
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
    process_names = {
        "notepad": "notepad.exe",
        "calculadora": "Calculator.exe",
        "paint": "mspaint.exe",
        "explorador": "explorer.exe",
    }
    pname = process_names.get(app.lower())
    if pname:
        closed = False
        for proc in psutil.process_iter():
            if proc.name().lower() == pname.lower():
                proc.terminate()
                closed = True
        if closed:
            insert_text(f"{app} cerrado")
            speak(f"{app} cerrado")
        else:
            speak(f"No encontré {app} abierto")
    else:
        speak("Aplicación no reconocida")

def command_news():
    api_key = config.get("news_api_key")
    if not api_key or api_key == "TU_NEWSAPI_KEY_AQUI":
        speak("No tienes configurada la API key de noticias.")
        return
    url = f"https://newsapi.org/v2/top-headlines?country=us&apiKey={api_key}"
    try:
        r = requests.get(url)
        news = r.json()
        if news.get("status") == "ok":
            articles = news.get("articles", [])[:5]
            speak("Mostrando las últimas noticias.")
            for art in articles:
                title = art.get("title")
                insert_text(f"Noticia: {title}")
                speak(title)
        else:
            speak("No pude obtener noticias.")
    except Exception:
        speak("Error al obtener noticias.")

def command_clima(ciudad):
    api_key = config.get("weather_api_key")
    if not api_key or api_key == "TU_OPENWEATHER_API_KEY_AQUI":
        speak("No tienes configurada la API key del clima.")
        return
    try:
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

# --- Interfaz gráfica avanzada ---
root = tk.Tk()
root.title("IRONMAN AI SYSTEM PRO")
root.geometry("1200x800")
root.configure(bg="black")

tab_control = ttk.Notebook(root)
tab_control.pack(expand=1, fill="both")

# --- Pestaña consola de comandos ---
tab_console = ttk.Frame(tab_control)
tab_control.add(tab_console, text="Consola")

output = scrolledtext.ScrolledText(tab_console, bg="black", fg="cyan", font=("Courier", 14), state="disabled", wrap="word")
output.pack(fill="both", expand=True, padx=10, pady=10)

def insert_text(text):
    output.config(state="normal")
    output.insert("end", text + "\n")
    output.see("end")
    output.config(state="disabled")
    log(text)

frame_entry = tk.Frame(tab_console, bg="black")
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
    elif text.startswith("ia "):
        prompt = text[3:].strip()
        if prompt:
            insert_text("Consultando IA...")
            response = ask_openai(prompt)
            insert_text(f"IA: {response}")
            speak(response)
        else:
            speak("Por favor, dame una pregunta o comando para la IA.")
    else:
        speak("Comando no reconocido. Intenta otra vez.")
        insert_text("Comando no reconocido.")

btn_send = tk.Button(frame_entry, text="Enviar Comando", bg="gray20", fg="white", font=("Courier", 12),
                     command=lambda: handle_command(entry.get()))
btn_send.pack(side="right")

entry.bind("<Return>", lambda event: handle_command(entry.get()))

# --- Botones rápidos ---
frame_buttons = tk.Frame(tab_console, bg="black")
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
    ("Noticias", "noticias"),
    ("Salir", "salir")
]

for (text, cmd) in buttons:
    b = tk.Button(frame_buttons, text=text, bg="gray20", fg="white", font=("Courier", 12), command=lambda c=cmd: quick_cmd(c))
    b.pack(side="left", padx=5)

# --- Pestaña sistema y gráficos ---
tab_system = ttk.Frame(tab_control)
tab_control.add(tab_system, text="Sistema")

label_sysinfo = tk.Label(tab_system, text="Estado del sistema:", bg="black", fg="cyan", font=("Courier", 14))
label_sysinfo.pack(pady=5)

sysinfo_text = tk.Text(tab_system, height=10, bg="black", fg="white", font=("Courier", 12))
sysinfo_text.pack(fill="x", padx=10)

fig, ax = plt.subplots(figsize=(6,3))
canvas = FigureCanvasTkAgg(fig, master=tab_system)
canvas.get_tk_widget().pack()

cpu_usage = []
ram_usage = []

def update_system_graphs():
    info = get_system_info()
    text = format_system_info(info)
    sysinfo_text.delete("1.0", tk.END)
    sysinfo_text.insert(tk.END, text)

    # Graficar CPU y RAM
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    cpu_usage.append(cpu)
    ram_usage.append(ram)
    if len(cpu_usage) > 30:
        cpu_usage.pop(0)
        ram_usage.pop(0)
    ax.clear()
    ax.plot(cpu_usage, label="CPU %", color="cyan")
    ax.plot(ram_usage, label="RAM %", color="lime")
    ax.legend(loc="upper right")
    ax.set_ylim(0, 100)
    ax.set_title("Uso CPU y RAM")
    ax.grid(True, color="gray")
    canvas.draw()

# --- Pestaña configuración ---
tab_config = ttk.Frame(tab_control)
tab_control.add(tab_config, text="Configuración")

label_config = tk.Label(tab_config, text="Configuración cargada desde config.json:", bg="black", fg="white", font=("Courier", 14))
label_config.pack(pady=5)

config_text = tk.Text(tab_config, bg="black", fg="white", font=("Courier", 12))
config_text.pack(expand=True, fill="both", padx=10, pady=10)
config_text.insert(tk.END, json.dumps(config, indent=4))
config_text.config(state="disabled")

# --- Hilos ---
def camera_thread_func():
    process_camera()

camera_thread = threading.Thread(target=camera_thread_func, daemon=True)
camera_thread.start()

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

def periodic_update():
    update_system_graphs()
    root.after(2000, periodic_update)

root.after(1000, periodic_update)

# --- Mensaje bienvenida ---
insert_text("🧠 Ironman AI PRO iniciado y listo para recibir comandos.")
speak("Sistema Ironman Pro activado y listo para ayudarte.")

# --- Ejecutar GUI ---
root.mainloop()

# --- Finalización ---
listening = False
camera_active = False
speak("Sistema cerrado. Hasta luego.")
log("Sistema cerrado con éxito.")
