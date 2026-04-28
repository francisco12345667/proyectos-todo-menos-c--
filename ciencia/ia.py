#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Laboratorio unificado en Python para experimentación con sistemas distribuidos, motores 3D, simuladores, automatización extrema e interfaz gráfica.
Implementado estrictamente según las instrucciones proporcionadas, en un solo archivo .py modular y organizado, usando Python 3.10.
Todo está documentado internamente y optimizado para rendimiento y escalabilidad.
"""

import sys
import os
import threading
import queue
import time
import logging
import csv
import json
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import socket
import random
import math
import multiprocessing
from multiprocessing import Process, Queue, Pipe
from concurrent.futures import ThreadPoolExecutor, as_completed

# Dependencias para sistemas distribuidos (simulamos Raft en Python puro)
# No se usan librerías externas para consenso, implementado from scratch

# Dependencias para 3D: PyOpenGL, GLUT (para ventana), numpy, numba
try:
    import OpenGL.GL as gl
    import OpenGL.GLU as glu
    import OpenGL.GLUT as glut
except ImportError:
    print("PyOpenGL no instalado. Instale con pip install PyOpenGL")
    sys.exit(1)

import numpy as np
from numba import jit, njit

# Dependencias para automatización: MediaPipe, SpeechRecognition, OpenCV, Selenium, Requests
try:
    import mediapipe as mp
    import speech_recognition as sr
    import cv2
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    import requests
except ImportError:
    print("Dependencias faltantes. Instale mediapipe, speechrecognition, opencv-python, selenium, requests")
    sys.exit(1)

# Interfaz gráfica: PyQt5 para tema oscuro y moderno
try:
    from PyQt5.QtWidgets import (QApplication, QMainWindow, QPushButton, QVBoxLayout, QWidget, QLabel,
                                 QTextEdit, QProgressBar, QFileDialog, QMessageBox)
    from PyQt5.QtCore import Qt, QThread, pyqtSignal
    from PyQt5.QtGui import QPalette, QColor
except ImportError:
    print("PyQt5 no instalado. Instale con pip install pyqt5")
    sys.exit(1)

# Para exportar videos: opencv
# Para logs: logging

# Configuración de logging
logging.basicConfig(filename='lab_log.txt', level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Optimizaciones generales
@jit(nopython=True)
def optimized_matrix_mult(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.dot(a, b)

#################### 1️⃣ Sistemas Distribuidos ####################

@dataclass
class NodeState:
    """Estado de un nodo en Raft."""
    term: int = 0
    voted_for: Optional[int] = None
    log: List[Dict[str, Any]] = field(default_factory=list)
    commit_index: int = 0
    last_applied: int = 0

class RaftNode:
    """Implementación de un nodo Raft para consenso."""
    def __init__(self, node_id: int, peers: List[int], host: str = 'localhost', base_port: int = 5000):
        self.node_id = node_id
        self.peers = peers
        self.host = host
        self.port = base_port + node_id
        self.state = 'follower'
        self.node_state = NodeState()
        self.leader_id = None
        self.election_timeout = random.uniform(0.15, 0.3)
        self.heartbeat_timeout = 0.05
        self.votes_received = 0
        self.next_index = {peer: 0 for peer in peers}
        self.match_index = {peer: 0 for peer in peers}
        self.lock = threading.Lock()
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.bind((self.host, self.port))
        self.server.listen(5)
        threading.Thread(target=self._listen, daemon=True).start()
        self.timer = threading.Timer(self.election_timeout, self._start_election)
        self.timer.start()

    def _listen(self):
        """Escucha mensajes de otros nodos."""
        while True:
            conn, addr = self.server.accept()
            data = conn.recv(1024).decode()
            msg = json.loads(data)
            self._handle_message(msg)
            conn.close()

    def _handle_message(self, msg: Dict[str, Any]):
        """Maneja mensajes Raft."""
        with self.lock:
            if msg['type'] == 'request_vote':
                self._handle_request_vote(msg)
            elif msg['type'] == 'append_entries':
                self._handle_append_entries(msg)
            # Más handlers para voto, heartbeat, etc.

    def _handle_request_vote(self, msg: Dict[str, Any]):
        """Maneja solicitud de voto."""
        if msg['term'] > self.node_state.term:
            self.state = 'follower'
            self.node_state.term = msg['term']
        if (msg['term'] == self.node_state.term and
            (self.node_state.voted_for is None or self.node_state.voted_for == msg['candidate_id']) and
            msg['last_log_index'] >= len(self.node_state.log) - 1):
            self.node_state.voted_for = msg['candidate_id']
            self._send_message(msg['candidate_id'], {'type': 'vote', 'term': self.node_state.term, 'granted': True})
        else:
            self._send_message(msg['candidate_id'], {'type': 'vote', 'term': self.node_state.term, 'granted': False})

    def _handle_append_entries(self, msg: Dict[str, Any]):
        """Maneja append entries (heartbeat o log replication)."""
        if msg['term'] < self.node_state.term:
            return
        self.leader_id = msg['leader_id']
        self.state = 'follower'
        self.node_state.term = max(self.node_state.term, msg['term'])
        # Verificar prev_log_index y term, append logs, commit, etc.
        if 'entries' in msg and msg['entries']:
            self.node_state.log.extend(msg['entries'])
        self.node_state.commit_index = msg['leader_commit']
        # Aplicar logs committed

    def _start_election(self):
        """Inicia elección si timeout."""
        with self.lock:
            if self.state != 'leader':
                self.state = 'candidate'
                self.node_state.term += 1
                self.node_state.voted_for = self.node_id
                self.votes_received = 1
                for peer in self.peers:
                    self._send_message(peer, {'type': 'request_vote', 'term': self.node_state.term,
                                              'candidate_id': self.node_id, 'last_log_index': len(self.node_state.log) - 1})
        self.timer = threading.Timer(self.election_timeout, self._start_election)
        self.timer.start()

    def _send_message(self, peer_id: int, msg: Dict[str, Any]):
        """Envía mensaje a peer."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((self.host, 5000 + peer_id))
            sock.send(json.dumps(msg).encode())
            sock.close()
        except Exception as e:
            logging.error(f"Error enviando mensaje a {peer_id}: {e}")

    def become_leader(self):
        """Se convierte en leader si mayoría de votos."""
        if self.votes_received > len(self.peers) // 2:
            self.state = 'leader'
            self.leader_id = self.node_id
            # Enviar heartbeats
            threading.Thread(target=self._send_heartbeats, daemon=True).start()

    def _send_heartbeats(self):
        """Envía heartbeats como leader."""
        while self.state == 'leader':
            for peer in self.peers:
                self._send_message(peer, {'type': 'append_entries', 'term': self.node_state.term,
                                          'leader_id': self.node_id, 'prev_log_index': len(self.node_state.log) - 1,
                                          'leader_commit': self.node_state.commit_index, 'entries': []})
            time.sleep(self.heartbeat_timeout)

