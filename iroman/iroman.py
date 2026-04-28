import cv2
import mediapipe as mp
import numpy as np
import time
import pyttsx3
import threading

# Inicializar TTS (voz tipo JARVIS)
engine = pyttsx3.init()
engine.setProperty('rate', 180)
engine.setProperty('volume', 0.9)

def speak(text):
    def _speak():
        engine.say(text)
        engine.runAndWait()
    threading.Thread(target=_speak, daemon=True).start()

# MediaPipe configuración
mp_hands = mp.solutions.hands
mp_face = mp.solutions.face_detection
mp_draw = mp.solutions.drawing_utils

hands = mp_hands.Hands(max_num_hands=5, min_detection_confidence=0.75)
face_detection = mp_face.FaceDetection(min_detection_confidence=0.75)

# Colores Iron Man HUD
COLOR_RED = (0, 0, 255)
COLOR_CYAN = (255, 255, 0)
COLOR_NEON_RED = (0, 50, 255)
COLOR_NEON_CYAN = (255, 255, 100)
COLOR_BG = (10, 10, 20)

# Tamaño video
frame_width = 1280
frame_height = 720
last_gesture_time = 0
gesture_cooldown = 2  # segundos

def draw_glowing_circle(img, center, radius, color, t):
    overlay = img.copy()
    cv2.circle(overlay, center, radius, color, -1)
    alpha = 0.15 + 0.15 * np.sin(t * 3)
    img = cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0)
    cv2.circle(img, center, radius, color, 2)
    return img

def draw_hud_text(img, text, pos, color, scale=1):
    x, y = pos
    cv2.putText(img, text, (x + 2, y + 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 5, cv2.LINE_AA)
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2, cv2.LINE_AA)

def draw_scanlines(img, spacing=15, color=(0, 255, 255), alpha=0.1):
    overlay = img.copy()
    for y in range(0, img.shape[0], spacing):
        cv2.line(overlay, (0, y), (img.shape[1], y), color, 1)
    return cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0)

def detect_gesture(hand_landmarks):
    tips_ids = [4, 8, 12, 16, 20]
    fingers = []
    for i in range(1, 5):
        tip_y = hand_landmarks.landmark[tips_ids[i]].y
        dip_y = hand_landmarks.landmark[tips_ids[i] - 2].y
        fingers.append(tip_y < dip_y)
    # Detectar solo dedo índice arriba
    if fingers[1] and all(not f for i, f in enumerate(fingers) if i != 1):
        return "point"
    return None

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, frame_width)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, frame_height)

pTime = 0

speak("Sistema Iron Man Vision iniciado.")

while True:
    ret, frame = cap.read()
    if not ret:
        break
    frame = cv2.flip(frame, 1)
    img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    results_hands = hands.process(img_rgb)
    results_faces = face_detection.process(img_rgb)

    t = time.time()

    frame[:] = COLOR_BG
    frame = draw_scanlines(frame, spacing=10, color=COLOR_CYAN, alpha=0.07)

    if results_faces.detections:
        for i, det in enumerate(results_faces.detections):
            bbox = det.location_data.relative_bounding_box
            ih, iw, _ = frame.shape
            x, y = int(bbox.xmin * iw), int(bbox.ymin * ih)
            w, h = int(bbox.width * iw), int(bbox.height * ih)
            center = (x + w // 2, y + h // 2)

            frame = draw_glowing_circle(frame, center, max(w, h) // 2, COLOR_NEON_CYAN, t)
            cv2.rectangle(frame, (x, y), (x + w, y + h), COLOR_NEON_CYAN, 2)
            draw_hud_text(frame, f"Rostro {i + 1}", (x, y - 15), COLOR_NEON_CYAN)

    if results_hands.multi_hand_landmarks:
        for i, handLms in enumerate(results_hands.multi_hand_landmarks):
            h, w, _ = frame.shape
            cx, cy = int(handLms.landmark[9].x * w), int(handLms.landmark[9].y * h)
            frame = draw_glowing_circle(frame, (cx, cy), 60, COLOR_NEON_RED, t)
            mp_draw.draw_landmarks(frame, handLms, mp_hands.HAND_CONNECTIONS,
                                  mp_draw.DrawingSpec(color=COLOR_NEON_RED, thickness=2, circle_radius=4),
                                  mp_draw.DrawingSpec(color=COLOR_NEON_CYAN, thickness=2))

            draw_hud_text(frame, f"Mano {i + 1}", (cx - 50, cy - 80), COLOR_NEON_RED)

            gesture = detect_gesture(handLms)
            if gesture == "point" and (t - last_gesture_time) > gesture_cooldown:
                speak("Comando reconocido: tomar foto")
                photo_name = f"foto_{int(t)}.png"
                cv2.imwrite(photo_name, frame)
                draw_hud_text(frame, "Foto tomada!", (cx - 50, cy - 110), COLOR_NEON_RED, 1.5)
                last_gesture_time = t

    cTime = time.time()
    fps = 1 / max(cTime - pTime, 0.001)
    pTime = cTime
    draw_hud_text(frame, f"FPS: {int(fps)}", (10, 30), COLOR_NEON_RED)
    draw_hud_text(frame, "Iron Man Vision 3000 Ultra++", (10, 60), COLOR_NEON_CYAN)

    cv2.imshow("Iron Man Vision 3000 Ultra++", frame)
    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        speak("Sistema finalizado. Hasta pronto.")
        break

cap.release()
cv2.destroyAllWindows()
