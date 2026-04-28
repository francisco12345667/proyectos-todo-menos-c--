import tkinter as tk
from tkinter import scrolledtext, messagebox, simpledialog
import threading
import json
import os
import sqlite3
import datetime
import paho.mqtt.client as mqtt
import cv2
import mediapipe as mp
import numpy as np
import pyttsx3
from fer import FER
import time
import queue
import sys

# === CONFIGURACIÓN GLOBAL ===
CONFIG_FILE = "config.json"
DB_FILE = "usuarios.db"
LOG_FILE = "ironman_log.txt"
LANGUAGES = {"es": "Español", "en": "English"}
DEFAULT_LANG = "es"

# === CARGAR/SALVAR CONFIGURACIÓN ===
def cargar_config():
    if not os.path.exists(CONFIG_FILE):
        config_default = {
            "language": DEFAULT_LANG,
            "mqtt_broker": "broker.hivemq.com",
            "mqtt_topic_luz": "mi/casa/luces/sala"
        }
        with open(CONFIG_FILE, "w") as f:
            json.dump(config_default, f, indent=4)
        return config_default
    with open(CONFIG_FILE, "r") as f:
        return json.load(f)

def guardar_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)

config = cargar_config()

# === TRADUCCIÓN SIMPLE ===
TRADUCTOR = {
    "es": {
        "login_title": "Inicio de sesión",
        "user_label": "Usuario:",
        "pass_label": "Contraseña:",
        "login_btn": "Entrar",
        "login_error": "Usuario o contraseña incorrectos.",
        "welcome": "Bienvenido, {}",
        "logout_btn": "Cerrar sesión",
        "send_command": "Enviar comando",
        "cmd_placeholder": "Escribe un comando...",
        "camera_title": "Cámara IRONMAN AI",
        "mqtt_connecting": "Conectando a MQTT...",
        "mqtt_connected": "Conectado a MQTT",
        "mqtt_disconnected": "Desconectado de MQTT",
        "log_open": "Abrir registro",
        "config_saved": "Configuración guardada",
        "gesture_control": "Control de gestos",
        "language_label": "Idioma:",
        "login_success": "Inicio de sesión exitoso",
        "photo_taken": "Foto tomada",
        "emotion_detected": "Emoción detectada: {}",
        "cmd_not_found": "Comando no reconocido.",
        "lights_on": "Luces encendidas",
        "lights_off": "Luces apagadas"
    },
    "en": {
        "login_title": "Login",
        "user_label": "Username:",
        "pass_label": "Password:",
        "login_btn": "Login",
        "login_error": "Incorrect username or password.",
        "welcome": "Welcome, {}",
        "logout_btn": "Logout",
        "send_command": "Send Command",
        "cmd_placeholder": "Type a command...",
        "camera_title": "IRONMAN AI Camera",
        "mqtt_connecting": "Connecting to MQTT...",
        "mqtt_connected": "Connected to MQTT",
        "mqtt_disconnected": "Disconnected from MQTT",
        "log_open": "Open Log",
        "config_saved": "Configuration saved",
        "gesture_control": "Gesture Control",
        "language_label": "Language:",
        "login_success": "Login successful",
        "photo_taken": "Photo taken",
        "emotion_detected": "Emotion detected: {}",
        "cmd_not_found": "Command not recognized.",
        "lights_on": "Lights ON",
        "lights_off": "Lights OFF"
    }
}

# Traduce según el idioma actual
def t(key):
    return TRADUCTOR.get(config.get("language", DEFAULT_LANG), TRADUCTOR[DEFAULT_LANG]).get(key, key)