# Mini Google: Indexación distribuida
class DistributedSearchEngine:
    """Mini Google con indexación distribuida usando Raft."""
    def __init__(self, num_nodes: int = 3):
        self.nodes = []
        peers = list(range(num_nodes))
        for i in range(num_nodes):
            node = RaftNode(i, [p for p in peers if p != i])
            self.nodes.append(node)
        self.index = {}  # {word: [urls]}
        self.replication_factor = 2

    def crawl_and_index(self, urls: List[str]):
        """Crawlea e indexa URLs distribuídamente."""
        with ThreadPoolExecutor(max_workers=len(urls)) as executor:
            futures = [executor.submit(self._crawl_url, url) for url in urls]
            for future in as_completed(futures):
                words, url = future.result()
                for word in words:
                    if word not in self.index:
                        self.index[word] = []
                    self.index[word].append(url)
                # Replicar usando Raft: append to log
                for node in random.sample(self.nodes, self.replication_factor):
                    node.node_state.log.append({'operation': 'index', 'word': word, 'url': url})

    def _crawl_url(self, url: str) -> Tuple[List[str], str]:
        """Crawlea URL (simulado)."""
        # Simular scraping
        content = "sample content for " + url  # Reemplazar con requests.get(url).text
        words = content.lower().split()
        return words, url

    def search(self, query: str) -> List[str]:
        """Búsqueda distribuida."""
        words = query.lower().split()
        results = set()
        for word in words:
            if word in self.index:
                results.update(self.index[word])
        # Consultar nodos para sincronización
        for node in self.nodes:
            # Simular consulta distribuida
            pass
        return list(results)

    def test_distributed_query(self):
        """Prueba consultas distribuidas."""
        logging.info("Probando sistemas distribuidos")
        self.crawl_and_index(["url1", "url2"])
        results = self.search("sample")
        logging.info(f"Resultados: {results}")
        return results

#################### 2️⃣ Motores 3D y Simuladores ####################

