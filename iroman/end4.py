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
                             QFileDialog, QMessageBox, QListWidget, QListWidgetItem,
                             QInputDialog)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtGui import QPixmap, QImage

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

# --- VOZ ---
engine = pyttsx3.init()
voices = engine.getProperty('voices')
for voice in voices:
    if 'spanish' in voice.name.lower() or 'es_' in voice.id.lower():
        engine.setProperty('voice', voice.id)
        break
engine.setProperty('rate', 150)

def speak(text):
    def _speak():
        engine.say(text)
        engine.runAndWait()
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
        print("MQTT conectado con código "+str(rc))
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

# --- DETECCIÓN DE EMOCIONES Y GESTOS CON MANOS Y ROSTRO ---
class CamaraDetector(QObject):
    frame_capturado = pyqtSignal(QImage)
    emocion_detectada = pyqtSignal(str)
    gesto_detectado = pyqtSignal(str)
    rostro_detectado = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FPS, 30)  # Intentar 30 FPS
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6
        )

        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        )

        self.detector_emociones = FER(mtcnn=True)
        self.activo = True
        self.hilo = threading.Thread(target=self.capturar_frames, daemon=True)
        self.hilo.start()

        self.ultima_emocion = None
        self.ultimo_gesto = None
        self.ultimo_rostro = None

    def capturar_frames(self):
        while self.activo:
            ret, frame = self.cap.read()
            if not ret:
                continue

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            manos_resultado = self.hands.process(rgb_frame)
            rostro_resultado = self.face_mesh.process(rgb_frame)
            emociones_resultado = self.detector_emociones.detect_emotions(frame)

            # Emociones
            emocion = None
            if emociones_resultado:
                emocion = max(emociones_resultado[0]['emotions'], key=emociones_resultado[0]['emotions'].get)
                self.emocion_detectada.emit(emocion)
                if emocion != self.ultima_emocion:
                    speak(f"Emoción detectada: {emocion}")
                    self.ultima_emocion = emocion

            # Gestos manos
            if manos_resultado.multi_hand_landmarks:
                for hand_landmarks in manos_resultado.multi_hand_landmarks:
                    mp.solutions.drawing_utils.draw_landmarks(
                        frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS,
                        mp.solutions.drawing_styles.get_default_hand_landmarks_style(),
                        mp.solutions.drawing_styles.get_default_hand_connections_style()
                    )
                gesto = self.identificar_gesto(manos_resultado.multi_hand_landmarks[0])
                self.gesto_detectado.emit(gesto)
                if gesto != self.ultimo_gesto:
                    speak(f"Gesto detectado: {gesto}")
                    self.ultimo_gesto = gesto
            else:
                self.gesto_detectado.emit("Ningún gesto detectado")
                if self.ultimo_gesto != "Ningún gesto detectado":
                    speak("No se detectan gestos")
                    self.ultimo_gesto = "Ningún gesto detectado"

            # Rostro
            if rostro_resultado.multi_face_landmarks:
                for face_landmarks in rostro_resultado.multi_face_landmarks:
                    mp.solutions.drawing_utils.draw_landmarks(
                        frame, face_landmarks, self.mp_face_mesh.FACEMESH_TESSELATION,
                        landmark_drawing_spec=None,
                        connection_drawing_spec=mp.solutions.drawing_styles.get_default_face_mesh_tesselation_style()
                    )
                self.rostro_detectado.emit("Rostro detectado")
                if self.ultimo_rostro != "Rostro detectado":
                    speak("Rostro detectado")
                    self.ultimo_rostro = "Rostro detectado"
            else:
                self.rostro_detectado.emit("No se detecta rostro")
                if self.ultimo_rostro != "No se detecta rostro":
                    speak("No se detecta rostro")
                    self.ultimo_rostro = "No se detecta rostro"

            h, w, ch = frame.shape
            bytes_per_line = ch * w
            qt_image = QImage(frame.data, w, h, bytes_per_line, QImage.Format.Format_BGR888)
            self.frame_capturado.emit(qt_image)

            time.sleep(0.01)  # Para más fluidez

    def identificar_gesto(self, landmarks):
        pulgar = landmarks.landmark[4]
        meñique = landmarks.landmark[20]
        distancia = abs(pulgar.x - meñique.x)
        if distancia < 0.05:
            return "Puño cerrado"
        else:
            return "Mano abierta"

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