# === BASE DE DATOS USUARIOS ===
def crear_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL)''')
    # Usuario demo
    try:
        c.execute("INSERT INTO users (username, password) VALUES (?,?)", ("admin", "1234"))
    except sqlite3.IntegrityError:
        pass
    conn.commit()
    conn.close()

def verificar_usuario(username, password):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
    resultado = c.fetchone()
    conn.close()
    return resultado is not None

crear_db()

# === LOGS ===
def log_event(event):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{now}] {event}\n")

# === MQTT SIMULADO ===
class MQTTClient:
    def __init__(self, broker, topic_luz, gui_append):
        self.broker = broker
        self.topic_luz = topic_luz
        self.client = mqtt.Client()
        self.gui_append = gui_append
        self.connected = False
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        threading.Thread(target=self.conectar, daemon=True).start()

    def conectar(self):
        self.gui_append(t("mqtt_connecting"))
        try:
            self.client.connect(self.broker, 1883, 60)
            self.client.loop_start()
        except Exception as e:
            self.gui_append(f"MQTT Error: {e}")

    def on_connect(self, client, userdata, flags, rc):
        self.connected = True
        self.gui_append(t("mqtt_connected"))
        self.client.subscribe(self.topic_luz)

    def on_disconnect(self, client, userdata, rc):
        self.connected = False
        self.gui_append(t("mqtt_disconnected"))

    def on_message(self, client, userdata, msg):
        self.gui_append(f"MQTT Mensaje: {msg.topic} -> {msg.payload.decode()}")

    def publicar_luz(self, estado):
        if self.connected:
            self.client.publish(self.topic_luz, estado)
            self.gui_append(f"MQTT: Luces {estado}")
            log_event(f"Luces {estado} enviadas por MQTT")
        else:
            self.gui_append("MQTT no conectado")

# === RECONOCIMIENTO DE VOZ OFFLINE SIMULADO ===
class ReconocimientoVozSimulado:
    def __init__(self, gui_append, on_command):
        self.gui_append = gui_append
        self.on_command = on_command
        self.running = True
        threading.Thread(target=self.simular_voz, daemon=True).start()

    def simular_voz(self):
        while self.running:
            cmd = input("Simulación voz (escribe comando): ").strip()
            if cmd:
                self.gui_append(f"[Voz] {cmd}")
                self.on_command(cmd)

    def detener(self):
        self.running = False

# === CONTROL DE GESTOS Y CÁMARA ===
class ControlGestosCamara:
    def __init__(self, gui_append, on_emotion, on_command):
        self.gui_append = gui_append
        self.on_emotion = on_emotion
        self.on_command = on_command
        self.cap = None
        self.running = False
        self.detector_emociones = FER(mtcnn=True)
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(max_num_hands=1)
        self.mp_draw = mp.solutions.drawing_utils
        self.thread = threading.Thread(target=self.run_camera, daemon=True)
        self.puño_contador = 0
        self.PUÑO_UMBRAL = 3  # frames consecutivos para confirmar cierre

    def iniciar(self):
        if not self.running:
            self.running = True
            self.thread.start()
            self.gui_append("Cámara iniciada")

    def detener(self):
        self.running = False
        self.gui_append("Cámara detenida")

    def interpretar_gestos(self, landmarks):
        dedos_arriba = []
        # Pulgar
        if landmarks[4].x < landmarks[3].x:
            dedos_arriba.append(1)
        else:
            dedos_arriba.append(0)
        # Otros dedos
        for id in [8, 12, 16, 20]:
            if landmarks[id].y < landmarks[id-2].y:
                dedos_arriba.append(1)
            else:
                dedos_arriba.append(0)
        return dedos_arriba

    def run_camera(self):
        self.cap = cv2.VideoCapture(0)
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                self.gui_append("Error accediendo a la cámara")
                break
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            resultado = self.hands.process(frame_rgb)

            # Detectar emociones en la cara (simplificado)
            emociones = []
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            faces = faces_cascade.detectMultiScale(gray, 1.1, 4)
            for (x,y,w,h) in faces:
                roi = frame[y:y+h,x:x+w]
                emociones = self.detector_emociones.detect_emotions(roi)
                if emociones:
                    dominante = max(emociones[0]["emotions"], key=emociones[0]["emotions"].get)
                    self.on_emotion(dominante)

            # Dibujar manos y detectar gestos
            if resultado.multi_hand_landmarks:
                for hand_landmarks in resultado.multi_hand_landmarks:
                    self.mp_draw.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
                    dedos = self.interpretar_gestos(hand_landmarks.landmark)
                    total = sum(dedos)
                    # Ejemplo: abrir palma total para tomar foto
                    if total == 5:
                        self.gui_append("Gesto: palma abierta - tomar foto")
                        nombre = f"foto_{int(time.time())}.png"
                        cv2.imwrite(nombre, frame)
                        self.on_command("foto")
                        time.sleep(2)  # Evitar muchas fotos seguidas

                    # Puño cerrado para salir cámara, con contador para evitar falso positivo
                    if total == 0:
                        self.puño_contador += 1
                        if self.puño_contador >= self.PUÑO_UMBRAL:
                            self.gui_append("Gesto: puño cerrado confirmado - cerrando cámara")
                            self.on_command("cerrar")
                            self.detener()
                            break
                    else:
                        self.puño_contador = 0  # reset contador si no hay puño cerrado

            cv2.imshow(t("camera_title"), frame)
            if cv2.waitKey(1) & 0xFF == 27:
                self.on_command("cerrar")
                self.detener()
                break

        self.cap.release()
        cv2.destroyAllWindows()

# === INTERFAZ GRÁFICA PRINCIPAL ===
class IronmanApp:
    def __init__(self, root):
        self.root = root
        root.title("IRONMAN AI SYSTEM")
        root.geometry("900x700")
        root.configure(bg="black")

        self.usuario = None
        self.rec_voz = None
        self.control_gestos = None
        self.mqtt_client = None
        self.logs = queue.Queue()

        self.frame_login()
        self.frame_main = None

        # Motor de voz
        self.engine = pyttsx3.init()
        self.engine.setProperty("rate", 150)

        # Log thread para mostrar logs en GUI
        self.root.after(100, self.mostrar_logs)

    def traducir(self, key):
        return t(key)

    def hablar(self, texto):
        threading.Thread(target=self._hablar_thread, args=(texto,), daemon=True).start()

    def _hablar_thread(self, texto):
        self.engine.say(texto)
        self.engine.runAndWait()

    def frame_login(self):
        self.frame_login = tk.Frame(self.root, bg="black")
        self.frame_login.pack(fill="both", expand=True)

        tk.Label(self.frame_login, text=self.traducir("login_title"), font=("Courier", 20), bg="black", fg="cyan").pack(pady=10)
        tk.Label(self.frame_login, text=self.traducir("user_label"), font=("Courier", 14), bg="black", fg="white").pack(pady=5)
        self.entry_user = tk.Entry(self.frame_login, font=("Courier", 14))
        self.entry_user.pack(pady=5)
        tk.Label(self.frame_login, text=self.traducir("pass_label"), font=("Courier", 14), bg="black", fg="white").pack(pady=5)
        self.entry_pass = tk.Entry(self.frame_login, show="*", font=("Courier", 14))
        self.entry_pass.pack(pady=5)

        btn = tk.Button(self.frame_login, text=self.traducir("login_btn"), font=("Courier", 14), command=self.login)
        btn.pack(pady=15)

    def login(self):
        user = self.entry_user.get().strip()
        pwd = self.entry_pass.get().strip()
        if verificar_usuario(user, pwd):
            self.usuario = user
            self.logs.put(self.traducir("login_success"))
            self.frame_login.pack_forget()
            self.frame_principal()
        else:
            messagebox.showerror("Error", self.traducir("login_error"))

    def frame_principal(self):
        self.frame_main = tk.Frame(self.root, bg="black")
        self.frame_main.pack(fill="both", expand=True)

        self.txt_output = scrolledtext.ScrolledText(self.frame_main, bg="black", fg="lime", font=("Courier", 12), state="disabled")
        self.txt_output.pack(fill="both", expand=True, padx=5, pady=5)

        self.entry_cmd = tk.Entry(self.frame_main, font=("Courier", 14), bg="gray20", fg="white")
        self.entry_cmd.pack(fill="x", padx=5, pady=5)
        self.entry_cmd.bind("<Return>", self.enviar_comando)

        self.btn_send = tk.Button(self.frame_main, text=self.traducir("send_command"), font=("Courier", 14), command=self.enviar_comando)
        self.btn_send.pack(padx=5, pady=5)

        self.btn_logout = tk.Button(self.frame_main, text=self.traducir("logout_btn"), font=("Courier", 14), command=self.logout)
        self.btn_logout.pack(padx=5, pady=5)

        # MQTT Cliente
        self.mqtt_client = MQTTClient(config["mqtt_broker"], config["mqtt_topic_luz"], self.append_text)

        # Control gestos + cámara
        self.control_gestos = ControlGestosCamara(self.append_text, self.detectar_emocion, self.comando_recibido)
        self.control_gestos.iniciar()

        # Voz simulada
        self.rec_voz = ReconocimientoVozSimulado(self.append_text, self.comando_recibido)

        self.append_text(self.traducir("welcome").format(self.usuario))

        # Selector idioma
        frame_lang = tk.Frame(self.frame_main, bg="black")
        frame_lang.pack(pady=5)
        tk.Label(frame_lang, text=self.traducir("language_label"), bg="black", fg="white", font=("Courier", 12)).pack(side="left")
        self.var_lang = tk.StringVar(value=config["language"])
        opt_lang = tk.OptionMenu(frame_lang, self.var_lang, *LANGUAGES.keys(), command=self.cambiar_idioma)
        opt_lang.config(font=("Courier", 12))
        opt_lang.pack(side="left")

    def append_text(self, texto):
        self.txt_output.config(state="normal")
        self.txt_output.insert("end", texto + "\n")
        self.txt_output.see("end")
        self.txt_output.config(state="disabled")
        log_event(texto)

    def enviar_comando(self, event=None):
        cmd = self.entry_cmd.get().strip().lower()
        if not cmd:
            return
        self.append_text(f"Comando: {cmd}")
        self.entry_cmd.delete(0, "end")
        self.comando_recibido(cmd)

    def comando_recibido(self, cmd):
        if cmd in ["encender luces", "luces on", "lights on"]:
            self.mqtt_client.publicar_luz("ON")
            self.hablar(t("lights_on"))
        elif cmd in ["apagar luces", "luces off", "lights off"]:
            self.mqtt_client.publicar_luz("OFF")
            self.hablar(t("lights_off"))
        elif cmd == "foto":
            self.hablar(t("photo_taken"))
        elif cmd == "cerrar":
            self.hablar("Cerrando sistema")
            self.salir()
        else:
            self.append_text(t("cmd_not_found"))
            self.hablar(t("cmd_not_found"))

    def detectar_emocion(self, emocion):
        texto = t("emotion_detected").format(emocion)
        self.append_text(texto)
        self.hablar(texto)

    def logout(self):
        self.hablar("Cerrando sesión")
        self.usuario = None
        # Detener hilos y cámara
        if self.control_gestos:
            self.control_gestos.detener()
        if self.rec_voz:
            self.rec_voz.detener()
        if self.mqtt_client:
            self.mqtt_client.client.disconnect()

        self.frame_main.pack_forget()
        self.frame_login.pack(fill="both", expand=True)

    def cambiar_idioma(self, lang):
        config["language"] = lang
        guardar_config(config)
        messagebox.showinfo("Info", t("config_saved"))
        self.root.destroy()
        os.execl(sys.executable, sys.executable, *sys.argv)

    def salir(self):
        self.logout()
        self.root.quit()

    def mostrar_logs(self):
        while not self.logs.empty():
            texto = self.logs.get()
            self.append_text(texto)
        self.root.after(500, self.mostrar_logs)

# === EJECUCIÓN ===
if __name__ == "__main__":
    root = tk.Tk()
    app = IronmanApp(root)
    root.mainloop()