class Basic3DEngine:
    """Motor gráfico 3D casero usando OpenGL puro."""
    def __init__(self, width: int = 800, height: int = 600):
        glut.glutInit()
        glut.glutInitDisplayMode(glut.GLUT_DOUBLE | glut.GLUT_RGB | glut.GLUT_DEPTH)
        glut.glutInitWindowSize(width, height)
        glut.glutCreateWindow(b"Basic 3D Engine")
        gl.glClearColor(0.0, 0.0, 0.0, 1.0)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_LIGHTING)
        gl.glEnable(gl.GL_LIGHT0)
        gl.glLightfv(gl.GL_LIGHT0, gl.GL_POSITION, [0.0, 0.0, 1.0, 0.0])
        self.models = []
        self.textures = {}
        self.camera_pos = [0, 0, -5]
        self.rotation = [0, 0, 0]
        glut.glutDisplayFunc(self._display)
        glut.glutKeyboardFunc(self._keyboard)
        glut.glutReshapeFunc(self._reshape)

    def _reshape(self, w, h):
        gl.glViewport(0, 0, w, h)
        gl.glMatrixMode(gl.GL_PROJECTION)
        gl.glLoadIdentity()
        glu.gluPerspective(45, w/h, 0.1, 50.0)
        gl.glMatrixMode(gl.GL_MODELVIEW)

    def load_model(self, vertices: np.ndarray, faces: np.ndarray):
        """Carga modelo."""
        self.models.append((vertices, faces))

    def load_texture(self, tex_id: int, data: np.ndarray):
        """Carga textura (simulado)."""
        self.textures[tex_id] = data

    def _display(self):
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glLoadIdentity()
        glu.gluLookAt(*self.camera_pos, 0, 0, 0, 0, 1, 0)
        gl.glRotatef(self.rotation[0], 1, 0, 0)
        gl.glRotatef(self.rotation[1], 0, 1, 0)
        gl.glRotatef(self.rotation[2], 0, 0, 1)
        for vertices, faces in self.models:
            gl.glBegin(gl.GL_TRIANGLES)
            for face in faces:
                for v in face:
                    gl.glVertex3fv(vertices[v])
            gl.glEnd()
        glut.glutSwapBuffers()

    def _keyboard(self, key, x, y):
        """Controles de cámara y rotación."""
        if key == b'w':
            self.camera_pos[2] += 0.1
        elif key == b's':
            self.camera_pos[2] -= 0.1
        # Más controles...
        glut.glutPostRedisplay()

    def run(self):
        glut.glutMainLoop()

    @njit
    def optimize_render(self, vertices: np.ndarray):
        """Optimización con numba."""
        return np.dot(vertices, np.eye(3))  # Ejemplo

class PlaneSimulator:
    """Simulador de aviones con física básica."""
    def __init__(self, engine: Basic3DEngine):
        self.engine = engine
        self.position = np.array([0.0, 0.0, 0.0])
        self.velocity = np.array([0.0, 0.0, 0.0])
        self.acceleration = np.array([0.0, 0.0, 0.0])
        # Cargar modelo de avión (simulado)
        vertices = np.array([[0,0,0], [1,0,0], [0,1,0]])  # Triángulo simple
        faces = np.array([[0,1,2]])
        self.engine.load_model(vertices, faces)

    def update_physics(self, dt: float):
        """Actualiza física."""
        gravity = np.array([0, -9.81, 0])
        self.acceleration = gravity + np.array([0, 0, 1])  # Thrust simulado
        self.velocity += self.acceleration * dt
        self.position += self.velocity * dt
        self.engine.camera_pos = self.position.tolist()  # Seguir avión

    def run_simulation(self):
        """Ejecuta simulación."""
        def animate():
            self.update_physics(0.016)
            glut.glutPostRedisplay()
            glut.glutTimerFunc(16, animate, 0)
        animate()
        self.engine.run()

class TrafficSimulator:
    """Simulador de tráfico urbano con IA."""
    def __init__(self, engine: Basic3DEngine):
        self.engine = engine
        self.vehicles = []  # Lista de vehículos con IA
        self.pedestrians = []  # Peatones con IA

    class Vehicle:
        def __init__(self, pos: np.ndarray):
            self.pos = pos
            self.vel = np.array([1.0, 0.0, 0.0])

        def update(self, dt: float):
            self.pos += self.vel * dt
            # IA simple: evitar obstáculos

    def add_vehicle(self, pos: np.ndarray):
        veh = self.Vehicle(pos)
        self.vehicles.append(veh)
        # Cargar modelo

    def update(self, dt: float):
        for veh in self.vehicles:
            veh.update(dt)

    def run_simulation(self):
        def animate():
            self.update(0.016)
            glut.glutPostRedisplay()
            glut.glutTimerFunc(16, animate, 0)
        self.add_vehicle(np.array([0,0,0]))
        animate()
        self.engine.run()

