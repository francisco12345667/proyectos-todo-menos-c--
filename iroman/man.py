import cv2
import mediapipe as mp
import numpy as np
import math
import os
import time
from collections import deque

# ======================================================
# CONFIGURACIÓN GLOBAL
# ======================================================
WIDTH, HEIGHT = 1280, 720
CAM_INDEX = 0
CAPTURE_DIR = "captures"
VIDEO_DIR = "videos"
LOG_DIR = "logs"
MAX_RUNTIME = 120  # segundos máximo antes de cerrar
MAX_CAPTURES = 10  # fotos máximas antes de cerrar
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
# FILTRO DE MOVIMIENTO SUAVIZADO
# ======================================================
class MotionFilter:
    def __init__(self, alpha=0.6):
        self.alpha = alpha
        self.prev = None
        self.prev_vel = np.zeros(2)

    def update(self, pos):
        pos = np.array(pos, float)
        if self.prev is None:
            self.prev = pos
            return pos
        vel = pos - self.prev
        vel = self.alpha * vel + (1 - self.alpha) * self.prev_vel
        smooth = self.prev + vel
        self.prev = smooth
        self.prev_vel = vel
        return smooth

# ======================================================
# OBJETO VIRTUAL CON FÍSICA
# ======================================================
class VirtualObject:
    def __init__(self, pos):
        self.pos = np.array(pos, float)
        self.vel = np.zeros(2)
        self.mass = 0.9
        self.drag = 0.85
        self.radius = 35
        self.grabbed = False
        self.color_idle = (80, 200, 255)
        self.color_grab = (0, 255, 0)
        self.angle = 0.0
        self.angular_vel = 0.0

    def update(self, target=None, rotation_target=None):
        if self.grabbed and target is not None:
            force = (target - self.pos) * self.mass
            self.vel += force
            if rotation_target is not None:
                angle_diff = rotation_target - self.angle
                self.angular_vel += angle_diff * 0.5
        else:
            self.vel *= self.drag
            self.angular_vel *= self.drag

        self.pos += self.vel
        self.angle += self.angular_vel

        self.pos[0] = clamp(self.pos[0], self.radius, WIDTH - self.radius)
        self.pos[1] = clamp(self.pos[1], self.radius, HEIGHT - self.radius)

    def draw(self, frame):
        color = self.color_grab if self.grabbed else self.color_idle
        cv2.circle(frame, tuple(self.pos.astype(int)), self.radius, color, -1)
        tip = (
            int(self.pos[0] + self.radius * math.cos(self.angle)),
            int(self.pos[1] + self.radius * math.sin(self.angle)),
        )
        cv2.line(frame, tuple(self.pos.astype(int)), tip, (0, 0, 0), 2)

# ======================================================
# SISTEMA DE ESTADOS
# ======================================================
class State:
    IDLE = "IDLE"
    TRACKING = "TRACKING"
    GRABBING = "GRABBING"

# ======================================================
# REGISTRO DE TRAJECTORIAS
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
# SISTEMA PRINCIPAL
# ======================================================
class VisionSystem:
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
        self.filter = MotionFilter()
        self.logger = TrajectoryLogger()
        self.state = State.IDLE
        self.last_capture = 0
        self.capture_count = 0
        self.prev_time = time.time()
        self.start_time = time.time()
        self.recording = False
        self.video_writer = None

        # Múltiples objetos virtuales
        self.objects = [
            VirtualObject((400, 300)),
            VirtualObject((700, 300)),
            VirtualObject((550, 500)),
            VirtualObject((300, 550)),
            VirtualObject((900, 400))
        ]

    # Captura de fotos
    def capture_photo(self, frame):
        filename = f"{CAPTURE_DIR}/photo_{int(time.time())}.png"
        cv2.imwrite(filename, frame)
        self.capture_count += 1
        print(f"[INFO] Foto guardada: {filename}")

    # Grabación de video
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

    # Procesamiento de mano y gestos
    def process_hand(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = self.hands.process(rgb)

        if not res.multi_hand_landmarks:
            self.state = State.IDLE
            return None, False, None

        hand = res.multi_hand_landmarks[0]
        self.drawer.draw_landmarks(frame, hand, self.mp_hands.HAND_CONNECTIONS)

        index_tip = hand.landmark[8]
        thumb_tip = hand.landmark[4]
        wrist = hand.landmark[0]

        ix, iy = int(index_tip.x * WIDTH), int(index_tip.y * HEIGHT)
        tx, ty = int(thumb_tip.x * WIDTH), int(thumb_tip.y * HEIGHT)
        wx, wy = int(wrist.x * WIDTH), int(wrist.y * HEIGHT)

        finger = self.filter.update((ix, iy))
        pinch = math.hypot(ix - tx, iy - ty) < 40
        rotation = angle(np.array([wx, wy]), finger)

        self.logger.add(finger)
        self.state = State.TRACKING
        return finger, pinch, rotation

    # Actualización de objetos
    def update_objects(self, finger, pinch, rotation):
        active_obj = None
        min_d = 1e9

        for obj in self.objects:
            d = dist(obj.pos, finger) if finger is not None else 1e9
            if d < min_d and d < obj.radius + 25:
                min_d = d
                active_obj = obj

        for obj in self.objects:
            obj.grabbed = False

        if active_obj and pinch:
            active_obj.grabbed = True
            self.state = State.GRABBING

        for obj in self.objects:
            obj.update(finger, rotation)

    # HUD y debug
    def draw_hud(self, frame, fps):
        cv2.putText(frame, f"STATE: {self.state}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        cv2.putText(frame, f"FPS: {fps}", (20, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        cv2.putText(frame, f"Capturas: {self.capture_count}/{MAX_CAPTURES}", (20, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        cv2.putText(frame, "C: Foto | V: Grabar | S: Stop", (20, HEIGHT - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 180, 180), 1)

    # Loop principal
    def run(self):
        while True:
            # Auto-cierre por tiempo
            if time.time() - self.start_time > MAX_RUNTIME:
                print("[INFO] Tiempo máximo alcanzado. Cerrando...")
                if self.recording:
                    self.stop_video()
                break
            # Auto-cierre por capturas
            if self.capture_count >= MAX_CAPTURES:
                print("[INFO] Número máximo de capturas alcanzado. Cerrando...")
                if self.recording:
                    self.stop_video()
                break

            ret, frame = self.cap.read()
            if not ret:
                continue
            frame = cv2.flip(frame, 1)
            finger, pinch, rotation = self.process_hand(frame)

            if finger is not None:
                self.update_objects(finger, pinch, rotation)

            for obj in self.objects:
                obj.draw(frame)

            self.logger.draw(frame)

            now = time.time()
            fps = int(1 / (now - self.prev_time + 1e-6))
            self.prev_time = now

            self.draw_hud(frame, fps)

            if self.recording and self.video_writer:
                self.video_writer.write(frame)

            cv2.imshow("Vision Core Ultimate Auto-Close", frame)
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
    VisionSystem().run()
