import sys
import os
import json
import threading
import queue
import datetime
import platform
import logging
import pyttsx3
import webbrowser
import whisper
import speech_recognition as sr
import openai
from PyQt6 import QtWidgets, QtCore

# Audio y brillo Windows
from ctypes import POINTER, cast
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import screen_brightness_control as sbc

# -------------- CONFIGURACIÓN --------------

PALABRA_CLAVE = "jarvis"
OPENAI_API_KEY = "TU_API_KEY_AQUI"  # Pon tu API Key aquí
openai.api_key = OPENAI_API_KEY

RUTAS_FILE = "rutas.json"
CONTACTOS_FILE = "contactos.json"

logging.basicConfig(filename="jarvis_log.txt", level=logging.INFO, format="%(asctime)s - %(message)s")

cola_comandos = queue.Queue()
jarvis_activado = True
esperando_confirmacion = False
ultima_accion = None

# -------------- VOZ --------------

engine = pyttsx3.init()
engine.setProperty('rate', 170)
engine.setProperty('volume', 1.0)
voices = engine.getProperty('voices')
for v in voices:
    if "spanish" in v.name.lower() or "es_" in v.id.lower():
        engine.setProperty('voice', v.id)
        break

def hablar(texto):
    logging.info(f"Jarvis dice: {texto}")
    print("Jarvis:", texto)
    engine.say(texto)
    engine.runAndWait()

# -------------- DATOS --------------

def cargar_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    else:
        return default

def guardar_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

RUTAS_PERSONALIZADAS = cargar_json(RUTAS_FILE, {
    "proyecto final": r"C:\Users\zapat\Documents\proyectoFinal",
    "spotify": r"C:\Users\zapat\AppData\Roaming\Spotify\Spotify.exe",
    "whatsapp": r"C:\Users\zapat\AppData\Local\WhatsApp\WhatsApp.exe",
    "musica": r"D:\Musica\playlist.mp3",
})

CONTACTOS_WHATSAPP = cargar_json(CONTACTOS_FILE, {
    "alexander": "+50512345678",
    "maria": "+50598765432",
})

# -------------- CONTROL DE VOLUMEN --------------

def get_volume_interface():
    devices = AudioUtilities.GetSpeakers()
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    volume = cast(interface, POINTER(IAudioEndpointVolume))
    return volume

vol_interface = None
if platform.system() == "Windows":
    try:
        vol_interface = get_volume_interface()
    except Exception as e:
        print("No se pudo inicializar control de volumen:", e)

def subir_volumen(paso=0.1):
    if vol_interface:
        current_vol = vol_interface.GetMasterVolumeLevelScalar()
        nuevo_vol = min(current_vol + paso, 1.0)
        vol_interface.SetMasterVolumeLevelScalar(nuevo_vol, None)
        hablar(f"Volumen subido al {int(nuevo_vol*100)}%")
    else:
        hablar("No puedo controlar el volumen.")

def bajar_volumen(paso=0.1):
    if vol_interface:
        current_vol = vol_interface.GetMasterVolumeLevelScalar()
        nuevo_vol = max(current_vol - paso, 0.0)
        vol_interface.SetMasterVolumeLevelScalar(nuevo_vol, None)
        hablar(f"Volumen bajado al {int(nuevo_vol*100)}%")
    else:
        hablar("No puedo controlar el volumen.")

def silenciar_volumen():
    if vol_interface:
        vol_interface.SetMute(1, None)
        hablar("Volumen silenciado")
    else:
        hablar("No puedo controlar el volumen.")

def activar_sonido():
    if vol_interface:
        vol_interface.SetMute(0, None)
        hablar("Sonido activado")
    else:
        hablar("No puedo controlar el volumen.")

# -------------- CONTROL DE BRILLO --------------

def subir_brillo(paso=10):
    try:
        current = sbc.get_brightness(display=0)
        nuevo = min(current[0] + paso, 100)
        sbc.set_brightness(nuevo, display=0)
        hablar(f"Brillo subido al {nuevo} porciento")
    except Exception as e:
        hablar(f"No puedo controlar el brillo: {e}")