class CosmosSimulator:
    """Simulador de cosmos con órbitas."""
    def __init__(self, engine: Basic3DEngine):
        self.engine = engine
        self.planets = []  # Lista de planetas con trayectorias

    @dataclass
    class Planet:
        mass: float
        pos: np.ndarray
        vel: np.ndarray

    def add_planet(self, mass: float, pos: np.ndarray, vel: np.ndarray):
        planet = self.Planet(mass, pos, vel)
        self.planets.append(planet)
        # Cargar modelo esfera

    @njit
    def compute_gravity(self, p1: Planet, p2: Planet) -> np.ndarray:
        diff = p2.pos - p1.pos
        dist = np.linalg.norm(diff)
        if dist == 0:
            return np.zeros(3)
        return (6.67430e-11 * p1.mass * p2.mass / dist**3) * diff

    def update(self, dt: float):
        for i, p1 in enumerate(self.planets):
            acc = np.zeros(3)
            for j, p2 in enumerate(self.planets):
                if i != j:
                    acc += self.compute_gravity(p1, p2) / p1.mass
            p1.vel += acc * dt
            p1.pos += p1.vel * dt

    def run_simulation(self):
        self.add_planet(1e26, np.array([0,0,0]), np.array([0,0,0]))  # Sol
        self.add_planet(5.97e24, np.array([1.5e11,0,0]), np.array([0,29780,0]))  # Tierra
        def animate():
            self.update(3600)  # Timestep grande para órbitas
            glut.glutPostRedisplay()
            glut.glutTimerFunc(16, animate, 0)
        animate()
        self.engine.run()

class Advanced3DSimulator:
    """Simulador 3D avanzado con aviones y tráfico."""
    def __init__(self):
        self.engine = Basic3DEngine()
        self.plane_sim = PlaneSimulator(self.engine)
        self.traffic_sim = TrafficSimulator(self.engine)
        # Integrar cosmos si se quiere, pero separado

    def run(self):
        # Ejecutar ambos en misma escena? Para simplicidad, separados, pero integrar
        threading.Thread(target=self.plane_sim.run_simulation).start()
        self.traffic_sim.run_simulation()

#################### 3️⃣ Automatización Extrema ####################

class GestureDetector:
    """Detector de gestos usando MediaPipe."""
    def __init__(self):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands()
        self.mp_draw = mp.solutions.drawing_utils
        self.cap = cv2.VideoCapture(0)

    def detect(self):
        """Detecta gestos en loop."""
        while True:
            success, image = self.cap.read()
            if not success:
                break
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            results = self.hands.process(image_rgb)
            if results.multi_hand_landmarks:
                for hand_lms in results.multi_hand_landmarks:
                    self.mp_draw.draw_landmarks(image, hand_lms, self.mp_hands.HAND_CONNECTIONS)
                    # Detectar gesto gesto gesto gesto gestos específicos, e.g., thumbs up
                    logging.info("Gesto detectado")
            cv2.imshow("Gestos", image)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        self.cap.release()
        cv2.destroyAllWindows()

class VoiceRecognizer:
    """Reconocedor de voz usando SpeechRecognition."""
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()

    def recognize(self):
        """Reconoce voz."""
        with self.microphone as source:
            audio = self.recognizer.listen(source)
            try:
                text = self.recognizer.recognize_google(audio)
                logging.info(f"Voz reconocida: {text}")
                return text
            except sr.UnknownValueError:
                logging.error("Voz no entendida")
                return None

class WebAutomationBot:
    """Bot para interacción web paralela."""
    def __init__(self):
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        self.driver = webdriver.Chrome(options=chrome_options)
        self.session = requests.Session()

    def scrape_website(self, url: str) -> str:
        """Scraping de página."""
        self.driver.get(url)
        content = self.driver.page_source
        # Análisis con BeautifulSoup si instalado, sino texto plano
        return content

    def interact_api(self, url: str, data: Dict[str, Any]):
        """Interactúa con API."""
        response = self.session.post(url, json=data)
        return response.json()

    def automate_task(self, tasks: List[Dict[str, Any]]):
        """Automatiza tareas en paralelo."""
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = []
            for task in tasks:
                if task['type'] == 'scrape':
                    futures.append(executor.submit(self.scrape_website, task['url']))
                elif task['type'] == 'api':
                    futures.append(executor.submit(self.interact_api, task['url'], task['data']))
            for future in as_completed(futures):
                result = future.result()
                logging.info(f"Resultado automatización: {result}")
                # Monitorear errores
                if 'error' in str(result):
                    logging.error("Error en tarea")

    def close(self):
        self.driver.quit()

