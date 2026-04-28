import sys
import os
import datetime
import threading
import queue
import time
import json
import webbrowser
import requests

from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QTextEdit, QPushButton, QLineEdit, QLabel,
                             QFileDialog, QMessageBox, QListWidget, QInputDialog)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QPixmap, QImage, QIcon, QColor, QPalette

import pyttsx3
import wikipedia
from langdetect import detect, LangDetectException
from deep_translator import GoogleTranslator
import speech_recognition as sr
import openai
import cv2
import numpy as np
import mediapipe as mp
from fer import FER
import paho.mqtt.client as mqtt

# --- CONFIGURACIÓN ---
OPENAI_API_KEY = "TU_API_OPENAI_AQUI"
OPENWEATHERMAP_API_KEY = "TU_API_OPENWEATHERMAP_AQUI"
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_TOPIC = "vita/control"

openai.api_key = OPENAI_API_KEY
wikipedia.set_lang("es")

# --- ESTILOS BASES (Oscuro y Claro) ---
ESTILO_OSCURO = """
    QWidget {
        background-color: #121212;
        color: #00ff00;
        font-family: Consolas, monospace;
        font-size: 14px;
    }
    QTextEdit, QLineEdit, QListWidget {
        background-color: #1e1e1e;
        color: #00ff00;
        border-radius: 5px;
    }
    QPushButton {
        background-color: #2e7d32;
        color: white;
        border-radius: 5px;
        padding: 8px 12px;
        font-weight: bold;
    }
    QPushButton:hover {
        background-color: #388e3c;
    }
    QListWidget {
        background-color: #222222;
        color: #0f0;
        border-radius: 5px;
    }
    QLabel {
        font-size: 16px;
        margin: 4px 0;
    }
"""

ESTILO_CLARO = """
    QWidget {
        background-color: #f0f0f0;
        color: #004400;
        font-family: Consolas, monospace;
        font-size: 14px;
    }
    QTextEdit, QLineEdit, QListWidget {
        background-color: #ffffff;
        color: #004400;
        border-radius: 5px;
    }
    QPushButton {
        background-color: #4caf50;
        color: white;
        border-radius: 5px;
        padding: 8px 12px;
        font-weight: bold;
    }
    QPushButton:hover {
        background-color: #45a049;
    }
    QListWidget {
        background-color: #e0e0e0;
        color: #007700;
        border-radius: 5px;
    }
    QLabel {
        font-size: 16px;
        margin: 4px 0;
    }
"""

# --- VOZ ---
engine = pyttsx3.init()
voices = engine.getProperty('voices')
for voice in voices:
    if 'spanish' in voice.name.lower() or 'es_' in voice.id.lower():
        engine.setProperty('voice', voice.id)
        break
engine.setProperty('rate', 150)

def speak(text, callback=None):
    def _speak():
        engine.say(text)
        engine.runAndWait()
        if callback:
            callback()
    threading.Thread(target=_speak, daemon=True).start()

# --- UTILIDADES ---

def traducir(texto, target='es'):
    try:
        idioma = detect(texto)
        if idioma != target:
            traductor = GoogleTranslator(source='auto', target=target)
            return traductor.translate(texto)
        return texto
    except LangDetectException:
        return texto
    except Exception:
        return texto

def buscar_wikipedia(consulta):
    try:
        resumen = wikipedia.summary(consulta, sentences=3)
        resumen = traducir(resumen)
        return resumen
    except wikipedia.DisambiguationError as e:
        opciones = ', '.join(e.options[:5])
        return f"Tu búsqueda es ambigua. ¿Quisiste decir: {opciones}?"
    except wikipedia.PageError:
        return "No encontré resultados en Wikipedia para tu búsqueda."
    except Exception:
        return "Ocurrió un error consultando Wikipedia."

def abrir_navegador(busqueda):
    url = f"https://www.google.com/search?q={busqueda}"
    webbrowser.open(url)

def obtener_clima(ciudad):
    try:
        url = f"http://api.openweathermap.org/data/2.5/weather?q={ciudad}&appid={OPENWEATHERMAP_API_KEY}&units=metric&lang=es"
        r = requests.get(url)
        data = r.json()
        if data.get('cod') != 200:
            return f"No encontré clima para {ciudad}."
        desc = data['weather'][0]['description']
        temp = data['main']['temp']
        return f"El clima en {ciudad} es {desc} con temperatura de {temp}°C."
    except Exception as e:
        return f"Error consultando clima: {e}"

# --- OPENAI ---

