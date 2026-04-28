import cv2
import mediapipe as mp
import numpy as np
import math
import os
import time
import random
import csv
from collections import deque

# ======================================================
# CONFIGURACIÓN GLOBAL
# ======================================================
WIDTH, HEIGHT = 1280, 720
CAM_INDEX = 0
CAPTURE_DIR = "captures"
VIDEO_DIR = "videos"
LOG_DIR = "logs"
CSV_FILE = "metrics.csv"
MAX_RUNTIME = 300  # segundos máximo antes de cerrar
MAX_CAPTURES = 20
NUM_INITIAL_PARTICLES = 50
MAX_PARTICLES = 200

os.makedirs(CAPTURE_DIR, exist_ok=True)
os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# ======================================================
# UTILIDADES
# ======================================================
def clamp(v, vmin, vmax):
    return max(vmin, min(vmax, v))

def dist(a, b):
    return np.linalg.norm(a - b)

def angle(p1, p2):
    delta = p2 - p1
    return math.atan2(delta[1], delta[0])

# ======================================================
# FILTRO DOBLE SUAVE
# ======================================================
class SmoothFilter:
    def __init__(self, alpha=0.5):
        self.alpha = alpha
        self.prev_pos = None
        self.prev_vel = np.zeros(2)

    def update(self, pos):
        pos = np.array(pos, float)
        if self.prev_pos is None:
            self.prev_pos = pos
            return pos
        vel = pos - self.prev_pos
        vel = self.alpha * vel + (1 - self.alpha) * self.prev_vel
        smooth = self.prev_pos + vel
        self.prev_pos = smooth
        self.prev_vel = vel
        return smooth

# ======================================================
# PARTÍCULA CUÁNTICA
# ======================================================
class QuantumParticle:
    def __init__(self, pos, amp=1.0):
        self.pos = np.array(pos, float)
        self.vel = np.random.randn(2) * 0.5
        self.amp = amp
        self.phase = random.random() * 2 * math.pi
        self.grabbed = False
        self.color = (255, 255, 255)
        self.acc = np.zeros(2)
        self.prev_pos = self.pos.copy()

    def apply_force(self, f):
        self.acc += f

    def update(self, target=None):
        if self.grabbed and target is not None:
            direction = target - self.pos
            self.vel += direction * 0.15
        self.vel += self.acc
        self.pos += self.vel
        self.vel *= 0.92
        self.acc = np.zeros(2)
        self.pos[0] = clamp(self.pos[0], 0, WIDTH)
        self.pos[1] = clamp(self.pos[1], 0, HEIGHT)

    def draw(self, frame):
        radius = int(self.amp * 20)
        overlay = frame.copy()
        cv2.circle(overlay, tuple(self.pos.astype(int)), radius, self.color, -1)
        alpha = 0.2 + 0.3 * math.sin(time.time() + self.phase)
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)

# ======================================================
# ESTADOS
# ======================================================
class State:
    IDLE = "IDLE"
    TRACKING = "TRACKING"
    GRABBING = "GRABBING"

# ======================================================
# TRAJECTORIAS
# ======================================================
class TrajectoryLogger:
    def __init__(self, maxlen=500):
        self.points = deque(maxlen=maxlen)

    def add(self, p):
        self.points.append(tuple(p))

    def draw(self, frame):
        for i in range(1, len(self.points)):
            pt1 = tuple(map(int, self.points[i-1]))
            pt2 = tuple(map(int, self.points[i]))
            cv2.line(frame, pt1, pt2, (100, 100, 255), 1)

# ======================================================
# DETECCIÓN DE GESTOS
# ======================================================
def detect_gestures(hand_landmarks):
    tips = {i: np.array([hand_landmarks.landmark[i].x, hand_landmarks.landmark[i].y]) for i in range(21)}
    pinch = np.linalg.norm(tips[4] - tips[8]) < 0.04
    fist = all(np.linalg.norm(tips[i] - tips[i-2]) < 0.05 for i in [8,12,16,20])
    thumb_up = tips[4][1] < tips[3][1] and all(tips[i][1] > tips[i-2][1] for i in [8,12,16,20])
    index_up = tips[8][1] < tips[6][1] and all(tips[i][1] > tips[i-2][1] for i in [12,16,20])
    ok = np.linalg.norm(tips[4] - tips[8]) < 0.04 and all(tips[i][1] < tips[i-2][1] for i in [12,16,20])
    return {"pinch": pinch, "fist": fist, "thumb_up": thumb_up, "index_up": index_up, "ok": ok}