def bajar_brillo(paso=10):
    try:
        current = sbc.get_brightness(display=0)
        nuevo = max(current[0] - paso, 0)
        sbc.set_brightness(nuevo, display=0)
        hablar(f"Brillo bajado al {nuevo} porciento")
    except Exception as e:
        hablar(f"No puedo controlar el brillo: {e}")

# -------------- ABRIR ARCHIVOS Y URLS --------------

def abrir_archivo(nombre):
    ruta = RUTAS_PERSONALIZADAS.get(nombre)
    if ruta and os.path.exists(ruta):
        hablar(f"Abriendo {nombre}")
        os.startfile(ruta)
    else:
        hablar(f"No encontré {nombre}")

def abrir_url(url):
    hablar("Abriendo navegador")
    webbrowser.open(url)

# -------------- MODO APRENDIZAJE --------------

def modo_aprendizaje():
    hablar("Modo aprendizaje activado. Dime qué quieres agregar: contacto o ruta.")
    tipo = cola_comandos.get()
    if "contacto" in tipo:
        hablar("Dime el nombre del contacto.")
        nombre = cola_comandos.get()
        hablar(f"Dime el número con código de país para {nombre}.")
        numero = cola_comandos.get()
        CONTACTOS_WHATSAPP[nombre.lower()] = numero
        guardar_json(CONTACTOS_FILE, CONTACTOS_WHATSAPP)
        hablar(f"Contacto {nombre} agregado.")
    elif "ruta" in tipo:
        hablar("Dime el nombre para la ruta.")
        nombre = cola_comandos.get()
        hablar(f"Dime la ruta completa para {nombre}.")
        ruta = cola_comandos.get()
        RUTAS_PERSONALIZADAS[nombre.lower()] = ruta
        guardar_json(RUTAS_FILE, RUTAS_PERSONALIZADAS)
        hablar(f"Ruta {nombre} agregada.")
    else:
        hablar("No entendí que quieres agregar.")

# -------------- CONFIRMACIONES --------------

def pedir_confirmacion(accion):
    global esperando_confirmacion, ultima_accion
    hablar(f"¿Estás seguro que quieres {accion}? Di sí para confirmar.")
    esperando_confirmacion = True
    ultima_accion = accion

def confirmar_accion(respuesta):
    global esperando_confirmacion, ultima_accion
    if "sí" in respuesta or "si" in respuesta:
        hablar(f"Confirmado. Ejecutando {ultima_accion}.")
        return True
    else:
        hablar("Acción cancelada.")
        esperando_confirmacion = False
        ultima_accion = None
        return False

# -------------- CHATGPT --------------

def usar_chatgpt(mensaje):
    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role":"user","content":mensaje}],
            max_tokens=200,
            temperature=0.7
        )
        return response['choices'][0]['message']['content'].strip()
    except Exception as e:
        logging.error(f"Error ChatGPT: {e}")
        return "Lo siento, no puedo responder eso ahora."

# -------------- RECONOCIMIENTO OFFLINE WHISPER --------------

model = whisper.load_model("medium")

def reconocer_offline():
    r = sr.Recognizer()
    mic = sr.Microphone()
    with mic as source:
        r.adjust_for_ambient_noise(source, duration=1)

    while True:
        if not jarvis_activado:
            continue
        try:
            with mic as source:
                print("Escuchando con Whisper...")
                audio = r.listen(source, phrase_time_limit=6)
            with open("temp.wav", "wb") as f:
                f.write(audio.get_wav_data())
            resultado = model.transcribe("temp.wav", language="es")
            texto = resultado["text"].lower().strip()
            print("Tú (offline):", texto)
            logging.info(f"Tú offline: {texto}")
            cola_comandos.put(texto)
        except Exception as e:
            hablar(f"Error en reconocimiento offline: {e}")

# -------------- INTERFAZ GRÁFICA --------------