# --- APP PRINCIPAL ---
class VITA(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VITA - Asistente UltraPro")
        self.resize(1200, 700)
        self.setStyleSheet("background-color: #121212; color: #00ff00; font-family: Consolas;")

        self.cola_comandos = queue.Queue()
        self.contexto_chat = []
        self.agenda = Agenda()

        self.mqtt_client = MQTTClient(MQTT_BROKER, MQTT_PORT, MQTT_TOPIC)

        self.init_ui()
        self.init_camara_detector()
        self.init_reconocedor_voz()
        self.iniciar_timers()

        self.insertar_texto("VITA lista para ayudarte. Escribe o habla para comenzar.", "VITA")
        speak("Hola, soy Vita, tu asistente personal ultra potente.")

    def init_ui(self):
        main_layout = QHBoxLayout()
        self.setLayout(main_layout)

        # Panel izquierdo
        izq_layout = QVBoxLayout()
        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        self.chat_area.setStyleSheet("background-color: #1e1e1e; color: #00ff00; font-size: 14px;")
        izq_layout.addWidget(self.chat_area)

        entrada_layout = QHBoxLayout()
        self.entrada_texto = QLineEdit()
        self.entrada_texto.setPlaceholderText("Escribe tu mensaje aquí...")
        self.entrada_texto.returnPressed.connect(self.entrada_enviar)
        entrada_layout.addWidget(self.entrada_texto)

        self.boton_enviar = QPushButton("Enviar")
        self.boton_enviar.clicked.connect(self.entrada_enviar)
        entrada_layout.addWidget(self.boton_enviar)

        self.boton_voz = QPushButton("Hablar")
        self.boton_voz.clicked.connect(self.activar_reconocimiento_voz)
        entrada_layout.addWidget(self.boton_voz)

        izq_layout.addLayout(entrada_layout)

        botones_layout = QHBoxLayout()
        self.boton_exportar = QPushButton("Exportar chat")
        self.boton_exportar.clicked.connect(self.exportar_chat)
        botones_layout.addWidget(self.boton_exportar)

        self.boton_agregar_record = QPushButton("Agregar recordatorio")
        self.boton_agregar_record.clicked.connect(self.agregar_recordatorio)
        botones_layout.addWidget(self.boton_agregar_record)

        izq_layout.addLayout(botones_layout)

        self.lista_recordatorios = QListWidget()
        self.lista_recordatorios.setStyleSheet("background-color: #222; color: #0f0;")
        izq_layout.addWidget(QLabel("Recordatorios pendientes:"))
        izq_layout.addWidget(self.lista_recordatorios)

        main_layout.addLayout(izq_layout, 2)

        # Panel derecho
        der_layout = QVBoxLayout()

        self.label_video = QLabel()
        self.label_video.setFixedSize(640, 480)
        self.label_video.setStyleSheet("background-color: black;")
        der_layout.addWidget(self.label_video, alignment=Qt.AlignmentFlag.AlignCenter)

        self.label_emocion = QLabel("Emoción detectada: -")
        self.label_emocion.setStyleSheet("font-size: 16px;")
        der_layout.addWidget(self.label_emocion)

        self.label_gesto = QLabel("Gesto detectado: -")
        self.label_gesto.setStyleSheet("font-size: 16px;")
        der_layout.addWidget(self.label_gesto)

        self.label_rostro = QLabel("Estado rostro: -")
        self.label_rostro.setStyleSheet("font-size: 16px;")
        der_layout.addWidget(self.label_rostro)

        mqtt_layout = QHBoxLayout()
        self.input_mqtt_msg = QLineEdit()
        self.input_mqtt_msg.setPlaceholderText("Mensaje MQTT a enviar")
        mqtt_layout.addWidget(self.input_mqtt_msg)

        self.btn_mqtt_enviar = QPushButton("Enviar MQTT")
        self.btn_mqtt_enviar.clicked.connect(self.enviar_mqtt)
        mqtt_layout.addWidget(self.btn_mqtt_enviar)

        der_layout.addLayout(mqtt_layout)

        main_layout.addLayout(der_layout, 1)

    def insertar_texto(self, texto, quien="VITA"):
        self.chat_area.append(f"<b>{quien}:</b> {texto}")

    def entrada_enviar(self):
        texto = self.entrada_texto.text().strip()
        if not texto:
            return
        self.insertar_texto(texto, "Tú")
        self.entrada_texto.clear()
        self.cola_comandos.put(texto)

    def activar_reconocimiento_voz(self):
        if not hasattr(self, 'reconocimiento_activo') or not self.reconocimiento_activo:
            self.reconocedor_voz = ReconocedorVoz(self.cola_comandos)
            self.reconocedor_voz.start()
            self.reconocimiento_activo = True
            speak("Reconocimiento de voz activado.")
        else:
            speak("El reconocimiento de voz ya está activo.")

    def exportar_chat(self):
        try:
            texto = self.chat_area.toPlainText()
            path, _ = QFileDialog.getSaveFileName(self, "Guardar conversación", "", "Archivo de texto (*.txt)")
            if path:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(texto)
                QMessageBox.information(self, "Éxito", "Conversación exportada correctamente.")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo exportar: {e}")

    def agregar_recordatorio(self):
        texto, ok1 = QInputDialog.getText(self, "Recordatorio", "Texto del recordatorio:")
        if not ok1 or not texto.strip():
            return
        fecha_str, ok2 = QInputDialog.getText(self, "Recordatorio", "Fecha y hora (YYYY-MM-DD HH:MM):")
        if not ok2 or not fecha_str.strip():
            return
        try:
            fecha_hora = datetime.datetime.strptime(fecha_str, "%Y-%m-%d %H:%M")
        except ValueError:
            QMessageBox.warning(self, "Error", "Formato de fecha y hora inválido.")
            return
        self.agenda.agregar(texto, fecha_hora)
        self.actualizar_lista_recordatorios()
        speak(f"Recordatorio agregado para {fecha_hora.strftime('%Y-%m-%d %H:%M')}.")

    def actualizar_lista_recordatorios(self):
        self.lista_recordatorios.clear()
        pendientes = sorted(self.agenda.recordatorios, key=lambda r: r.fecha_hora)
        for r in pendientes:
            self.lista_recordatorios.addItem(str(r))

    def check_recordatorios(self):
        pendientes = self.agenda.obtener_pendientes()
        for r in pendientes:
            self.insertar_texto(f"Recordatorio: {r.texto}", "VITA")
            speak(f"Recordatorio: {r.texto}")
        self.agenda.limpiar_pendientes()
        self.actualizar_lista_recordatorios()

    def actualizar_video(self, qimage):
        self.label_video.setPixmap(QPixmap.fromImage(qimage))

    def actualizar_emocion(self, emocion):
        self.label_emocion.setText(f"Emoción detectada: {emocion}")

    def actualizar_gesto(self, gesto):
        self.label_gesto.setText(f"Gesto detectado: {gesto}")

    def actualizar_rostro(self, estado):
        self.label_rostro.setText(f"Estado rostro: {estado}")

    def enviar_mqtt(self):
        mensaje = self.input_mqtt_msg.text().strip()
        if mensaje:
            self.mqtt_client.publicar(mensaje)
            speak("Mensaje MQTT enviado.")
            self.input_mqtt_msg.clear()

    def procesar_comandos_cola(self):
        while True:
            try:
                texto = self.cola_comandos.get(timeout=1)
            except queue.Empty:
                continue
            if texto:
                respuesta = openai_responder(texto, self.contexto_chat)
                self.contexto_chat.append({"role": "user", "content": texto})
                self.contexto_chat.append({"role": "assistant", "content": respuesta})
                self.insertar_texto(respuesta, "VITA")
                speak(respuesta)

    def iniciar_timers(self):
        self.timer_recordatorios = QTimer()
        self.timer_recordatorios.timeout.connect(self.check_recordatorios)
        self.timer_recordatorios.start(30000)  # Cada 30 segundos

    def init_camara_detector(self):
        self.camara_detector = CamaraDetector()
        self.camara_detector.frame_capturado.connect(self.actualizar_video)
        self.camara_detector.emocion_detectada.connect(self.actualizar_emocion)
        self.camara_detector.gesto_detectado.connect(self.actualizar_gesto)
        self.camara_detector.rostro_detectado.connect(self.actualizar_rostro)

    def init_reconocedor_voz(self):
        self.reconocimiento_activo = False

    def closeEvent(self, event):
        if hasattr(self, 'camara_detector'):
            self.camara_detector.detener()
        if hasattr(self, 'reconocedor_voz'):
            self.reconocedor_voz.detener()
        if hasattr(self, 'mqtt_client'):
            self.mqtt_client.desconectar()
        event.accept()

def main():
    app = QApplication(sys.argv)
    vita = VITA()

    # Hilo para procesar comandos en cola sin bloquear GUI
    hilo_comandos = threading.Thread(target=vita.procesar_comandos_cola, daemon=True)
    hilo_comandos.start()

    vita.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