# ======================================================
# SISTEMA PRINCIPAL
# ======================================================
class QuantumSandbox:
    def __init__(self):
        self.cap = cv2.VideoCapture(CAM_INDEX)
        self.cap.set(3, WIDTH)
        self.cap.set(4, HEIGHT)

        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            max_num_hands=2,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        )
        self.drawer = mp.solutions.drawing_utils
        self.filter = SmoothFilter()
        self.logger = TrajectoryLogger()
        self.state = State.IDLE
        self.prev_time = time.time()
        self.start_time = time.time()
        self.capture_count = 0
        self.recording = False
        self.video_writer = None

        self.particles = [QuantumParticle((random.randint(0, WIDTH), random.randint(0, HEIGHT))) for _ in range(NUM_INITIAL_PARTICLES)]

        with open(CSV_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["time","particle_id","x","y","vx","vy","phase","amp"])

    # Captura de foto
    def capture_photo(self, frame):
        filename = f"{CAPTURE_DIR}/photo_{int(time.time())}.png"
        cv2.imwrite(filename, frame)
        self.capture_count += 1
        print(f"[INFO] Foto guardada: {filename}")

    # Video
    def start_video(self):
        filename = f"{VIDEO_DIR}/video_{int(time.time())}.avi"
        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        self.video_writer = cv2.VideoWriter(filename, fourcc, 30, (WIDTH, HEIGHT))
        self.recording = True
        print(f"[INFO] Grabación iniciada: {filename}")

    def stop_video(self):
        if self.video_writer:
            self.video_writer.release()
            self.video_writer = None
        self.recording = False
        print(f"[INFO] Grabación detenida")

    # Procesa mano
    def process_hand(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = self.hands.process(rgb)
        if not res.multi_hand_landmarks:
            self.state = State.IDLE
            return None, None, None, None

        hand = res.multi_hand_landmarks[0]
        self.drawer.draw_landmarks(frame, hand, self.mp_hands.HAND_CONNECTIONS)

        ix, iy = int(hand.landmark[8].x * WIDTH), int(hand.landmark[8].y * HEIGHT)
        tx, ty = int(hand.landmark[4].x * WIDTH), int(hand.landmark[4].y * HEIGHT)
        wrist = np.array([hand.landmark[0].x * WIDTH, hand.landmark[0].y * HEIGHT])

        finger = self.filter.update((ix, iy))
        pinch = math.hypot(ix - tx, iy - ty) < 40
        rotation = angle(wrist, finger)
        gestures = detect_gestures(hand)
        self.logger.add(finger)
        self.state = State.GRABBING if pinch else State.TRACKING
        return finger, pinch, rotation, gestures

    # Actualización de partículas
    def update_particles(self, finger, pinch, gestures, timestamp):
        new_particles = []
        for idx, p in enumerate(self.particles):
            d = dist(p.pos, finger) if finger is not None else 1e9
            if pinch and d < 50:
                p.grabbed = True
            elif not pinch:
                p.grabbed = False

            # Gestos especiales
            if gestures["thumb_up"] and len(self.particles) < MAX_PARTICLES:
                new_particles.append(QuantumParticle((random.randint(0, WIDTH), random.randint(0, HEIGHT))))
            if gestures["index_up"]:
                p.phase += 0.1
                p.amp = min(p.amp + 0.02, 2.0)
            if gestures["fist"]:
                p.amp = 1.0
                p.phase = random.random() * 2 * math.pi
                p.color = (255, 255, 255)
            if gestures["ok"]:
                p.color = (random.randint(0,255), random.randint(0,255), random.randint(0,255))

            # Repulsión fluida entre partículas
            for other in self.particles:
                if other == p: continue
                d_vec = p.pos - other.pos
                d_norm = np.linalg.norm(d_vec)
                if 0 < d_norm < 50:
                    p.apply_force(d_vec / (d_norm*d_norm + 1e-3) * 1.0)

            # Actualiza y dibuja
            p.update(finger if p.grabbed else None)
            p.draw(frame)

            # Guardar métricas en CSV
            with open(CSV_FILE, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([timestamp, idx, p.pos[0], p.pos[1], p.vel[0], p.vel[1], p.phase, p.amp])

        self.particles.extend(new_particles)

    # HUD
    def draw_hud(self, frame, fps):
        cv2.putText(frame, f"STATE: {self.state}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        cv2.putText(frame, f"FPS: {fps}", (20, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        cv2.putText(frame, f"Partículas: {len(self.particles)}", (20, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        cv2.putText(frame, f"Capturas: {self.capture_count}/{MAX_CAPTURES}", (20, 160),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 255), 2)
        cv2.putText(frame, "C: Foto | V: Grabar | S: Stop", (20, HEIGHT - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 180, 180), 1)

    # Loop principal
    def run(self):
        global frame
        while True:
            timestamp = time.time()
            if timestamp - self.start_time > MAX_RUNTIME or self.capture_count >= MAX_CAPTURES:
                if self.recording: self.stop_video()
                break

            ret, frame = self.cap.read()
            if not ret: continue
            frame = cv2.flip(frame, 1)

            # ← aquí corregido: recibir 4 valores
            finger, pinch, rotation, gestures = self.process_hand(frame)
            if finger is not None:
                self.update_particles(finger, pinch, gestures, timestamp)

            self.logger.draw(frame)

            now = time.time()
            fps = int(1 / (now - self.prev_time + 1e-6))
            self.prev_time = now
            self.draw_hud(frame, fps)

            if self.recording and self.video_writer:
                self.video_writer.write(frame)

            cv2.imshow("Quantum Sandbox Interactive", frame)
            key = cv2.waitKey(1)
            if key == ord("c"):
                self.capture_photo(frame)
            elif key == ord("v") and not self.recording:
                self.start_video()
            elif key == ord("s") and self.recording:
                self.stop_video()

        self.cap.release()
        cv2.destroyAllWindows()

# ======================================================
# EJECUCIÓN
# ======================================================
if __name__ == "__main__":
    QuantumSandbox().run()