class JarvisGUI(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Jarvis Asistente")
        self.setGeometry(200, 200, 600, 400)
        self.layout = QtWidgets.QVBoxLayout()

        self.historial = QtWidgets.QTextEdit()
        self.historial.setReadOnly(True)

        self.estado = QtWidgets.QLabel("Estado: Activado")

        self.btn_activar = QtWidgets.QPushButton("Activar Jarvis")
        self.btn_desactivar = QtWidgets.QPushButton("Desactivar Jarvis")
        self.btn_subir_volumen = QtWidgets.QPushButton("Subir Volumen")
        self.btn_bajar_volumen = QtWidgets.QPushButton("Bajar Volumen")
        self.btn_subir_brillo = QtWidgets.QPushButton("Subir Brillo")
        self.btn_bajar_brillo = QtWidgets.QPushButton("Bajar Brillo")

        self.btn_activar.clicked.connect(self.activar_jarvis)
        self.btn_desactivar.clicked.connect(self.desactivar_jarvis)
        self.btn_subir_volumen.clicked.connect(subir_volumen)
        self.btn_bajar_volumen.clicked.connect(bajar_volumen)
        self.btn_subir_brillo.clicked.connect(subir_brillo)
        self.btn_bajar_brillo.clicked.connect(bajar_brillo)

        self.layout.addWidget(self.historial)
        self.layout.addWidget(self.estado)
        self.layout.addWidget(self.btn_activar)
        self.layout.addWidget(self.btn_desactivar)
        self.layout.addWidget(self.btn_subir_volumen)
        self.layout.addWidget(self.btn_bajar_volumen)
        self.layout.addWidget(self.btn_subir_brillo)
        self.layout.addWidget(self.btn_bajar_brillo)

        self.setLayout(self.layout)

    def actualizar_historial(self, texto):
        self.historial.append(texto)

    def activar_jarvis(self):
        global jarvis_activado
        jarvis_activado = True
        self.estado.setText("Estado: Activado")
        hablar("Jarvis activado desde GUI")

    def desactivar_jarvis(self):
        global jarvis_activado
        jarvis_activado = False
        self.estado.setText("Estado: Desactivado")
        hablar("Jarvis desactivado desde GUI")

# -------------- PROCESAR COMANDOS --------------

def procesar_comandos(gui=None):
    global jarvis_activado, esperando_confirmacion, ultima_accion
    hablar("Jarvis activado. Estoy escuchando tus órdenes.")

    while True:
        comando = cola_comandos.get()
        if gui:
            gui.actualizar_historial(f"Tú: {comando}")

        if esperando_confirmacion:
            if confirmar_accion(comando):
                # Ejecutar acción confirmada
                if ultima_accion == "apagar Jarvis":
                    hablar("Apagando Jarvis.")
                    jarvis_activado = False
                    if gui:
                        gui.estado.setText("Estado: Desactivado")
                # Aquí puedes agregar otras acciones críticas confirmadas
            esperando_confirmacion = False
            ultima_accion = None
            continue

        if not jarvis_activado:
            if PALABRA_CLAVE in comando and ("enciende" in comando or "activar" in comando):
                jarvis_activado = True
                hablar("Jarvis encendido.")
                if gui:
                    gui.estado.setText("Estado: Activado")
            continue

        if PALABRA_CLAVE in comando:
            hablar("Estoy aquí, dime tu orden.")
            if gui:
                gui.actualizar_historial("Jarvis: Estoy aquí, dime tu orden.")
            comando = cola_comandos.get()
            if gui:
                gui.actualizar_historial(f"Tú: {comando}")

            # Control volumen
            if "sube el volumen" in comando or "subir volumen" in comando:
                subir_volumen()
            elif "baja el volumen" in comando or "bajar volumen" in comando:
                bajar_volumen()
            elif "silenciar" in comando or "mute" in comando:
                silenciar_volumen()
            elif "activar sonido" in comando or "quitar silencio" in comando:
                activar_sonido()

            # Control brillo
            elif "sube el brillo" in comando or "subir brillo" in comando:
                subir_brillo()
            elif "baja el brillo" in comando or "bajar brillo" in comando:
                bajar_brillo()

            # Abrir apps o archivos
            elif "abrir" in comando:
                nombre = comando.replace("abrir", "").strip()
                abrir_archivo(nombre)

            # Abrir páginas web
            elif "youtube" in comando:
                abrir_url("https://www.youtube.com")
            elif "google" in comando:
                abrir_url("https://www.google.com")
            elif "whatsapp" in comando:
                abrir_url("https://web.whatsapp.com")

            # Modo aprendizaje
            elif "modo aprendizaje" in comando or "agregar contacto" in comando or "agregar ruta" in comando:
                modo_aprendizaje()

            # Apagar Jarvis (acción crítica)
            elif "apagar jarvis" in comando or "desactivar jarvis" in comando:
                pedir_confirmacion("apagar Jarvis")

            elif "salir" in comando or "cerrar asistente" in comando:
                hablar("Hasta luego.")
                QtWidgets.QApplication.quit()
                break

            else:
                # Si no entiende, usa ChatGPT para responder
                respuesta = usar_chatgpt(comando)
                hablar(respuesta)
                if gui:
                    gui.actualizar_historial(f"Jarvis: {respuesta}")

# -------------- MAIN --------------

def main():
    app = QtWidgets.QApplication(sys.argv)

    gui = JarvisGUI()
    gui.show()

    hilo_escuchar = threading.Thread(target=reconocer_offline, daemon=True)
    hilo_escuchar.start()

    hilo_procesar = threading.Thread(target=procesar_comandos, args=(gui,), daemon=True)
    hilo_procesar.start()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
import sys
import os
import json
import threading
import queue
import datetime
import platform
import logging
import pyttsx3
import webbrowser
import whisper
import speech_recognition as sr
import openai
from PyQt6 import QtWidgets, QtCore

# Audio y brillo Windows
from ctypes import POINTER, cast
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import screen_brightness_control as sbc

# -------------- CONFIGURACIÓN --------------

PALABRA_CLAVE = "jarvis"
OPENAI_API_KEY = "TU_API_KEY_AQUI"  # Cambia aquí tu API Key real
openai.api_key = OPENAI_API_KEY

RUTAS_FILE = "rutas.json"
CONTACTOS_FILE = "contactos.json"

logging.basicConfig(filename="jarvis_log.txt", level=logging.INFO, format="%(asctime)s - %(message)s")

cola_comandos = queue.Queue()
jarvis_activado = True
esperando_confirmacion = False
ultima_accion = None

# -------------- VOZ --------------

engine = pyttsx3.init()
engine.setProperty('rate', 170)
engine.setProperty('volume', 1.0)
voices = engine.getProperty('voices')
for v in voices:
    if "spanish" in v.name.lower() or "es_" in v.id.lower():
        engine.setProperty('voice', v.id)
        break

def hablar(texto):
    logging.info(f"Jarvis dice: {texto}")
    print("Jarvis:", texto)
    engine.say(texto)
    engine.runAndWait()

# -------------- DATOS --------------

def cargar_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logging.error(f"Error al cargar {path}: {e}")
            return default
    else:
        return default

def guardar_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logging.error(f"Error al guardar {path}: {e}")

RUTAS_PERSONALIZADAS = cargar_json(RUTAS_FILE, {
    "proyecto final": r"C:\Users\zapat\Documents\proyectoFinal",
    "spotify": r"C:\Users\zapat\AppData\Roaming\Spotify\Spotify.exe",
    "whatsapp": r"C:\Users\zapat\AppData\Local\WhatsApp\WhatsApp.exe",
    "musica": r"D:\Musica\playlist.mp3",
})

CONTACTOS_WHATSAPP = cargar_json(CONTACTOS_FILE, {
    "alexander": "+50512345678",
    "maria": "+50598765432",
})

# -------------- CONTROL DE VOLUMEN --------------

def get_volume_interface():
    devices = AudioUtilities.GetSpeakers()
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    volume = cast(interface, POINTER(IAudioEndpointVolume))
    return volume

vol_interface = None
if platform.system() == "Windows":
    try:
        vol_interface = get_volume_interface()
    except Exception as e:
        print("No se pudo inicializar control de volumen:", e)

def subir_volumen(paso=0.1):
    if vol_interface:
        current_vol = vol_interface.GetMasterVolumeLevelScalar()
        nuevo_vol = min(current_vol + paso, 1.0)
        vol_interface.SetMasterVolumeLevelScalar(nuevo_vol, None)
        hablar(f"Volumen subido al {int(nuevo_vol*100)}%")
    else:
        hablar("No puedo controlar el volumen.")

def bajar_volumen(paso=0.1):
    if vol_interface:
        current_vol = vol_interface.GetMasterVolumeLevelScalar()
        nuevo_vol = max(current_vol - paso, 0.0)
        vol_interface.SetMasterVolumeLevelScalar(nuevo_vol, None)
        hablar(f"Volumen bajado al {int(nuevo_vol*100)}%")
    else:
        hablar("No puedo controlar el volumen.")

def silenciar_volumen():
    if vol_interface:
        vol_interface.SetMute(1, None)
        hablar("Volumen silenciado")
    else:
        hablar("No puedo controlar el volumen.")

def activar_sonido():
    if vol_interface:
        vol_interface.SetMute(0, None)
        hablar("Sonido activado")
    else:
        hablar("No puedo controlar el volumen.")

# -------------- CONTROL DE BRILLO --------------

def subir_brillo(paso=10):
    try:
        current = sbc.get_brightness(display=0)
        nuevo = min(current[0] + paso, 100)
        sbc.set_brightness(nuevo, display=0)
        hablar(f"Brillo subido al {nuevo} porciento")
    except Exception as e:
        hablar(f"No puedo controlar el brillo: {e}")

def bajar_brillo(paso=10):
    try:
        current = sbc.get_brightness(display=0)
        nuevo = max(current[0] - paso, 0)
        sbc.set_brightness(nuevo, display=0)
        hablar(f"Brillo bajado al {nuevo} porciento")
    except Exception as e:
        hablar(f"No puedo controlar el brillo: {e}")

# -------------- ABRIR ARCHIVOS Y URLS --------------

def abrir_archivo(nombre):
    nombre = nombre.lower()
    ruta = RUTAS_PERSONALIZADAS.get(nombre)
    if ruta and os.path.exists(ruta):
        hablar(f"Abriendo {nombre}")
        os.startfile(ruta)
    else:
        hablar(f"No encontré {nombre}")

def abrir_url(url):
    hablar("Abriendo navegador")
    webbrowser.open(url)

# -------------- MODO APRENDIZAJE --------------

def modo_aprendizaje():
    hablar("Modo aprendizaje activado. Dime qué quieres agregar: contacto o ruta.")
    tipo = cola_comandos.get().lower()
    if "contacto" in tipo:
        hablar("Dime el nombre del contacto.")
        nombre = cola_comandos.get().lower()
        hablar(f"Dime el número con código de país para {nombre}.")
        numero = cola_comandos.get()
        CONTACTOS_WHATSAPP[nombre] = numero
        guardar_json(CONTACTOS_FILE, CONTACTOS_WHATSAPP)
        hablar(f"Contacto {nombre} agregado.")
    elif "ruta" in tipo:
        hablar("Dime el nombre para la ruta.")
        nombre = cola_comandos.get().lower()
        hablar(f"Dime la ruta completa para {nombre}.")
        ruta = cola_comandos.get()
        RUTAS_PERSONALIZADAS[nombre] = ruta
        guardar_json(RUTAS_FILE, RUTAS_PERSONALIZADAS)
        hablar(f"Ruta {nombre} agregada.")
    else:
        hablar("No entendí que quieres agregar.")

# -------------- CONFIRMACIONES --------------

def pedir_confirmacion(accion):
    global esperando_confirmacion, ultima_accion
    hablar(f"¿Estás seguro que quieres {accion}? Di sí para confirmar.")
    esperando_confirmacion = True
    ultima_accion = accion

def confirmar_accion(respuesta):
    global esperando_confirmacion, ultima_accion
    if "sí" in respuesta or "si" in respuesta:
        hablar(f"Confirmado. Ejecutando {ultima_accion}.")
        return True
    else:
        hablar("Acción cancelada.")
        esperando_confirmacion = False
        ultima_accion = None
        return False

# -------------- CHATGPT --------------

def usar_chatgpt(mensaje):
    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role":"user","content":mensaje}],
            max_tokens=200,
            temperature=0.7
        )
        return response['choices'][0]['message']['content'].strip()
    except Exception as e:
        logging.error(f"Error ChatGPT: {e}")
        return "Lo siento, no puedo responder eso ahora."