def openai_responder(mensaje, contexto=[]):
    try:
        mensajes = [{"role": "system", "content": "Eres un asistente inteligente y útil."}]
        mensajes.extend(contexto)
        mensajes.append({"role": "user", "content": mensaje})
        respuesta = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=mensajes,
            max_tokens=300,
            temperature=0.7
        )
        return respuesta.choices[0].message.content.strip()
    except Exception as e:
        return f"Error en IA: {e}"

# --- MQTT ---

class MQTTClient:
    def __init__(self, broker, port, topic, on_message_callback=None):
        self.broker = broker
        self.port = port
        self.topic = topic
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_message = on_message_callback or self.on_message
        self.client.connect(self.broker, self.port, 60)
        self.client.loop_start()

    def on_connect(self, client, userdata, flags, rc):
        print(f"MQTT conectado con código {rc}")
        self.client.subscribe(self.topic)

    def on_message(self, client, userdata, msg):
        print(f"Mensaje MQTT recibido en {msg.topic}: {msg.payload.decode()}")

    def publicar(self, mensaje):
        self.client.publish(self.topic, mensaje)

    def desconectar(self):
        self.client.loop_stop()
        self.client.disconnect()

# --- RECONOCIMIENTO DE VOZ ---

class ReconocedorVoz(threading.Thread):
    def __init__(self, cola_comandos):
        super().__init__(daemon=True)
        self.recognizer = sr.Recognizer()
        self.microfono = sr.Microphone()
        self.cola_comandos = cola_comandos
        self.activo = True

    def run(self):
        with self.microfono as source:
            self.recognizer.adjust_for_ambient_noise(source)
        while self.activo:
            try:
                with self.microfono as source:
                    audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=7)
                texto = self.recognizer.recognize_google(audio, language="es-ES").lower()
                self.cola_comandos.put(texto)
            except sr.WaitTimeoutError:
                pass
            except sr.UnknownValueError:
                pass
            except Exception as e:
                print(f"[Error voz]: {e}")

    def detener(self):
        self.activo = False

# --- DETECCIÓN DE EMOCIONES Y GESTOS ---

class CamaraDetector(QObject):
    frame_capturado = pyqtSignal(QImage)
    emocion_detectada = pyqtSignal(str)
    gesto_detectado = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.cap = cv2.VideoCapture(0)
        self.mp_hands = mp.solutions.hands.Hands(max_num_hands=1)
        self.detector_emociones = FER(mtcnn=True)
        self.activo = True
        self.hilo = threading.Thread(target=self.capturar_frames, daemon=True)
        self.hilo.start()

    def capturar_frames(self):
        while self.activo:
            ret, frame = self.cap.read()
            if not ret:
                continue

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            emocion = None
            try:
                resultados = self.detector_emociones.detect_emotions(frame)
                if resultados:
                    emocion = max(resultados[0]['emotions'], key=resultados[0]['emotions'].get)
                    self.emocion_detectada.emit(emocion)
            except Exception as e:
                print(f"[Error detección emoción]: {e}")

            gesto = None
            try:
                manos = self.mp_hands.process(rgb_frame)
                if manos.multi_hand_landmarks:
                    lm = manos.multi_hand_landmarks[0]
                    gesto = self.identificar_gesto(lm)
                    if gesto:
                        self.gesto_detectado.emit(gesto)
            except Exception as e:
                print(f"[Error detección gesto]: {e}")

            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
            self.frame_capturado.emit(qt_image)

            time.sleep(0.03)

    def identificar_gesto(self, landmarks):
        try:
            pulgar = landmarks.landmark[4]
            meñique = landmarks.landmark[20]
            distancia = abs(pulgar.x - meñique.x)
            if distancia < 0.05:
                return "Puño cerrado"
            else:
                return "Mano abierta"
        except Exception as e:
            print(f"[Error identificar gesto]: {e}")
            return None

    def detener(self):
        self.activo = False
        self.cap.release()

# --- AGENDA Y RECORDATORIOS ---

class Recordatorio:
    def __init__(self, texto, fecha_hora):
        self.texto = texto
        self.fecha_hora = fecha_hora

    def __str__(self):
        return f"{self.fecha_hora.strftime('%Y-%m-%d %H:%M')} - {self.texto}"

class Agenda:
    def __init__(self):
        self.recordatorios = []
        self.lock = threading.Lock()

    def agregar(self, texto, fecha_hora):
        with self.lock:
            self.recordatorios.append(Recordatorio(texto, fecha_hora))

    def borrar(self, index):
        with self.lock:
            if 0 <= index < len(self.recordatorios):
                self.recordatorios.pop(index)

    def obtener_pendientes(self):
        ahora = datetime.datetime.now()
        with self.lock:
            return [r for r in self.recordatorios if r.fecha_hora <= ahora]

    def limpiar_pendientes(self):
        ahora = datetime.datetime.now()
        with self.lock:
            self.recordatorios = [r for r in self.recordatorios if r.fecha_hora > ahora]

