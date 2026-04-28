import cv2
import mediapipe as mp
import pyttsx3
import openai
import numpy as np
import threading
import queue

# Configura tu clave de OpenAI aquí
openai.api_key = "tu_clave_aqui"

# Inicializar voz
engine = pyttsx3.init()
engine.setProperty("rate", 160)

# MediaPipe
mp_face = mp.solutions.face_mesh
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

face_mesh = mp_face.FaceMesh()
hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.7)

# Variables globales del sistema
modo_ironman = False
modo_seguridad = False
respuesta_ia = ""
orden_ia = ""

# Cola para comandos IA
comandos_ia = queue.Queue()

def analizar_ia(texto):
    global respuesta_ia
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": texto}]
        )
        respuesta_ia = response['choices'][0]['message']['content'].strip()
        engine.say(respuesta_ia)
        engine.runAndWait()
    except Exception as e:
        respuesta_ia = f"Error IA: {str(e)}"

def procesar_comandos():
    global modo_ironman, modo_seguridad, orden_ia, respuesta_ia
    while True:
        texto = comandos_ia.get()
        if texto is None:  # Señal para terminar hilo
            break
        orden_ia = f"Procesando: {texto}"
        analizar_ia(texto)
        comandos_ia.task_done()

def dibujar_interfaz(frame):
    h, w, _ = frame.shape
    cv2.rectangle(frame, (10, 10), (w - 10, 120), (0, 0, 0), -1)
    cv2.putText(frame, "IRONMAN SYSTEM ACTIVE", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
    cv2.putText(frame, f"IA: {respuesta_ia}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    cv2.putText(frame, f"Comando: {orden_ia}", (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 255), 1)

# Iniciar hilo de procesamiento IA
threading.Thread(target=procesar_comandos, daemon=True).start()

# Abrir cámara
cap = cv2.VideoCapture(0)

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    result_face = face_mesh.process(rgb)
    result_hands = hands.process(rgb)

    if result_face.multi_face_landmarks:
        for face_landmarks in result_face.multi_face_landmarks:
            mp_drawing.draw_landmarks(
                frame, face_landmarks, mp_face.FACEMESH_TESSELATION,
                mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=1, circle_radius=1),
                mp_drawing.DrawingSpec(color=(0, 0, 255), thickness=1)
            )

            if modo_seguridad:
                ojo_izq = face_landmarks.landmark[159]
                ojo_der = face_landmarks.landmark[386]
                x1, y1 = int(ojo_izq.x * frame.shape[1]), int(ojo_izq.y * frame.shape[0])
                x2, y2 = int(ojo_der.x * frame.shape[1]), int(ojo_der.y * frame.shape[0])
                cv2.rectangle(frame, (x1 - 5, y1 - 5), (x2 + 5, y2 + 5), (255, 0, 0), 2)
                cv2.putText(frame, "Escaneando Pupila...", (x1, y1 - 10), cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1)

    if result_hands.multi_hand_landmarks:
        for hand_landmarks in result_hands.multi_hand_landmarks:
            mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            dedos = [hand_landmarks.landmark[i].y for i in [8, 12, 16, 20]]
            palma = hand_landmarks.landmark[0].y
            dedos_arriba = sum([1 for y in dedos if y < palma])

            if dedos_arriba == 2:
                orden_ia = "Modo IronMan ACTIVADO"
                modo_ironman = True
            elif dedos_arriba == 3:
                orden_ia = "Modo Seguridad ACTIVADO"
                modo_seguridad = True
            elif dedos_arriba == 0:
                orden_ia = "RESET"
                modo_ironman = False
                modo_seguridad = False
                respuesta_ia = ""

    if modo_ironman:
        overlay = np.zeros_like(frame)
        cv2.circle(overlay, (frame.shape[1]//2, frame.shape[0]//2), 150, (0, 100, 255), 4)
        cv2.line(overlay, (0, frame.shape[0]//2), (frame.shape[1], frame.shape[0]//2), (255, 0, 0), 1)
        frame = cv2.addWeighted(frame, 1, overlay, 0.4, 0)

    dibujar_interfaz(frame)
    cv2.imshow("IRONMAN AI SYSTEM", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        # Enviar señal para cerrar hilo IA y salir
        comandos_ia.put(None)
        break
    elif key == ord("i"):
        texto = input("Escribe orden para la IA: ")
        comandos_ia.put(texto)

cap.release()
cv2.destroyAllWindows()