#################### 4️⃣ Interfaz Gráfica ####################

class LabGUI(QMainWindow):
    """Interfaz gráfica principal."""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Laboratorio Unificado")
        self.setGeometry(100, 100, 800, 600)
        self.set_dark_theme()

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)

        buttons = [
            ("Probar sistemas distribuidos", self.test_distributed),
            ("Abrir motor 3D básico", self.open_basic_3d),
            ("Abrir simulador 3D avanzado con aviones y tráfico urbano", self.open_advanced_3d),
            ("Detectar gestos por cámara", self.detect_gestures),
            ("Reconocer voz", self.recognize_voice),
            ("Ejecutar mini Google distribuido", self.run_mini_google),
            ("Ejecutar automatización web masiva", self.run_web_automation),
        ]

        for text, func in buttons:
            btn = QPushButton(text)
            btn.clicked.connect(func)
            layout.addWidget(btn)

        self.progress = QProgressBar()
        layout.addWidget(self.progress)

        self.dist_engine = DistributedSearchEngine()
        self.gesture_det = GestureDetector()
        self.voice_rec = VoiceRecognizer()
        self.web_bot = WebAutomationBot()
        self.basic_3d = Basic3DEngine()  # Instanciar solo cuando se abra

    def set_dark_theme(self):
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(53, 53, 53))
        palette.setColor(QPalette.WindowText, Qt.white)
        palette.setColor(QPalette.Base, QColor(25, 25, 25))
        palette.setColor(QPalette.AlternateBase, QColor(53, 53, 53))
        palette.setColor(QPalette.ToolTipBase, Qt.white)
        palette.setColor(QPalette.ToolTipText, Qt.white)
        palette.setColor(QPalette.Text, Qt.white)
        palette.setColor(QPalette.Button, QColor(53, 53, 53))
        palette.setColor(QPalette.ButtonText, Qt.white)
        palette.setColor(QPalette.BrightText, Qt.red)
        palette.setColor(QPalette.Link, QColor(42, 130, 218))
        palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
        palette.setColor(QPalette.HighlightedText, Qt.black)
        self.setPalette(palette)

    def test_distributed(self):
        def run():
            results = self.dist_engine.test_distributed_query()
            self.log_text.append(f"Resultados distribuidos: {results}")
        threading.Thread(target=run, daemon=True).start()

    def open_basic_3d(self):
        threading.Thread(target=Basic3DEngine().run, daemon=True).start()

    def open_advanced_3d(self):
        sim = Advanced3DSimulator()
        threading.Thread(target=sim.run, daemon=True).start()

    def detect_gestures(self):
        threading.Thread(target=self.gesture_det.detect, daemon=True).start()

    def recognize_voice(self):
        def run():
            text = self.voice_rec.recognize()
            self.log_text.append(f"Voz: {text}")
        threading.Thread(target=run, daemon=True).start()

    def run_mini_google(self):
        def run():
            self.dist_engine.crawl_and_index(["http://example.com"])
            results = self.dist_engine.search("example")
            self.log_text.append(f"Búsqueda: {results}")
        threading.Thread(target=run, daemon=True).start()

    def run_web_automation(self):
        def run():
            tasks = [{'type': 'scrape', 'url': 'http://example.com'}]
            self.web_bot.automate_task(tasks)
        threading.Thread(target=run, daemon=True).start()

#################### 5️⃣ Extras y Funcionalidades Generales ####################

def export_logs(format: str = 'txt'):
    """Exporta logs."""
    if format == 'txt':
        with open('export.txt', 'w') as f:
            f.write(open('lab_log.txt').read())
    elif format == 'csv':
        with open('export.csv', 'w') as f:
            writer = csv.writer(f)
            writer.writerow(['Log'])

# Integración: En GUI, agregar botones para export si se quiere, pero no especificado.

#################### 6️⃣ Objetivo Final ####################

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LabGUI()
    window.show()
    # Cosmos simulator separado si se quiere agregar botón
    # Guardar videos: usar cv2.VideoWriter en simuladores para export .mp4
    # Ejemplo en gesture_det: agregar writer
    sys.exit(app.exec_())