# --- MAIN APP ---

class VITA(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VITA - Asistente UltraPro")
        self.resize(1100, 700)

        self.tema_oscuro = True
        self.setStyleSheet(ESTILO_OSCURO)

        self.cola_comandos = queue.Queue()
        self.contexto_chat = []
        self.agenda = Agenda()

        self.mqtt_client = MQTTClient(MQTT_BROKER, MQTT_PORT, MQTT_TOPIC)

        self.init_ui()
        self.init_camara_detector()
        self.init_reconocedor_voz()
        self.iniciar_timers()

        self.insertar_texto("VITA lista para ayudarte. Escribe o habla para comenzar.", "VITA")
        speak("Hola, soy Vita, tu asistente personal ultra potente.", callback=self.audio_feedback_off)

    def init_ui(self):
        main_layout = QHBoxLayout()
        self.setLayout(main_layout)

        # IZQUIERDA: Chat + entrada + botones
        izq_layout = QVBoxLayout()
        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        izq_layout.addWidget(self.chat_area)

        entrada_layout = QHBoxLayout()
        self.entrada_texto = QLineEdit()
        self.entrada_texto.setPlaceholderText("Escribe tu mensaje aquí...")
        self.entrada_texto.returnPressed.connect(self.entrada_enviar)
        entrada_layout.addWidget(self.entrada_texto)

        self.boton_enviar = QPushButton("Enviar")
        self.boton_enviar.setToolTip("Enviar mensaje escrito")
        self.boton_enviar.clicked.connect(self.entrada_enviar)
        self.boton_enviar.setIcon(QIcon.fromTheme("mail-send"))
        entrada_layout.addWidget(self.boton_enviar)

        self.boton_voz = QPushButton("Hablar")
        self.boton_voz.setToolTip("Hablar para enviar mensaje por voz")
        self.boton_voz.clicked.connect(self.activar_reconocimiento_voz)
        self.boton_voz.setIcon(QIcon.fromTheme("microphone"))
        entrada_layout.addWidget(self.boton_voz)

        izq_layout.addLayout(entrada_layout)

        # Botones adicionales
        botones_layout = QHBoxLayout()
        self.boton_exportar = QPushButton("Exportar chat")
        self.boton_exportar.setToolTip("Guardar conversación en archivo de texto")
        self.boton_exportar.clicked.connect(self.exportar_chat)
        self.boton_exportar.setIcon(QIcon.fromTheme("document-save"))
        botones_layout.addWidget(self.boton_exportar)

        self.boton_agregar_record = QPushButton("Agregar recordatorio")
        self.boton_agregar_record.setToolTip("Agregar nuevo recordatorio")
        self.boton_agregar_record.clicked.connect(self.agregar_recordatorio)
        self.boton_agregar_record.setIcon(QIcon.fromTheme("alarm-add"))
        botones_layout.addWidget(self.boton_agregar_record)

        self.boton_tema = QPushButton("Tema Claro")
        self.boton_tema.setToolTip("Cambiar entre tema oscuro y claro")
        self.boton_tema.clicked.connect(self.cambiar_tema)
        self.boton_tema.setIcon(QIcon.fromTheme("preferences-desktop-theme"))
        botones_layout.addWidget(self.boton_tema)

        izq_layout.addLayout(botones_layout)

        # Lista recordatorios
        self.lista_recordatorios = QListWidget()
        self.lista_recordatorios.setMinimumHeight(140)
        izq_layout.addWidget(QLabel("Recordatorios pendientes:"))
        izq_layout.addWidget(self.lista_recordatorios)

        main_layout.addLayout(izq_layout, 2)

        # DERECHA: Video + info emociones/gestos + mqtt
        der_layout = QVBoxLayout()

        # Video
        self.label_video = QLabel()
        self.label_video.setFixedSize(480, 360)
        self.label_video.setStyleSheet("background-color: black; border-radius: 8px;")
        der_layout.addWidget(self.label_video, alignment=Qt.AlignmentFlag.AlignCenter)

        # Emociones y gestos
        self.label_emocion = QLabel("Emoción detectada: -")
        der_layout.addWidget(self.label_emocion)

        self.label_gesto = QLabel("Gesto detectado: -")
        der_layout.addWidget(self.label_gesto)

        # MQTT controls
        mqtt_layout = QHBoxLayout()
        self.input_mqtt_msg = QLineEdit()
        self.input_mqtt_msg.setPlaceholderText("Mensaje MQTT a enviar")
        mqtt_layout.addWidget(self.input_mqtt_msg)

        self.btn_mqtt_enviar = QPushButton("Enviar MQTT")
        self.btn_mqtt_enviar.clicked.connect(self.enviar_mqtt)
        self.btn_mqtt_enviar.setIcon(QIcon.fromTheme("network-transmit"))
        mqtt_layout.addWidget(self.btn_mqtt_enviar)

        der_layout.addLayout(mqtt_layout)

        main_layout.addLayout(der_layout, 1)

        # Feedback visual para audio (animación botón hablar)
        self.animacion_voz = QPropertyAnimation(self.boton_voz, b"styleSheet")
        self.animacion_voz.setDuration(700)
        self.animacion_voz.setLoopCount(-1)
        self.animacion_voz.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.animacion_voz.setStartValue("background-color: #2e7d32;")
        self.animacion_voz.setEndValue("background-color: #a5d6a7;")

    def iniciar_animacion_voz(self):
        self.animacion_voz.start()

    def detener_animacion_voz(self):
        self.animacion_voz.stop()
        self.boton_voz.setStyleSheet("")

    def audio_feedback_on(self):
        self.iniciar_animacion_voz()

    def audio_feedback_off(self):
        self.detener_animacion_voz()

    def cambiar_tema(self):
        # Cambio de tema simplificado para evitar redundancia y mejorar legibilidad
        self.tema_oscuro = not self.tema_oscuro
        if self.tema_oscuro:
            self.setStyleSheet(ESTILO_OSCURO)
            self.boton_tema.setText("Tema Claro")
        else:
            self.setStyleSheet(ESTILO_CLARO)
            self.boton_tema.setText("Tema Oscuro")

    def init_camara_detector(self):
        # Uso de conexión directa con señal sin función intermedia
        self.camara_detector = CamaraDetector()
        self.camara_detector.frame_capturado.connect(self.actualizar_video)
        self.camara_detector.emocion_detectada.connect(self.actualizar_emocion)
        self.camara_detector.gesto_detectado.connect(self.actualizar_gesto)

    def init_reconocedor_voz(self):
        # Control más claro del hilo de reconocimiento y estado
        self.reconocedor_voz = ReconocedorVoz(self.cola_comandos)
        self.reconocedor_voz.start()
        self.reconocimiento_activo = True

        self.procesar_comandos_activo = True
        threading.Thread(target=self.procesar_comandos_cola, daemon=True).start()

    def iniciar_timers(self):
        # Timer para recordatorios con mejor intervalo y documentación
        self.timer_recordatorios = QTimer(self)
        self.timer_recordatorios.timeout.connect(self.check_recordatorios)
        self.timer_recordatorios.start(30000)  # Se revisa cada 30 segundos

    def actualizar_video(self, qt_image):
        # Ajuste eficiente de la imagen sin recálculo constante de tamaño
        pixmap = QPixmap.fromImage(qt_image)
        self.label_video.setPixmap(pixmap.scaled(
            self.label_video.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        ))

    def actualizar_emocion(self, emocion):
        self.label_emocion.setText(f"Emoción detectada: {emocion}")

    def actualizar_gesto(self, gesto):
        self.label_gesto.setText(f"Gesto detectado: {gesto}")

    def entrada_enviar(self):
        texto = self.entrada_texto.text().strip()
        if texto:
            self.insertar_texto(texto, "Tú")
            self.entrada_texto.clear()
            self.cola_comandos.put(texto)

    def activar_reconocimiento_voz(self):
        if not self.reconocimiento_activo:
            self.reconocedor_voz = ReconocedorVoz(self.cola_comandos)
            self.reconocedor_voz.start()
            self.reconocimiento_activo = True
            self.insertar_texto("Reconocimiento de voz activado.", "VITA")
        else:
            self.reconocedor_voz.detener()
            self.reconocimiento_activo = False
            self.insertar_texto("Reconocimiento de voz desactivado.", "VITA")

    def procesar_comandos_cola(self):
        while self.procesar_comandos_activo:
            try:
                texto = self.cola_comandos.get(timeout=0.5)
            except queue.Empty:
                continue

            self.audio_feedback_on()
            respuesta = self.manejar_comando(texto)
            self.insertar_texto(respuesta, "VITA")
            speak(respuesta, callback=self.audio_feedback_off)

    def manejar_comando(self, texto):
        texto = texto.lower()

        if texto in ("salir", "cerrar", "adiós", "hasta luego"):
            self.reconocedor_voz.detener()
            self.procesar_comandos_activo = False
            self.camara_detector.detener()
            self.mqtt_client.desconectar()
            self.close()
            return "Hasta luego. ¡Cuídate!"

        if "hora" in texto:
            return f"La hora actual es {datetime.datetime.now().strftime('%H:%M:%S')}."

        # Manejo simplificado para múltiples prefijos de búsqueda
        pref_buscar = ("buscar ", "busca ", "investiga ")
        for pref in pref_buscar:
            if texto.startswith(pref):
                tema = texto[len(pref):].strip()
                if not tema:
                    return "¿Qué tema quieres que busque?"
                return buscar_wikipedia(tema)

        pref_abrir = ("abre ", "abrir ")
        for pref in pref_abrir:
            if texto.startswith(pref):
                sitio = texto[len(pref):].strip()
                if not sitio:
                    return "¿Qué sitio quieres que abra?"
                abrir_navegador(sitio)
                return f"Abriendo {sitio} en el navegador."

        pref_clima = ("clima en ", "qué clima hay en ", "cómo está el clima en ")
        for pref in pref_clima:
            if texto.startswith(pref):
                ciudad = texto[len(pref):].strip()
                return obtener_clima(ciudad)

        if texto.startswith("enciende ") or texto.startswith("apaga "):
            return self.control_domotico(texto)

        # Si no es comando directo, preguntamos IA
        try:
            self.contexto_chat.append({"role": "user", "content": texto})
            respuesta = openai_responder(texto, self.contexto_chat)
            self.contexto_chat.append({"role": "assistant", "content": respuesta})
            return respuesta
        except Exception as e:
            return f"Error al obtener respuesta IA: {e}"

    def control_domotico(self, comando):
        try:
            self.mqtt_client.publicar(comando)
            return f"Enviando comando domótico: '{comando}'."
        except Exception as e:
            return f"No pude enviar comando domótico: {e}"

    def insertar_texto(self, texto, quien="VITA"):
        # Formateo claro y consistente del chat, evitando HTML inseguro
        texto = texto.replace('<', '&lt;').replace('>', '&gt;')
        self.chat_area.append(f"<b>{quien}:</b> {texto}<br>")

    def exportar_chat(self):
        try:
            ruta, _ = QFileDialog.getSaveFileName(self, "Guardar conversación", "", "Archivos de texto (*.txt)")
            if ruta:
                with open(ruta, "w", encoding="utf-8") as f:
                    contenido = self.chat_area.toPlainText()
                    f.write(contenido)
                QMessageBox.information(self, "Exportar chat", "Conversación guardada correctamente.")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo guardar la conversación: {e}")

    def agregar_recordatorio(self):
        texto, ok = QInputDialog.getText(self, "Nuevo recordatorio", "Texto del recordatorio:")
        if ok and texto.strip():
            fecha_str, ok = QInputDialog.getText(self, "Fecha y hora", "Formato: YYYY-MM-DD HH:MM")
            if ok:
                try:
                    fecha_hora = datetime.datetime.strptime(fecha_str.strip(), "%Y-%m-%d %H:%M")
                    self.agenda.agregar(texto.strip(), fecha_hora)
                    self.actualizar_lista_recordatorios()
                    self.insertar_texto(f"Recordatorio agregado para {fecha_str}", "VITA")
                except Exception:
                    QMessageBox.warning(self, "Error", "Formato de fecha y hora inválido.")

    def actualizar_lista_recordatorios(self):
        self.lista_recordatorios.clear()
        for r in self.agenda.recordatorios:
            self.lista_recordatorios.addItem(str(r))

    def check_recordatorios(self):
        pendientes = self.agenda.obtener_pendientes()
        for r in pendientes:
            self.insertar_texto(f"Recordatorio: {r.texto}", "VITA")
            speak(f"Recordatorio: {r.texto}")
        self.agenda.limpiar_pendientes()
        self.actualizar_lista_recordatorios()

    def enviar_mqtt(self):
        msg = self.input_mqtt_msg.text().strip()
        if msg:
            self.mqtt_client.publicar(msg)
            self.insertar_texto(f"Mensaje MQTT enviado: {msg}", "VITA")
            self.input_mqtt_msg.clear()

    def closeEvent(self, event):
        # Cerramos todo limpiamente, asegurando la detención y desconexión
        self.procesar_comandos_activo = False
        if self.reconocimiento_activo:
            self.reconocedor_voz.detener()
        self.camara_detector.detener()
        self.mqtt_client.desconectar()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = VITA()
    ventana.show()
    sys.exit(app.exec())
