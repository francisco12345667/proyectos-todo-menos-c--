# ironman_ai_super_extenso.py

import sys
import os
import platform
import datetime
import json
import threading
import time
import random
import sqlite3
import asyncio
import logging
import paho.mqtt.client as mqtt
import speech_recognition as sr
import pyttsx3
import wikipedia
import pyqtgraph as pg
from PyQt6 import QtCore, QtWidgets, QtGui
from apscheduler.schedulers.background import BackgroundScheduler
import mediapipe as mp
import cv2
import numpy as np
import psutil

# ---------------------------
# -------- CONFIG ---------
# ---------------------------

# Wiki idioma
wikipedia.set_lang("es")

# Logger setup
logging.basicConfig(
    filename="ironman_ai.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# DB file
DB_NAME = "ironman_ai_super.db"

# MQTT broker para domótica simulada
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883

# -----------------------------------
# --------- DATABASE MANAGER --------
# -----------------------------------

class DatabaseManager:
    def __init__(self, db_path=DB_NAME):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.cur = self.conn.cursor()
        self._setup()
        logging.info("Base de datos inicializada.")

    def _setup(self):
        self.cur.execute("""
        CREATE TABLE IF NOT EXISTS dialogos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT,
            mensaje TEXT,
            respuesta TEXT,
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        self.conn.commit()

    def guardar_dialogo(self, usuario, mensaje, respuesta):
        self.cur.execute(
            "INSERT INTO dialogos (usuario, mensaje, respuesta) VALUES (?,?,?)",
            (usuario, mensaje, respuesta)
        )
        self.conn.commit()
        logging.info(f"Dialogo guardado: Usuario: {mensaje} | IA: {respuesta}")

    def obtener_ultimo_contexto(self, limite=8):
        self.cur.execute(
            "SELECT mensaje, respuesta FROM dialogos ORDER BY id DESC LIMIT ?", (limite,)
        )
        rows = self.cur.fetchall()
        contexto = []
        for m, r in reversed(rows):
            contexto.append(f"Usuario: {m}")
            contexto.append(f"IA: {r}")
        return "\n".join(contexto)

# --------------------------------
# --------- MOTOR AI --------------
# --------------------------------

class AIMotor:
    def __init__(self, dbm):
        self.dbm = dbm

    async def responder(self, usuario, prompt):
        # Extraer contexto para respuesta más coherente
        contexto = self.dbm.obtener_ultimo_contexto()
        prompt_comp = contexto + f"\nUsuario: {prompt}\nIA:"

        # Simulación de respuesta (aquí se integra OpenAI o similar)
        respuestas_simples = [
            f"Recibí tu mensaje: '{prompt}'. Estoy aprendiendo mucho.",
            f"Interesante lo que dices sobre '{prompt}'.",
            "Estoy analizando eso, dame un momento.",
            "Procesando tu consulta..."
        ]
        respuesta = random.choice(respuestas_simples)

        # Guardar en DB
        self.dbm.guardar_dialogo(usuario, prompt, respuesta)
        logging.info(f"Respuesta generada para: {prompt}")
        await asyncio.sleep(0.2)  # simular async
        return respuesta

# -------------------------------
# --------- VOZ TTS --------------
# -------------------------------

class Voz:
    def __init__(self, lang="es"):
        self.engine = pyttsx3.init()
        self.set_idioma(lang)
        self.engine.setProperty('rate', 150)
        self.engine.setProperty('volume', 1.0)
        logging.info("Motor de voz inicializado.")

    def set_idioma(self, lang):
        voices = self.engine.getProperty('voices')
        for v in voices:
            # Soporta español o inglés
            if lang in v.languages or lang in v.id:
                self.engine.setProperty('voice', v.id)
                logging.info(f"Voz configurada a idioma: {lang}")
                break

    def hablar(self, texto):
        logging.debug(f"Voz dice: {texto}")
        self.engine.say(texto)
        self.engine.runAndWait()

# -------------------------------
# --------- MQTT Domótica --------
# -------------------------------

class IoTControl:
    def __init__(self, broker=MQTT_BROKER, port=MQTT_PORT):
        self.client = mqtt.Client()
        try:
            self.client.connect(broker, port)
            self.client.loop_start()
            logging.info("Conectado al broker MQTT.")
        except Exception as e:
            logging.error(f"Error conexión MQTT: {e}")

    def enviar(self, topic, payload):
        try:
            self.client.publish(topic, payload)
            logging.info(f"Mensaje MQTT enviado: {topic} -> {payload}")
        except Exception as e:
            logging.error(f"Error al enviar MQTT: {e}")

# -------------------------------------
# --------- RECONOCIMIENTO VOZ --------
# -------------------------------------

class ReconocimientoVoz(QtCore.QObject):
    comando_detectado = QtCore.pyqtSignal(str)

    def __init__(self, lang="es-ES"):
        super().__init__()
        self.recognizer = sr.Recognizer()
        self.mic = sr.Microphone()
        self.lang = lang
        self.activo = True

    def escuchar(self):
        with self.mic as source:
            self.recognizer.adjust_for_ambient_noise(source)
            while self.activo:
                try:
                    audio = self.recognizer.listen(source, timeout=5)
                    texto = self.recognizer.recognize_google(audio, language=self.lang)
                    self.comando_detectado.emit(texto.lower())
                    logging.info(f"Reconocido por voz: {texto.lower()}")
                except Exception as e:
                    logging.debug(f"Reconocimiento voz error: {e}")

    def iniciar(self):
        threading.Thread(target=self.escuchar, daemon=True).start()
        logging.info("Reconocimiento de voz iniciado.")

    def parar(self):
        self.activo = False
        logging.info("Reconocimiento de voz detenido.")

# --------------------------------------
# ---------- DETECCION GESTOS -----------
# --------------------------------------

class GestosDetector(QtCore.QObject):
    gesto_detectado = QtCore.pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.75)
        self.cap = None
        self.activo = False

    def iniciar_camara(self):
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(0)
            logging.info("Cámara iniciada para detección de gestos.")
        self.activo = True
        threading.Thread(target=self._detectar, daemon=True).start()

    def cerrar_camara(self):
        self.activo = False
        if self.cap and self.cap.isOpened():
            self.cap.release()
            logging.info("Cámara cerrada.")

    def _detectar(self):
        while self.activo:
            ret, frame = self.cap.read()
            if not ret:
                continue
            img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(img_rgb)
            if results.multi_hand_landmarks:
                for handLms in results.multi_hand_landmarks:
                    dedos = self._dedos_estado(handLms)
                    gesto = self._interpretar_gesto(dedos)
                    self.gesto_detectado.emit(gesto)
            cv2.waitKey(1)

    def _dedos_estado(self, hand_landmarks):
        dedos = []
        tips = [4, 8, 12, 16, 20]
        # Pulgar
        dedos.append(1 if hand_landmarks.landmark[tips[0]].x < hand_landmarks.landmark[tips[0]-1].x else 0)
        # Otros dedos
        for tip in tips[1:]:
            dedos.append(1 if hand_landmarks.landmark[tip].y < hand_landmarks.landmark[tip-2].y else 0)
        return dedos

    def _interpretar_gesto(self, dedos):
        total = sum(dedos)
        if total == 5:
            return "mano_abierta"
        elif total == 0:
            return "puño"
        elif dedos[1] == 1 and total == 1:
            return "dedo_indice"
        elif dedos[1] == 1 and dedos[2] == 1 and total == 2:
            return "victoria"
        else:
            return "ninguno"

# --------------------------------------
# ----------- SCHEDULER TASKS -----------
# --------------------------------------

class SchedulerManager:
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.scheduler.start()
        logging.info("Scheduler iniciado.")

    def programar_tarea(self, func, trigger='interval', **kwargs):
        self.scheduler.add_job(func, trigger, **kwargs)
        logging.info(f"Tarea programada: {func.__name__} con trigger {trigger}")

    def detener(self):
        self.scheduler.shutdown()
        logging.info("Scheduler detenido.")

# -----------------------------------------
# ---------- UI PyQt6 Principal -------------
# -----------------------------------------

class VentanaPrincipal(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IRONMAN AI SUPER EXTENSO")
        self.setGeometry(40, 40, 1300, 850)

        # Inicializar componentes principales
        self.dbm = DatabaseManager()
        self.aimotor = AIMotor(self.dbm)
        self.voz = Voz()
        self.iot = IoTControl()
        self.scheduler = SchedulerManager()
        self.gestos = GestosDetector()
        self.reconocimiento_voz = ReconocimientoVoz()

        # UI setup
        self._setup_ui()
        self._conectar_signales()

        # Estado controles
        self.camara_abierta = False
        self.gestos_activados = False

        # Iniciar reconocimiento de voz
        self.reconocimiento_voz.iniciar()

        # Programar tarea de hidratación cada 30 minutos
        self.scheduler.programar_tarea(self.recordatorio_hidratacion, trigger='interval', minutes=30)

    def _setup_ui(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)

        # Textarea para diálogo
        self.area_texto = QtWidgets.QTextEdit()
        self.area_texto.setReadOnly(True)
        self.area_texto.setStyleSheet("background-color:#0f0f0f; color:#00ffcc; font-family: Consolas; font-size: 14pt;")
        layout.addWidget(self.area_texto, stretch=5)

        # Entrada y botones
        hlayout = QtWidgets.QHBoxLayout()
        self.entrada_comando = QtWidgets.QLineEdit()
        self.entrada_comando.setPlaceholderText("Escribe tu comando o pregunta aquí...")
        self.boton_enviar = QtWidgets.QPushButton("Enviar")
        hlayout.addWidget(self.entrada_comando)
        hlayout.addWidget(self.boton_enviar)
        layout.addLayout(hlayout)

        # Panel botones rápidos
        botones_rapidos_layout = QtWidgets.QHBoxLayout()
        self.btn_hora = QtWidgets.QPushButton("Hora")
        self.btn_fecha = QtWidgets.QPushButton("Fecha")
        self.btn_estado = QtWidgets.QPushButton("Estado Sistema")
        self.btn_abrir_camara = QtWidgets.QPushButton("Abrir Cámara")
        self.btn_cerrar_camara = QtWidgets.QPushButton("Cerrar Cámara")
        self.btn_activar_gestos = QtWidgets.QPushButton("Activar Control Gestos")
        self.btn_desactivar_gestos = QtWidgets.QPushButton("Desactivar Control Gestos")
        self.btn_salir = QtWidgets.QPushButton("Salir")

        for btn in [self.btn_hora, self.btn_fecha, self.btn_estado,
                    self.btn_abrir_camara, self.btn_cerrar_camara,
                    self.btn_activar_gestos, self.btn_desactivar_gestos,
                    self.btn_salir]:
            botones_rapidos_layout.addWidget(btn)
        layout.addLayout(botones_rapidos_layout)

        # Labels info
        self.label_gesto = QtWidgets.QLabel("Gesto Detectado: Ninguno")
        self.label_voz = QtWidgets.QLabel("Último Comando Voz: Ninguno")
        self.label_cpu = QtWidgets.QLabel("CPU: 0%")
        layout.addWidget(self.label_gesto)
        layout.addWidget(self.label_voz)
        layout.addWidget(self.label_cpu)

        # Gráfico uso CPU
        self.grafico_cpu = pg.PlotWidget()
        self.grafico_cpu.setBackground("#000000")
        self.grafico_cpu.setYRange(0, 100)
        self.grafico_cpu.setLabel("left", "CPU %")
        self.grafico_cpu.setLabel("bottom", "Tiempo (s)")
        self.curva_cpu = self.grafico_cpu.plot(pen=pg.mkPen(color='c', width=2))
        layout.addWidget(self.grafico_cpu, stretch=3)

        self.cpu_data = []

    def _conectar_signales(self):
        self.boton_enviar.clicked.connect(self.enviar_comando)
        self.entrada_comando.returnPressed.connect(self.enviar_comando)
        self.btn_hora.clicked.connect(lambda: self.enviar_comando_texto("hora"))
        self.btn_fecha.clicked.connect(lambda: self.enviar_comando_texto("fecha"))
        self.btn_estado.clicked.connect(lambda: self.enviar_comando_texto("estado sistema"))
        self.btn_abrir_camara.clicked.connect(self.abrir_camara)
        self.btn_cerrar_camara.clicked.connect(self.cerrar_camara)
        self.btn_activar_gestos.clicked.connect(self.activar_gestos)
        self.btn_desactivar_gestos.clicked.connect(self.desactivar_gestos)
        self.btn_salir.clicked.connect(self.cerrar_sistema)
        self.gestos.gesto_detectado.connect(self.actualizar_label_gesto)
        self.reconocimiento_voz.comando_detectado.connect(self.comando_por_voz)

        # Timer para actualizar CPU
        self.timer_cpu = QtCore.QTimer()
        self.timer_cpu.timeout.connect(self.actualizar_cpu)
        self.timer_cpu.start(1000)

    def actualizar_cpu(self):
        uso = psutil.cpu_percent()
        self.cpu_data.append(uso)
        if len(self.cpu_data) > 60:
            self.cpu_data.pop(0)
        self.curva_cpu.setData(self.cpu_data)
        self.label_cpu.setText(f"CPU: {uso}%")

    def actualizar_label_gesto(self, gesto):
        self.label_gesto.setText(f"Gesto Detectado: {gesto}")
        if gesto == "mano_abierta":
            self.voz.hablar("Mano abierta detectada")
        elif gesto == "puño":
            self.voz.hablar("Puño detectado")
        elif gesto == "dedo_indice":
            self.voz.hablar("Click simulado")
        elif gesto == "victoria":
            self.voz.hablar("Scroll hacia arriba")

    def comando_por_voz(self, texto):
        self.label_voz.setText(f"Último Comando Voz: {texto}")
        self.agregar_texto(f"[Voz] {texto}")
        asyncio.run(self.procesar_comando(texto))

    def agregar_texto(self, texto):
        self.area_texto.append(texto)
        logging.info(f"Texto en UI: {texto}")

    def enviar_comando_texto(self, texto):
        self.entrada_comando.setText(texto)
        self.enviar_comando()

    def enviar_comando(self):
        texto = self.entrada_comando.text().strip()
        if not texto:
            return
        self.entrada_comando.clear()
        self.agregar_texto(f"[Usuario] {texto}")
        asyncio.run(self.procesar_comando(texto.lower()))

    async def procesar_comando(self, texto):
        if "hora" in texto:
            ahora = datetime.datetime.now().strftime("%H:%M:%S")
            respuesta = f"La hora actual es {ahora}"
        elif "fecha" in texto:
            hoy = datetime.datetime.now().strftime("%d/%m/%Y")
            respuesta = f"Hoy es {hoy}"
        elif "estado sistema" in texto:
            cpu = psutil.cpu_percent()
            mem = psutil.virtual_memory().percent
            respuesta = f"Uso CPU: {cpu}%, Uso Memoria RAM: {mem}%"
        elif "wikipedia" in texto:
            consulta = texto.replace("wikipedia", "").strip()
            if consulta:
                try:
                    resumen = wikipedia.summary(consulta, sentences=2)
                    respuesta = f"Según Wikipedia: {resumen}"
                except Exception:
                    respuesta = "No encontré información en Wikipedia."
            else:
                respuesta = "Por favor, dime qué buscar en Wikipedia."
        elif "encender luz" in texto or "prender luz" in texto:
            self.iot.enviar("casa/luz", "ON")
            respuesta = "Luz encendida en casa."
        elif "apagar luz" in texto:
            self.iot.enviar("casa/luz", "OFF")
            respuesta = "Luz apagada en casa."
        elif "salir" in texto or "cerrar" in texto:
            respuesta = "Cerrando sistema Ironman. Hasta luego."
            self.voz.hablar(respuesta)
            self.close()
            return
        else:
            respuesta = await self.aimotor.responder("usuario", texto)

        self.agregar_texto(f"[IA] {respuesta}")
        self.voz.hablar(respuesta)

    def abrir_camara(self):
        if not self.camara_abierta:
            self.gestos.iniciar_camara()
            self.camara_abierta = True
            self.agregar_texto("[Sistema] Cámara abierta.")
        else:
            self.agregar_texto("[Sistema] La cámara ya está abierta.")

    def cerrar_camara(self):
        if self.camara_abierta:
            self.gestos.cerrar_camara()
            self.camara_abierta = False
            self.agregar_texto("[Sistema] Cámara cerrada.")
        else:
            self.agregar_texto("[Sistema] La cámara ya está cerrada.")

    def activar_gestos(self):
        if not self.gestos_activados:
            if not self.camara_abierta:
                self.abrir_camara()
            self.gestos_activados = True
            self.agregar_texto("[Sistema] Control por gestos ACTIVADO.")
        else:
            self.agregar_texto("[Sistema] Control por gestos ya estaba activo.")

    def desactivar_gestos(self):
        if self.gestos_activados:
            self.gestos_activados = False
            self.agregar_texto("[Sistema] Control por gestos DESACTIVADO.")
        else:
            self.agregar_texto("[Sistema] Control por gestos ya estaba desactivado.")

    def recordatorio_hidratacion(self):
        texto = "Recordatorio: ¡Es hora de beber agua para mantenerte hidratado!"
        self.agregar_texto(f"[Recordatorio] {texto}")
        self.voz.hablar(texto)

    def cerrar_sistema(self):
        self.voz.hablar("Cerrando sistema Ironman. Hasta luego.")
        self.close()

    def closeEvent(self, event):
        logging.info("Cerrando aplicación...")
        self.gestos.cerrar_camara()
        self.reconocimiento_voz.parar()
        self.scheduler.detener()
        event.accept()

# ---------------------------
# -------- MAIN -------------
# ---------------------------

def main():
    app = QtWidgets.QApplication(sys.argv)
    ventana = VentanaPrincipal()
    ventana.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
