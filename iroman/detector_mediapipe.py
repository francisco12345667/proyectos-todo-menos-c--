import cv2
import mediapipe as mp
import time
import numpy as np

# Inicialización de MediaPipe
mp_hands = mp.solutions.hands
mp_face = mp.solutions.face_detection
mp_draw = mp.solutions.drawing_utils

hands = mp_hands.Hands(max_num_hands=10, min_detection_confidence=0.6)
face_detection = mp_face.FaceDetection(min_detection_confidence=0.6)

# Captura de video
cap = cv2.VideoCapture(0)
cap.set(3, 1280)  # ancho
cap.set(4, 720)   # alto

# Variables para detección de movimiento
ret, frame1 = cap.read()
ret, frame2 = cap.read()

foto_contador = 0

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    # ---- Detección de movimiento ----
    diff = cv2.absdiff(frame1, frame2)
    gray_diff = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray_diff, (5, 5), 0)
    _, thresh = cv2.threshold(blur, 25, 255, cv2.THRESH_BINARY)
    dilated = cv2.dilate(thresh, None, iterations=2)
    contours, _ = cv2.findContours(dilated, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    frame1 = frame2
    ret, frame2 = cap.read()
    if not ret:
        break

    movimiento_detectado = False
    for c in contours:
        if cv2.contourArea(c) > 1000:
            x, y, w, h = cv2.boundingRect(c)
            cv2.rectangle(frame, (x,y), (x+w, y+h), (0,255,0), 2)
            movimiento_detectado = True

    # ---- Conversión para MediaPipe ----
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # ---- Detección de rostros ----
    faces = face_detection.process(rgb)
    if faces.detections:
        for i, face in enumerate(faces.detections):
            bboxC = face.location_data.relative_bounding_box
            ih, iw, _ = frame.shape
            x = int(bboxC.xmin * iw)
            y = int(bboxC.ymin * ih)
            w = int(bboxC.width * iw)
            h = int(bboxC.height * ih)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
            cv2.putText(frame, f'Rostro {i+1}', (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,0,0), 2)

            # ---- Pupilas dentro del rostro ----
            ojo_region = frame[y:y+h, x:x+w]
            if ojo_region.size > 0:
                gray_ojo = cv2.cvtColor(ojo_region, cv2.COLOR_BGR2GRAY)
                ojos = cv2.HoughCircles(gray_ojo, cv2.HOUGH_GRADIENT, dp=1.5, minDist=20,
                                        param1=50, param2=30, minRadius=3, maxRadius=10)
                if ojos is not None:
                    for circulo in ojos[0, :]:
                        cx, cy, r = int(circulo[0]), int(circulo[1]), int(circulo[2])
                        cv2.circle(ojo_region, (cx, cy), r, (0, 0, 255), 2)

    # ---- Detección de manos ----
    results_hands = hands.process(rgb)
    if results_hands.multi_hand_landmarks:
        for i, handLms in enumerate(results_hands.multi_hand_landmarks):
            mp_draw.draw_landmarks(frame, handLms, mp_hands.HAND_CONNECTIONS)
            cv2.putText(frame, f'Mano {i+1}', (10, 30 + i*30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2)

    # ---- Mostrar estado de movimiento ----
    if movimiento_detectado:
        cv2.putText(frame, "Movimiento detectado", (900, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,200,0), 2)
        foto_nombre = f"foto_{foto_contador}.png"
        cv2.imwrite(foto_nombre, frame)
        foto_contador += 1

    # ---- Mostrar el frame ----
    cv2.imshow("Detector Total", frame)

    # ---- Salir con 'q' ----
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Limpieza
cap.release()
cv2.destroyAllWindows()
