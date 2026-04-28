# ironman_pro_main.py
import threading
import queue
import time
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import platform
import psutil
import datetime
import sqlite3
import os
import sys
import json
import re
import pyttsx3
import speech_recognition as sr
import pyautogui
import webbrowser
import requests
import wikipedia
import cv2
import mediapipe as mp
import numpy as np
from fer import FER
import subprocess
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt

# === Configuración global ===

DB_FILE = "ironman_pro.db"
CONFIG_FILE = "config.json"

# =============================
# === 1. Base de datos SQLite ===
# =============================

class Database:
    def __init__(self, db_file=DB_FILE):
        self.conn = sqlite3.connect(db_file, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            type TEXT,
            message TEXT
        )''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS commands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            command TEXT,
            response TEXT,
            last_used TEXT
        )''')
        self.conn.commit()

    def log(self, message, type_="INFO"):
        timestamp = datetime.datetime.now().isoformat()
        self.cursor.execute("INSERT INTO logs (timestamp, type, message) VALUES (?, ?, ?)", (timestamp, type_, message))
        self.conn.commit()

    def get_setting(self, key, default=None):
        self.cursor.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = self.cursor.fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        json_value = json.dumps(value)
        if self.get_setting(key) is None:
            self.cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?)", (key, json_value))
        else:
            self.cursor.execute("UPDATE settings SET value=? WHERE key=?", (json_value, key))
        self.conn.commit()

    def close(self):
        self.conn.close()

# =========================
# === 2. Motor de voz (TTS y STT) ===
# =========================

class VoiceEngine:
    def __init__(self, config):
        self.config = config
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', config.get('voice_rate', 160))
        self.engine.setProperty('volume', config.get('voice_volume', 1.0))
        voices = self.engine.getProperty('voices')
        voice_id = config.get('voice_id', 0)
        if 0 <= voice_id < len(voices):
            self.engine.setProperty('voice', voices[voice_id].id)
        self.queue = queue.Queue()
        self.running = True
        self.thread = threading.Thread(target=self._tts_worker, daemon=True)
        self.thread.start()

    def _tts_worker(self):
        while self.running:
            try:
                text = self.queue.get(timeout=0.5)
                self.engine.say(text)
                self.engine.runAndWait()
            except queue.Empty:
                continue

    def speak(self, text):
        if text:
            self.queue.put(text)

    def stop(self):
        self.running = False
        self.engine.stop()

class SpeechRecognizer:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.mic = sr.Microphone()
        self.running = True

    def listen(self, timeout=5, phrase_time_limit=5):
        with self.mic as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=1)
            try:
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
                command = self.recognizer.recognize_google(audio, language='es-ES')
                return command.lower()
            except Exception:
                return ""

# =========================
# === 3. Control de gestos y cámara ===
# =========================

class GestureCamera:
    def __init__(self, voice, config):
        self.voice = voice
        self.config = config
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(max_num_hands=2)
        self.mp_draw = mp.solutions.drawing_utils
        self.emotion_detector = FER(mtcnn=True)
        self.thread = None
        self.active = False
        self.last_emotion = None

    def start(self):
        if self.active:
            return
        self.active = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.active = False

    def _run(self):
        cap = cv2.VideoCapture(0)
        while self.active:
            ret, frame = cap.read()
            if not ret:
                break
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(frame_rgb)

            emotions = self.emotion_detector.detect_emotions(frame)
            if emotions:
                dominant_emotion = max(emotions[0]['emotions'], key=emotions[0]['emotions'].get)
                if dominant_emotion != self.last_emotion:
                    self.last_emotion = dominant_emotion
                    self.voice.speak(f"Emoción detectada: {dominant_emotion}")

            if results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    self.mp_draw.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)

            cv2.imshow("IRONMAN VISIÓN", frame)
            if cv2.waitKey(1) & 0xFF == 27:
                break
        cap.release()
        cv2.destroyAllWindows()

# =========================
# === 4. Comandos y lógica IA ===
# =========================

class CommandHandler:
    def __init__(self, voice, db, gui, config):
        self.voice = voice
        self.db = db
        self.gui = gui
        self.config = config
        wikipedia.set_lang('es')

    def handle_command(self, text):
        self.db.log(f"Comando recibido: {text}")
        self.gui.output_text(f"> {text}")
        text = text.lower()

        # Comandos simples
        if re.search(r'\bhora\b', text):
            hora = datetime.datetime.now().strftime("%H:%M:%S")
            self._respond(f"La hora actual es {hora}")
        elif re.search(r'\bfecha\b', text):
            fecha = datetime.datetime.now().strftime("%d/%m/%Y")
            self._respond(f"Hoy es {fecha}")
        elif re.search(r'\bestado\b|\bsistema\b', text):
            self._system_status()
        elif re.search(r'\bwikipedia\b', text):
            query = re.sub(r'wikipedia', '', text).strip()
            if query:
                self._wikipedia_search(query)
            else:
                self._respond("Por favor, dime qué quieres buscar en Wikipedia.")
        elif re.search(r'\babrir\b', text):
            site = re.sub(r'abrir', '', text).strip()
            self._open_website(site)
        elif re.search(r'\bmusica\b|\bmúsica\b', text):
            self._play_music()
        elif re.search(r'\bcaptura\b|\bpantalla\b|\bscreenshot\b', text):
            self._take_screenshot()
        elif re.search(r'\babrir aplicacion\b|\babrir app\b', text):
            app = re.sub(r'abrir aplicacion|abrir app', '', text).strip()
            self._open_app(app)
        elif re.search(r'\bcerrar aplicacion\b|\bcerrar app\b', text):
            app = re.sub(r'cerrar aplicacion|cerrar app', '', text).strip()
            self._close_app(app)
        elif re.search(r'\bnoticias\b|\bnews\b', text):
            self._news()
        elif re.search(r'\bclima\b', text):
            city = re.sub(r'clima', '', text).strip()
            self._weather(city)
        elif re.search(r'\bsalir\b|\bcerrar sistema\b', text):
            self._respond("Cerrando sistema Ironman. Hasta luego.")
            self.gui.root.quit()
        else:
            # Comando IA avanzado (placeholder para futuro GPT-3/4)
            self._respond("Comando no reconocido, preguntando a la IA...")
            response = self._ask_ia(text)
            self._respond(response)

    def _respond(self, msg):
        self.voice.speak(msg)
        self.gui.output_text(msg)
        self.db.log(f"Respuesta: {msg}")

    def _system_status(self):
        info = {
            "Sistema": platform.system(),
            "Release": platform.release(),
            "Versión": platform.version(),
            "CPU": platform.processor(),
            "Memoria RAM": f"{round(psutil.virtual_memory().total / (1024 ** 3), 2)} GB",
            "Uso CPU": f"{psutil.cpu_percent()}%",
            "Uso RAM": f"{psutil.virtual_memory().percent}%",
            "Tiempo encendido": str(datetime.datetime.now() - self.config.get('start_time', datetime.datetime.now())).split('.')[0]
        }
        msg = "\n".join([f"{k}: {v}" for k, v in info.items()])
        self._respond("Estado del sistema:")
        self._respond(msg)

    def _wikipedia_search(self, query):
        try:
            summary = wikipedia.summary(query, sentences=3)
            self._respond(f"Wikipedia dice:\n{summary}")
        except Exception:
            self._respond("No encontré información sobre eso.")

    def _open_website(self, site):
        urls = {
            "youtube": "https://www.youtube.com",
            "google": "https://www.google.com",
            "facebook": "https://www.facebook.com",
            "twitter": "https://www.twitter.com"
        }
        url = urls.get(site.lower(), f"https://www.{site}.com")
        self._respond(f"Abriendo {site}")
        webbrowser.open(url)
        self.gui.output_text(f"Abriendo sitio: {url}")

    def _play_music(self):
        folder = os.path.expanduser("~/Music")
        if not os.path.exists(folder):
            self._respond("No encontré la carpeta Música.")
            return
        files = [f for f in os.listdir(folder) if f.endswith(".mp3")]
        if not files:
            self._respond("No hay canciones en la carpeta Música.")
            return
        song = np.random.choice(files)
        song_path = os.path.join(folder, song)
        self._respond(f"Reproduciendo {song}")
        if platform.system() == "Windows":
            os.startfile(song_path)
        else:
            subprocess.Popen(["open", song_path])

    def _take_screenshot(self):
        screenshot = pyautogui.screenshot()
        filename = f"screenshot_{int(time.time())}.png"
        screenshot.save(filename)
        self._respond(f"Captura guardada como {filename}")

    def _open_app(self, app):
        paths = {
            "notepad": "notepad.exe",
            "calculadora": "calc.exe",
            "paint": "mspaint.exe",
            "explorador": "explorer.exe"
        }
        path = paths.get(app.lower())
        if path:
            try:
                subprocess.Popen(path)
                self._respond(f"{app} abierto")
            except Exception:
                self._respond(f"No pude abrir {app}")
        else:
            self._respond("Aplicación no reconocida")

    def _close_app(self, app):
        names = {
            "notepad": "notepad.exe",
            "calculadora": "Calculator.exe",
            "paint": "mspaint.exe",
            "explorador": "explorer.exe"
        }
        pname = names.get(app.lower())
        if pname:
            for proc in psutil.process_iter():
                if proc.name().lower() == pname.lower():
                    proc.terminate()
                    self._respond(f"{app} cerrado")
                    return
            self._respond(f"{app} no está abierto")
        else:
            self._respond("Aplicación no reconocida")

    def _news(self):
        # Aquí puedes poner tu API key de newsapi.org
        API_KEY = self.config.get('news_api_key', '')
        if not API_KEY:
            self._respond("No configuré la API de noticias.")
            return
        url = f"https://newsapi.org/v2/top-headlines?country=us&apiKey={API_KEY}"
        try:
            res = requests.get(url)
            data = res.json()
            if data.get('status') == 'ok':
                articles = data.get('articles', [])[:5]
                for art in articles:
                    self._respond(art['title'])
            else:
                self._respond("No pude obtener noticias.")
        except Exception:
            self._respond("Error al obtener noticias.")

    def _weather(self, city):
        API_KEY = self.config.get('weather_api_key', '')
        if not API_KEY:
            self._respond("No configuré la API de clima.")
            return
        url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&lang=es&units=metric"
        try:
            res = requests.get(url)
            data = res.json()
            if 'weather' in data:
                desc = data['weather'][0]['description']
                temp = data['main']['temp']
                self._respond(f"El clima en {city} es {desc} con {temp} grados centígrados")
            else:
                self._respond("No encontré el clima para esa ciudad.")
        except Exception:
            self._respond("Error consultando el clima.")

    def _ask_ia(self, text):
        # Placeholder: aquí puedes conectar GPT-3/4, por ejemplo
        return "Lo siento, no puedo responder eso todavía. Estoy aprendiendo."

# =========================
# === 5. Interfaz gráfica avanzada ===
# =========================

class IronmanGUI(tk.Tk):
    def __init__(self, voice, cmd_handler, gesture_cam, db, config):
        super().__init__()
        self.voice = voice
        self.cmd_handler = cmd_handler
        self.gesture_cam = gesture_cam
        self.db = db
        self.config = config
        self.listening = True

        self.title("IRONMAN AI SYSTEM PRO")
        self.geometry("1200x800")
        self.configure(bg="#111")

        # Crear pestañas
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        # Pestaña principal: Logs y comandos
        self.frame_main = ttk.Frame(self.notebook)
        self.notebook.add(self.frame_main, text="Principal")

        # Pestaña estado sistema
        self.frame_status = ttk.Frame(self.notebook)
        self.notebook.add(self.frame_status, text="Estado Sistema")

        # Pestaña configuración
        self.frame_config = ttk.Frame(self.notebook)
        self.notebook.add(self.frame_config, text="Configuración")

        # Pestaña IA chat
        self.frame_ia = ttk.Frame(self.notebook)
        self.notebook.add(self.frame_ia, text="Chat IA")

        self._build_main_tab()
        self._build_status_tab()
        self._build_config_tab()
        self._build_ia_tab()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Iniciar hilo de escucha voz
        self.voice_thread = threading.Thread(target=self._voice_loop, daemon=True)
        self.voice_thread.start()

        # Iniciar cámara
        self.gesture_cam.start()

        # Mostrar mensaje de bienvenida
        self.output_text("🧠 Ironman AI PRO iniciado y listo para tus comandos.")
        self.voice.speak("Sistema Ironman Pro activado y listo para ayudarte.")

        # Actualizar estado CPU / RAM en segundo plano
        self.after(1000, self._update_status_loop)

    def _build_main_tab(self):
        # Output con scroll
        self.output = scrolledtext.ScrolledText(self.frame_main, bg="#000", fg="#0f0", font=("Consolas", 14), state="disabled", wrap="word")
        self.output.pack(fill="both", expand=True, padx=10, pady=10)

        # Entrada y botón enviar
        frame = ttk.Frame(self.frame_main)
        frame.pack(fill="x", padx=10, pady=5)

        self.entry = ttk.Entry(frame, font=("Consolas", 14))
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.entry.bind("<Return>", lambda e: self._send_command())

        self.btn_send = ttk.Button(frame, text="Enviar", command=self._send_command)
        self.btn_send.pack(side="right")

    def _build_status_tab(self):
        self.status_label = ttk.Label(self.frame_status, text="Estado del sistema", font=("Consolas", 16))
        self.status_label.pack(pady=10)

        # Gráficos matplotlib para CPU y RAM
        self.fig, (self.ax_cpu, self.ax_ram) = plt.subplots(2, 1, figsize=(8, 4))
        self.fig.tight_layout(pad=3.0)

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.frame_status)
        self.canvas.get_tk_widget().pack()

        self.cpu_usage = []
        self.ram_usage = []
        self.time_points = []

    def _build_config_tab(self):
        ttk.Label(self.frame_config, text="Configuración General", font=("Consolas", 16)).pack(pady=10)
        self.config_vars = {}

        # Ejemplo config: voz
        voice_rate = tk.IntVar(value=self.config.get('voice_rate', 160))
        ttk.Label(self.frame_config, text="Velocidad Voz").pack()
        scale_rate = ttk.Scale(self.frame_config, from_=80, to=250, variable=voice_rate, orient="horizontal")
        scale_rate.pack()

        self.config_vars['voice_rate'] = voice_rate

        btn_save = ttk.Button(self.frame_config, text="Guardar Configuración", command=self._save_config)
        btn_save.pack(pady=10)

    def _build_ia_tab(self):
        ttk.Label(self.frame_ia, text="Chat IA Avanzado", font=("Consolas", 16)).pack(pady=10)

        self.chat_output = scrolledtext.ScrolledText(self.frame_ia, bg="#111", fg="#0f0", font=("Consolas", 12), state="disabled", height=20)
        self.chat_output.pack(fill="both", expand=True, padx=10, pady=5)

        chat_entry_frame = ttk.Frame(self.frame_ia)
        chat_entry_frame.pack(fill="x", padx=10, pady=5)

        self.chat_entry = ttk.Entry(chat_entry_frame, font=("Consolas", 12))
        self.chat_entry.pack(side="left", fill="x", expand=True, padx=(0,10))
        self.chat_entry.bind("<Return>", lambda e: self._send_ia_query())

        self.chat_send_btn = ttk.Button(chat_entry_frame, text="Enviar", command=self._send_ia_query)
        self.chat_send_btn.pack(side="right")

    def output_text(self, text):
        self.output.config(state="normal")
        self.output.insert("end", text + "\n")
        self.output.see("end")
        self.output.config(state="disabled")
        self.db.log(text)

    def _send_command(self):
        cmd = self.entry.get().strip()
        if cmd:
            self.entry.delete(0, 'end')
            self.cmd_handler.handle_command(cmd)

    def _send_ia_query(self):
        query = self.chat_entry.get().strip()
        if query:
            self.chat_entry.delete(0, 'end')
            self.chat_output.config(state="normal")
            self.chat_output.insert("end", f"Tú: {query}\n")
            self.chat_output.see("end")
            self.chat_output.config(state="disabled")
            # Aquí llamamos a la IA real (simulación)
            response = self.cmd_handler._ask_ia(query)
            self.chat_output.config(state="normal")
            self.chat_output.insert("end", f"Jarvis: {response}\n\n")
            self.chat_output.see("end")
            self.chat_output.config(state="disabled")
            self.voice.speak(response)

    def _voice_loop(self):
        recognizer = sr.Recognizer()
        mic = sr.Microphone()
        while self.listening:
            with mic as source:
                try:
                    recognizer.adjust_for_ambient_noise(source, duration=1)
                    audio = recognizer.listen(source, timeout=7, phrase_time_limit=7)
                    command = recognizer.recognize_google(audio, language='es-ES')
                    command = command.lower()
                    self.output_text(f"Comando voz: {command}")
                    self.cmd_handler.handle_command(command)
                except Exception:
                    pass
            time.sleep(0.2)

    def _update_status_loop(self):
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        now = datetime.datetime.now().strftime("%H:%M:%S")
        self.cpu_usage.append(cpu)
        self.ram_usage.append(ram)
        self.time_points.append(now)
        if len(self.cpu_usage) > 20:
            self.cpu_usage.pop(0)
            self.ram_usage.pop(0)
            self.time_points.pop(0)

        self.ax_cpu.clear()
        self.ax_cpu.plot(self.time_points, self.cpu_usage, label="CPU %", color='lime')
        self.ax_cpu.set_ylim(0, 100)
        self.ax_cpu.legend(loc="upper left")
        self.ax_cpu.set_title("Uso de CPU")

        self.ax_ram.clear()
        self.ax_ram.plot(self.time_points, self.ram_usage, label="RAM %", color='orange')
        self.ax_ram.set_ylim(0, 100)
        self.ax_ram.legend(loc="upper left")
        self.ax_ram.set_title("Uso de RAM")

        self.canvas.draw()
        self.after(2000, self._update_status_loop)

    def _save_config(self):
        for key, var in self.config_vars.items():
            self.config[key] = var.get()
        self.db.set_setting('config', self.config)
        self.voice.engine.setProperty('rate', self.config.get('voice_rate', 160))
        messagebox.showinfo("Configuración", "Configuración guardada.")

    def _on_close(self):
        if messagebox.askokcancel("Salir", "¿Deseas salir del sistema?"):
            self.listening = False
            self.voice.stop()
            self.gesture_cam.stop()
            self.db.log("Sistema cerrado con éxito.")
            self.db.close()
            self.destroy()

# =========================
# === 6. Main app ===
# =========================

def main():
    # Cargar configuración
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)
    else:
        config = {"start_time": datetime.datetime.now().isoformat(), "voice_rate": 160, "voice_volume": 1.0, "voice_id": 0, "news_api_key": "", "weather_api_key": ""}
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f)

    # Convertir fechas de config
    config['start_time'] = datetime.datetime.fromisoformat(config.get('start_time'))

    # Base de datos
    db = Database()

    # Voz
    voice = VoiceEngine(config)

    # Cámara y gestos
    gesture_cam = GestureCamera(voice, config)

    # GUI y comandos
    root = IronmanGUI(voice, None, gesture_cam, db, config)
    cmd_handler = CommandHandler(voice, db, root, config)
    root.cmd_handler = cmd_handler

    root.mainloop()

if __name__ == "__main__":
    main()
