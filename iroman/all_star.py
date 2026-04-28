import sys
import os
import sqlite3
import json
import datetime
import threading
import time
import platform
import queue

import openai
import psutil
import pyttsx3
import speech_recognition as sr
import wikipedia
import paho.mqtt.client as mqtt
import numpy as np
import cv2
import mediapipe as mp

from PyQt6 import QtCore, QtGui, QtWidgets
import pyqtgraph as pg
from apscheduler.schedulers.background import BackgroundScheduler

from googletrans import Translator
from fer import FER

# -------------- CONFIGURACIÓN --------------

CONFIG = {
    "openai_api_key": "tu_openai_api_key_aqui",
    "openai_model": "gpt-4o-mini",  # Cambia a "gpt-4" si tienes acceso
    "mqtt_broker": "test.mosquitto.org",
    "mqtt_port": 1883,
    "mqtt_topic_prefix": "ironman/domotica/",
    "idioma_default": "es",
    "ui_idiomas_soportados": ["es", "en"],
    "wiki_lang": "es",
}

openai.api_key = CONFIG["openai_api_key"]

def log(text):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open("ironman_log.txt", "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {text}\n")

def safe_call(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            log(f"Error en {func.__name__}: {e}")
    return wrapper

class DatabaseManager:
    def __init__(self):
        self.conn = sqlite3.connect("ironman_memory.db", check_same_thread=False)
        self.cur = self.conn.cursor()
        self.cur.execute('''
            CREATE TABLE IF NOT EXISTS conversaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT,
                entrada TEXT,
                respuesta TEXT
            )
        ''')
        self.conn.commit()

    def guardar_dialogo(self, entrada, respuesta):
        fecha = datetime.datetime.now().isoformat()
        self.cur.execute("INSERT INTO conversaciones (fecha, entrada, respuesta) VALUES (?, ?, ?)", (fecha, entrada, respuesta))
        self.conn.commit()

    def obtener_ultimos_dialogos(self, limite=10):
        self.cur.execute("SELECT entrada, respuesta FROM conversaciones ORDER BY id DESC LIMIT ?", (limite,))
        return self.cur.fetchall()[::-1]

class AIMotor:
    def __init__(self, db):
        self.db = db
        self.memory_limit = 10
        self.system_prompt = {
            "role": "system",
            "content": "Eres Jarvis, asistente inteligente, amable, eficiente, que recuerda contexto y personaliza respuestas."
        }

    @safe_call
    def generar_respuesta(self, mensaje_usuario):
        contexto = [self.system_prompt]
        ultimos = self.db.obtener_ultimos_dialogos(self.memory_limit)
        for entrada, respuesta in ultimos:
            contexto.append({"role": "user", "content": entrada})
            contexto.append({"role": "assistant", "content": respuesta})

        contexto.append({"role": "user", "content": mensaje_usuario})

        response = openai.ChatCompletion.create(
            model=CONFIG["openai_model"],
            messages=contexto,
            max_tokens=400,
            temperature=0.7,
            n=1,
        )
        respuesta = response.choices[0].message.content.strip()
        self.db.guardar_dialogo(mensaje_usuario, respuesta)
        log(f"IA respuesta: {respuesta}")
        return respuesta

class Voz:
    def __init__(self, idioma="es"):
        self.engine = pyttsx3.init()
        self.idioma = idioma
        self.translator = Translator()
        self.configurar_voz()

    def configurar_voz(self):
        voices = self.engine.getProperty('voices')
        for v in voices:
            if self.idioma == "es" and ("spanish" in v.name.lower() or "es" in v.id.lower()):
                self.engine.setProperty('voice', v.id)
                break
            elif self.idioma == "en" and ("english" in v.name.lower() or "en" in v.id.lower()):
                self.engine.setProperty('voice', v.id)
                break
        self.engine.setProperty('rate', 160)

    @safe_call
    def hablar(self, texto):
        if self.idioma != "es":
            texto = self.translator.translate(texto, dest=self.idioma).text
        self.engine.say(texto)
        self.engine.runAndWait()

    def cambiar_idioma(self, nuevo_idioma):
        if nuevo_idioma in CONFIG["ui_idiomas_soportados"]:
            self.idioma = nuevo_idioma
            self.configurar_voz()

class ReconocimientoVoz(QtCore.QObject):
    comando_detectado = QtCore.pyqtSignal(str)

    def __init__(self, idioma="es"):
        super().__init__()
        self.recognizer = sr.Recognizer()
        self.microfono = sr.Microphone()
        self.activo = True
        self.idioma = idioma

    @safe_call
    def escuchar(self):
        with self.microfono as source:
            self.recognizer.adjust_for_ambient_noise(source)
            audio = self.recognizer.listen(source, timeout=5)
            texto = self.recognizer.recognize_google(audio, language=self.idioma)
            return texto.lower()

    def iniciar_escucha(self):
        while self.activo:
            try:
                texto = self.escuchar()
                if texto:
                    self.comando_detectado.emit(texto)
                    log(f"Comando voz: {texto}")
            except Exception as e:
                log(f"Error voz: {e}")

    def detener(self):
        self.activo = False

class IoTControl(QtCore.QObject):
    estado_cambio = QtCore.pyqtSignal(str, bool)

    def __init__(self):
        super().__init__()
        self.cliente = mqtt.Client()
        self.cliente.on_connect = self._on_connect
        self.cliente.on_message = self._on_message
        self.cliente.connect_async(CONFIG["mqtt_broker"], CONFIG["mqtt_port"])
        self.cliente.loop_start()
        self.dispositivos = {
            "luz_sala": False,
            "ventilador_habitacion": False,
            "alarma": False
        }

    def _on_connect(self, client, userdata, flags, rc):
        log(f"MQTT conectado código {rc}")
        for d in self.dispositivos.keys():
            client.subscribe(CONFIG["mqtt_topic_prefix"] + d)

    def _on_message(self, client, userdata, msg):
        topic = msg.topic[len(CONFIG["mqtt_topic_prefix"]):]
        payload = msg.payload.decode()
        estado = payload.lower() == "on"
        if topic in self.dispositivos:
            self.dispositivos[topic] = estado
            self.estado_cambio.emit(topic, estado)
            log(f"Dispositivo {topic} cambiado a {estado}")

    def enviar_comando(self, dispositivo, estado):
        topic = CONFIG["mqtt_topic_prefix"] + dispositivo
        payload = "ON" if estado else "OFF"
        self.cliente.publish(topic, payload)
        log(f"Enviando comando {payload} a {dispositivo}")

class GestosDetector(QtCore.QObject):
    gesto_detectado = QtCore.pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.hands = mp.solutions.hands.Hands(max_num_hands=2, min_detection_confidence=0.7)
        self.mp_draw = mp.solutions.drawing_utils
        self.cap = None
        self.ejecutando = False

    def abrir_camara(self):
        if self.cap is None:
            self.cap = cv2.VideoCapture(0)
        self.ejecutando = True
        threading.Thread(target=self._procesar_camara, daemon=True).start()

    def cerrar_camara(self):
        self.ejecutando = False
        if self.cap:
            self.cap.release()
            self.cap = None
        cv2.destroyAllWindows()

    def _obtener_dedos(self, landmarks):
        dedos = []
        tips = [4, 8, 12, 16, 20]
        dedos.append(1 if landmarks.landmark[tips[0]].x < landmarks.landmark[tips[0]-1].x else 0)
        for tip in tips[1:]:
            dedos.append(1 if landmarks.landmark[tip].y < landmarks.landmark[tip-2].y else 0)
        return dedos

    def _interpretar_gesto(self, dedos):
        total = sum(dedos)
        if total == 5:
            return "mano_abierta"
        if total == 0:
            return "puño"
        if dedos[1] == 1 and total == 1:
            return "dedo_indice"
        if dedos[1] == 1 and dedos[2] == 1 and total == 2:
            return "victoria"
        return "ninguno"

    def _procesar_camara(self):
        while self.ejecutando and self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                break
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            resultados = self.hands.process(frame_rgb)

            if resultados.multi_hand_landmarks:
                for hand_landmarks in resultados.multi_hand_landmarks:
                    self.mp_draw.draw_landmarks(frame, hand_landmarks, mp.solutions.hands.HAND_CONNECTIONS)
                    dedos = self._obtener_dedos(hand_landmarks)
                    gesto = self._interpretar_gesto(dedos)
                    if gesto != "ninguno":
                        self.gesto_detectado.emit(gesto)

            cv2.imshow("Ironman Cámara Gestos", frame)
            if cv2.waitKey(1) & 0xFF == 27:
                self.cerrar_camara()
                break

class EmocionesDetector(QtCore.QObject):
    emocion_detectada = QtCore.pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.detector = FER(mtcnn=True)
        self.cap = None
        self.ejecutando = False

    def abrir_camara(self):
        if self.cap is None:
            self.cap = cv2.VideoCapture(0)
        self.ejecutando = True
        threading.Thread(target=self._procesar_camara, daemon=True).start()

    def cerrar_camara(self):
        self.ejecutando = False
        if self.cap:
            self.cap.release()
            self.cap = None
        cv2.destroyAllWindows()

    def _procesar_camara(self):
        while self.ejecutando and self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                break
            resultados = self.detector.detect_emotions(frame)
            if resultados:
                emociones = resultados[0]["emotions"]
                emocion = max(emociones, key=emociones.get)
                self.emocion_detectada.emit(emocion)
            cv2.imshow("Ironman Cámara Emociones", frame)
            if cv2.waitKey(1) & 0xFF == 27:
                self.cerrar_camara()
                break

class SchedulerManager:
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.scheduler.start()

    def agregar_tarea(self, func, intervalo_minutos):
        self.scheduler.add_job(func, 'interval', minutes=intervalo_minutos)

    def detener(self):
        self.scheduler.shutdown()

class GoogleAssistantSimulado:
    def __init__(self):
        pass

    def ejecutar_comando(self, comando):
        return f"Simulando comando a Google Assistant: {comando}"

class VentanaPrincipal(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IRONMAN AI SUPER AVANZADO")
        self.setGeometry(100, 100, 1200, 900)
        self.setStyleSheet("background-color: #121212; color: #00ffff; font-family: Courier; font-size: 14px;")

        self.db = DatabaseManager()
        self.ai = AIMotor(self.db)
        self.voz = Voz(CONFIG["idioma_default"])
        self.iottest = IoTControl()
        self.gestodetector = GestosDetector()
        self.emociones_detector = EmocionesDetector()
        self.scheduler = SchedulerManager()
        self.google_assistant = GoogleAssistantSimulado()

        self.cola_comandos_voz = queue.Queue()

        self._crear_widgets()
        self._conectar_senales()

        self.reconocimiento_voz = ReconocimientoVoz(CONFIG["idioma_default"])
        self.reconocimiento_voz.comando_detectado.connect(self._procesar_comando_voz)
        self.hilo_voz = threading.Thread(target=self.reconocimiento_voz.iniciar_escucha, daemon=True)
        self.hilo_voz.start()

        self.gestodetector.gesto_detectado.connect(self._procesar_gesto)
        self.emociones_detector.emocion_detectada.connect(self._procesar_emocion)

        self.scheduler.agregar_tarea(self._recordatorio_agua, 30)

        self.insertar_texto("🧠 Ironman AI Super Avanzado listo para comandos.")
        self.voz.hablar("Sistema Ironman activado y listo para ayudarte.")

    def _crear_widgets(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        self.layout_principal = QtWidgets.QVBoxLayout(central)

        self.texto_salida = QtWidgets.QTextEdit()
        self.texto_salida.setReadOnly(True)
        self.texto_salida.setStyleSheet("background-color: #000000; color: #00ffff;")
        self.layout_principal.addWidget(self.texto_salida, 5)

        hbox_comando = QtWidgets.QHBoxLayout()
        self.entrada_comando = QtWidgets.QLineEdit()
        self.entrada_comando.setPlaceholderText("Escribe un comando o pregunta...")
        self.entrada_comando.setStyleSheet("background-color: #222222; color: #00ffff;")
        hbox_comando.addWidget(self.entrada_comando, 5)
        self.boton_enviar = QtWidgets.QPushButton("Enviar")
        self.boton_enviar.setStyleSheet("background-color: #005577; color: #ffffff;")
        hbox_comando.addWidget(self.boton_enviar)
        self.layout_principal.addLayout(hbox_comando)

        hbox_botones = QtWidgets.QHBoxLayout()
        botones = [
            ("Hora", "hora"),
            ("Fecha", "fecha"),
            ("Estado sistema", "estado"),
            ("Abrir YouTube", "abrir youtube"),
            ("Abrir Google", "abrir google"),
            ("Reproducir Música", "musica"),
            ("Captura pantalla", "captura"),
            ("Activar gestos", "activar gestos"),
            ("Desactivar gestos", "desactivar gestos"),
            ("Abrir cámara gestos", "abrir camara gestos"),
            ("Cerrar cámara gestos", "cerrar camara gestos"),
            ("Activar cámara emociones", "activar camara emociones"),
            ("Desactivar cámara emociones", "desactivar camara emociones"),
            ("Abrir cámara", "abrir camara"),
            ("Cerrar cámara", "cerrar camara"),
            ("Cambiar idioma UI", "cambiar idioma"),
            ("Ejecutar Google Assistant", "google assistant"),
            ("Salir", "salir")
        ]
        for texto, cmd in botones:
            b = QtWidgets.QPushButton(texto)
            b.setStyleSheet("background-color: #003344; color: #00ffff;")
            b.clicked.connect(lambda checked, c=cmd: self._procesar_comando(c))
            hbox_botones.addWidget(b)
        self.layout_principal.addLayout(hbox_botones)

        self.grafico_cpu = pg.PlotWidget()
        self.grafico_cpu.setBackground('#000000')
        self.grafico_cpu.showGrid(x=True, y=True)
        self.grafico_cpu.setYRange(0, 100)
        self.grafico_cpu.setTitle("Uso CPU (%)")
        self.curva_cpu = self.grafico_cpu.plot(pen=pg.mkPen('c', width=2))
        self.layout_principal.addWidget(self.grafico_cpu, 2)

        self.uso_cpu_data = []
        self.label_domotica = QtWidgets.QLabel("Estado domótica: Desconectado")
        self.label_domotica.setStyleSheet("color: #ffaa00;")
        self.layout_principal.addWidget(self.label_domotica)

        self.control_gestos_activo = False
        self.control_emociones_activo = False

    def _conectar_senales(self):
        self.boton_enviar.clicked.connect(self._enviar_comando)
        self.entrada_comando.returnPressed.connect(self._enviar_comando)
        self.iottest.estado_cambio.connect(self._actualizar_estado_domotica)
        self.timer_cpu = QtCore.QTimer()
        self.timer_cpu.timeout.connect(self._actualizar_grafico_cpu)
        self.timer_cpu.start(1000)

    def _enviar_comando(self):
        texto = self.entrada_comando.text().strip()
        if texto:
            self.insertar_texto(f"Usuario: {texto}")
            self._procesar_comando(texto)
            self.entrada_comando.clear()

    def _procesar_comando_voz(self, texto):
        self.cola_comandos_voz.put(texto)
        while not self.cola_comandos_voz.empty():
            cmd = self.cola_comandos_voz.get()
            self.insertar_texto(f"Voz: {cmd}")
            self._procesar_comando(cmd)

    def _procesar_gesto(self, gesto):
        self.insertar_texto(f"Gesto detectado: {gesto}")
        if gesto == "mano_abierta":
            self._abrir_camara()
        elif gesto == "puño":
            self._cerrar_camara()
        elif gesto == "victoria":
            self.iottest.enviar_comando("luz_sala", True)
        elif gesto == "dedo_indice":
            self.iottest.enviar_comando("luz_sala", False)

    def _procesar_emocion(self, emocion):
        self.insertar_texto(f"Emoción detectada: {emocion}")
        self.voz.hablar(f"He detectado que estás {emocion}")

    def insertar_texto(self, texto):
        self.texto_salida.append(texto)
        self.texto_salida.verticalScrollBar().setValue(self.texto_salida.verticalScrollBar().maximum())

    def _actualizar_grafico_cpu(self):
        uso = psutil.cpu_percent()
        self.uso_cpu_data.append(uso)
        if len(self.uso_cpu_data) > 60:
            self.uso_cpu_data.pop(0)
        self.curva_cpu.setData(self.uso_cpu_data)

    def _actualizar_estado_domotica(self, dispositivo, estado):
        texto = f"{dispositivo}: {'Encendido' if estado else 'Apagado'}"
        self.label_domotica.setText(f"Estado domótica: {texto}")
        self.insertar_texto(f"Estado domótica actualizado: {texto}")

    def _recordatorio_agua(self):
        self.voz.hablar("Recuerda beber agua para mantenerte hidratado.")

    def _abrir_camara(self):
        if not self.control_gestos_activo:
            self.gestodetector.abrir_camara()
            self.control_gestos_activo = True
            self.insertar_texto("Cámara de gestos activada.")

    def _cerrar_camara(self):
        if self.control_gestos_activo:
            self.gestodetector.cerrar_camara()
            self.control_gestos_activo = False
            self.insertar_texto("Cámara de gestos desactivada.")

    def _procesar_comando(self, comando):
        cmd = comando.lower()
        if cmd == "hora":
            hora = datetime.datetime.now().strftime("%H:%M:%S")
            respuesta = f"La hora actual es {hora}"
            self.insertar_texto(respuesta)
            self.voz.hablar(respuesta)
        elif cmd == "fecha":
            fecha = datetime.datetime.now().strftime("%Y-%m-%d")
            respuesta = f"Hoy es {fecha}"
            self.insertar_texto(respuesta)
            self.voz.hablar(respuesta)
        elif cmd == "estado sistema":
            cpu = psutil.cpu_percent()
            mem = psutil.virtual_memory().percent
            respuesta = f"Uso CPU: {cpu}%, Uso RAM: {mem}%"
            self.insertar_texto(respuesta)
            self.voz.hablar(respuesta)
        elif cmd == "abrir youtube":
            import webbrowser
            webbrowser.open("https://www.youtube.com")
            self.insertar_texto("Abriendo YouTube")
            self.voz.hablar("Abriendo YouTube")
        elif cmd == "abrir google":
            import webbrowser
            webbrowser.open("https://www.google.com")
            self.insertar_texto("Abriendo Google")
            self.voz.hablar("Abriendo Google")
        elif cmd == "musica":
            self.insertar_texto("Reproduciendo música no implementado aún.")
            self.voz.hablar("Reproduciendo música, esta función está en desarrollo.")
        elif cmd == "captura pantalla":
            screenshot = pyautogui.screenshot()
            archivo = f"screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            screenshot.save(archivo)
            self.insertar_texto(f"Captura de pantalla guardada: {archivo}")
            self.voz.hablar("Captura de pantalla guardada.")
        elif cmd == "activar gestos":
            self._abrir_camara()
        elif cmd == "desactivar gestos":
            self._cerrar_camara()
        elif cmd == "abrir camara gestos":
            self._abrir_camara()
        elif cmd == "cerrar camara gestos":
            self._cerrar_camara()
        elif cmd == "activar camara emociones":
            if not self.control_emociones_activo:
                self.emociones_detector.abrir_camara()
                self.control_emociones_activo = True
                self.insertar_texto("Cámara de emociones activada.")
                self.voz.hablar("Cámara de emociones activada.")
        elif cmd == "desactivar camara emociones":
            if self.control_emociones_activo:
                self.emociones_detector.cerrar_camara()
                self.control_emociones_activo = False
                self.insertar_texto("Cámara de emociones desactivada.")
                self.voz.hablar("Cámara de emociones desactivada.")
        elif cmd == "abrir camara":
            self._abrir_camara()
        elif cmd == "cerrar camara":
            self._cerrar_camara()
        elif cmd == "cambiar idioma":
            nuevo_id = "en" if self.voz.idioma == "es" else "es"
            self.voz.cambiar_idioma(nuevo_id)
            self.insertar_texto(f"Idioma cambiado a {nuevo_id}")
            self.voz.hablar(f"Idioma cambiado a {nuevo_id}")
        elif cmd == "google assistant":
            self.insertar_texto("Ejecutando comando Google Assistant simulado.")
            resp = self.google_assistant.ejecutar_comando("Ejemplo de comando")
            self.insertar_texto(resp)
            self.voz.hablar(resp)
        elif cmd == "salir":
            self.insertar_texto("Saliendo del sistema. Hasta luego.")
            self.voz.hablar("Saliendo del sistema. Hasta luego.")
            self.reconocimiento_voz.detener()
            self.gestodetector.cerrar_camara()
            self.emociones_detector.cerrar_camara()
            self.scheduler.detener()
            QtCore.QTimer.singleShot(1000, self.close)
        else:
            respuesta = self.ai.generar_respuesta(comando)
            self.insertar_texto(f"Jarvis: {respuesta}")
            self.voz.hablar(respuesta)

def main():
    app = QtWidgets.QApplication(sys.argv)
    ventana = VentanaPrincipal()
    ventana.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