# -------------- RECONOCIMIENTO OFFLINE WHISPER --------------

model = whisper.load_model("medium")

def reconocer_offline():
    r = sr.Recognizer()
    mic = sr.Microphone()
    with mic as source:
        r.adjust_for_ambient_noise(source, duration=1)

    while True:
        if not jarvis_activado:
            QtCore.QThread.msleep(500)  # Reduce CPU cuando está desactivado
            continue
        try:
            with mic as source:
                print("Escuchando con Whisper...")
                audio = r.listen(source, phrase_time_limit=6)
            with open("temp.wav", "wb") as f:
                f.write(audio.get_wav_data())
            resultado = model.transcribe("temp.wav", language="es")
            texto = resultado["text"].lower().strip()
            print("Tú (offline):", texto)
            logging.info(f"Tú offline: {texto}")
            cola_comandos.put(texto)
        except Exception as e:
            hablar(f"Error en reconocimiento offline: {e}")

# -------------- INTERFAZ GRÁFICA --------------

class JarvisGUI(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Jarvis Asistente")
        self.setGeometry(200, 200, 600, 400)
        self.layout = QtWidgets.QVBoxLayout()

        self.historial = QtWidgets.QTextEdit()
        self.historial.setReadOnly(True)

        self.estado = QtWidgets.QLabel("Estado: Activado")

        self.btn_activar = QtWidgets.QPushButton("Activar Jarvis")
        self.btn_desactivar = QtWidgets.QPushButton("Desactivar Jarvis")
        self.btn_subir_volumen = QtWidgets.QPushButton("Subir Volumen")
        self.btn_bajar_volumen = QtWidgets.QPushButton("Bajar Volumen")
        self.btn_subir_brillo = QtWidgets.QPushButton("Subir Brillo")
        self.btn_bajar_brillo = QtWidgets.QPushButton("Bajar Brillo")

        self.btn_activar.clicked.connect(self.activar_jarvis)
        self.btn_desactivar.clicked.connect(self.desactivar_jarvis)
        self.btn_subir_volumen.clicked.connect(subir_volumen)
        self.btn_bajar_volumen.clicked.connect(bajar_volumen)
        self.btn_subir_brillo.clicked.connect(subir_brillo)
        self.btn_bajar_brillo.clicked.connect(bajar_brillo)

        self.layout.addWidget(self.historial)
        self.layout.addWidget(self.estado)
        self.layout.addWidget(self.btn_activar)
        self.layout.addWidget(self.btn_desactivar)
        self.layout.addWidget(self.btn_subir_volumen)
        self.layout.addWidget(self.btn_bajar_volumen)
        self.layout.addWidget(self.btn_subir_brillo)
        self.layout.addWidget(self.btn_bajar_brillo)

        self.setLayout(self.layout)

    def actualizar_historial(self, texto):
        self.historial.append(texto)

    def activar_jarvis(self):
        global jarvis_activado
        jarvis_activado = True
        self.estado.setText("Estado: Activado")
        hablar("Jarvis activado desde GUI")

    def desactivar_jarvis(self):
        global jarvis_activado
        jarvis_activado = False
        self.estado.setText("Estado: Desactivado")
        hablar("Jarvis desactivado desde GUI")

# -------------- PROCESAR COMANDOS (MEJORADO) --------------

def procesar_comandos(gui=None):
    global jarvis_activado, esperando_confirmacion, ultima_accion
    hablar("Jarvis activado. Estoy escuchando tus órdenes.")

    while True:
        comando = cola_comandos.get().lower().strip()
        if gui:
            gui.actualizar_historial(f"Tú: {comando}")

        print(f"Comando recibido: '{comando}'")  # Debug: muestra lo que escucha Jarvis
        logging.info(f"Comando recibido: '{comando}'")

        # Confirmaciones para acciones críticas
        if esperando_confirmacion:
            if confirmar_accion(comando):
                if ultima_accion == "apagar Jarvis":
                    hablar("Apagando Jarvis.")
                    jarvis_activado = False
                    if gui:
                        gui.estado.setText("Estado: Desactivado")
            esperando_confirmacion = False
            ultima_accion = None
            continue

        # Si Jarvis está apagado solo responde a activación
        if not jarvis_activado:
            if PALABRA_CLAVE in comando and ("enciende" in comando or "activar" in comando):
                jarvis_activado = True
                hablar("Jarvis encendido.")
                if gui:
                    gui.estado.setText("Estado: Activado")
            continue

        # Cuando detecta la palabra clave procesa comando completo
        if PALABRA_CLAVE in comando:
            # Limpiar la palabra clave del comando para interpretar la orden real
            comando_limpio = comando.replace(PALABRA_CLAVE, "").strip()

            # Si sólo dijo "jarvis" sin orden, pide el comando extra
            if comando_limpio == "":
                hablar("Estoy aquí, dime tu orden.")
                comando_limpio = cola_comandos.get().lower().strip()
                if gui:
                    gui.actualizar_historial(f"Tú: {comando_limpio}")

            # Acciones directas sin pedir más comandos
            if "apágate" in comando_limpio or "apagar jarvis" in comando_limpio or "desactivar jarvis" in comando_limpio:
                pedir_confirmacion("apagar Jarvis")
                continue

            if "sube el volumen" in comando_limpio or "subir volumen" in comando_limpio:
                subir_volumen()
                continue
            elif "baja el volumen" in comando_limpio or "bajar volumen" in comando_limpio:
                bajar_volumen()
                continue
            elif "silenciar" in comando_limpio or "mute" in comando_limpio:
                silenciar_volumen()
                continue
            elif "activar sonido" in comando_limpio or "quitar silencio" in comando_limpio:
                activar_sonido()
                continue

            if "sube el brillo" in comando_limpio or "subir brillo" in comando_limpio:
                subir_brillo()
                continue
            elif "baja el brillo" in comando_limpio or "bajar brillo" in comando_limpio:
                bajar_brillo()
                continue

            # Abrir apps o archivos - limpia y usa minúsculas para evitar errores
            if "abrir" in comando_limpio:
                nombre = comando_limpio.replace("abrir", "").strip()
                abrir_archivo(nombre)
                continue

            # Abrir páginas web conocidas
            if "youtube" in comando_limpio:
                abrir_url("https://www.youtube.com")
                continue
            elif "google" in comando_limpio:
                abrir_url("https://www.google.com")
                continue
            elif "whatsapp" in comando_limpio:
                abrir_url("https://web.whatsapp.com")
                continue

            # Modo aprendizaje para agregar contactos o rutas
            if ("modo aprendizaje" in comando_limpio or
                "agregar contacto" in comando_limpio or
                "agregar ruta" in comando_limpio):
                modo_aprendizaje()
                continue

            # Salir del asistente
            if "salir" in comando_limpio or "cerrar asistente" in comando_limpio:
                hablar("Hasta luego.")
                QtWidgets.QApplication.quit()
                break

            # Si no entiende, consulta ChatGPT
            respuesta = usar_chatgpt(comando_limpio)
            hablar(respuesta)
            if gui:
                gui.actualizar_historial(f"Jarvis: {respuesta}")

# -------------- MAIN --------------

def main():
    app = QtWidgets.QApplication(sys.argv)

    gui = JarvisGUI()
    gui.show()

    hilo_escuchar = threading.Thread(target=reconocer_offline, daemon=True)
    hilo_escuchar.start()

    hilo_procesar = threading.Thread(target=procesar_comandos, args=(gui,), daemon=True)
    hilo_procesar.start()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
