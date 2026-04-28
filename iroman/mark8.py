import cv2
import mediapipe as mp
import numpy as np
import tkinter as tk
from tkinter import scrolledtext
import pyttsx3
import threading
import pyautogui
import requests
import wikipedia
from fer import FER
import time

# --- Voz ---
engine = pyttsx3.init()
def speak(text):
    engine.say(text)
    engine.runAndWait()

# --- Ventana principal ---
root = tk.Tk()
root.title("IRONMAN - AI SYSTEM")
root.geometry("1000x700")
root.configure(bg="black")

# --- Área texto salida con scroll ---
output = scrolledtext.ScrolledText(root, bg="black", fg="cyan", font=("Courier", 14), state="disabled", wrap="word")
output.pack(fill="both", expand=True, padx=5, pady=5)

def insert_text(text):
    output.config(state="normal")
    output.insert("end", text + "\n")
    output.see("end")
    output.config(state="disabled")

# --- Entrada y botón para comandos IA ---
frame_entry = tk.Frame(root, bg="black")
frame_entry.pack(fill="x", padx=5, pady=5)

entry = tk.Entry(frame_entry, bg="gray20", fg="white", font=("Courier", 14))
entry.pack(side="left", fill="x", expand=True, padx=(0,5))

def handle_ai(text):
    text = text.lower()
    if "luces" in text:
        insert_text("💡 Encendiendo luces virtuales...")
        speak("Encendiendo luces")
    elif "exploración" in text:
        insert_text("🛰️ Activando modo exploración")
        speak("Activando modo exploración")
    elif "combate" in text:
        insert_text("⚔️ Activando modo combate")
        speak("Activando modo combate")
    elif "emergencia" in text:
        insert_text("🚨 Activando modo emergencia")
        speak("Activando modo emergencia")
    elif "mostrar cámara" in text:
        show_camera()
    elif "ocultar cámara" in text:
        hide_camera()
    elif "activar control gestos" in text:
        activate_gesture_control(True)
    elif "desactivar control gestos" in text:
        activate_gesture_control(False)
    else:
        insert_text("🔍 Buscando en Wikipedia...")
        try:
            wikipedia.set_lang("es")
            summary = wikipedia.summary(text, sentences=2)
            insert_text(summary)
            speak(summary[:200])
        except Exception:
            insert_text("🌐 No encontré información sobre eso.")
            speak("No pude obtener información en este momento.")

def on_send():
    cmd = entry.get()
    if cmd.strip() == "":
        return
    insert_text("📥 " + cmd)
    entry.delete(0, tk.END)
    handle_ai(cmd)

btn_send = tk.Button(frame_entry, text="Enviar IA", bg="gray30", fg="white", font=("Courier", 12), command=on_send)
btn_send.pack(side="right")

entry.bind("<Return>", lambda event: on_send())

# --- Botones comandos fijos ---
frame_buttons = tk.Frame(root, bg="black")
frame_buttons.pack(fill="x", padx=5, pady=5)

def btn_action(text):
    insert_text(f"📥 {text}")
    handle_ai(text)

btn_luces = tk.Button(frame_buttons, text="Encender luces", bg="gray20", fg="lime", font=("Courier", 12), command=lambda: btn_action("luces"))
btn_luces.pack(side="left", padx=3)

btn_exploracion = tk.Button(frame_buttons, text="Modo exploración", bg="gray20", fg="cyan", font=("Courier", 12), command=lambda: btn_action("exploración"))
btn_exploracion.pack(side="left", padx=3)

btn_combate = tk.Button(frame_buttons, text="Modo combate", bg="gray20", fg="red", font=("Courier", 12), command=lambda: btn_action("combate"))
btn_combate.pack(side="left", padx=3)

btn_emergencia = tk.Button(frame_buttons, text="Modo emergencia", bg="gray20", fg="orange", font=("Courier", 12), command=lambda: btn_action("emergencia"))
btn_emergencia.pack(side="left", padx=3)

btn_mostrar_cam = tk.Button(frame_buttons, text="Mostrar cámara", bg="gray20", fg="white", font=("Courier", 12), command=lambda: btn_action("mostrar cámara"))
btn_mostrar_cam.pack(side="left", padx=3)

btn_ocultar_cam = tk.Button(frame_buttons, text="Ocultar cámara", bg="gray20", fg="white", font=("Courier", 12), command=lambda: btn_action("ocultar cámara"))
btn_ocultar_cam.pack(side="left", padx=3)

btn_activar_gestos = tk.Button(frame_buttons, text="Activar control gestos", bg="gray20", fg="yellow", font=("Courier", 12), command=lambda: btn_action("activar control gestos"))
btn_activar_gestos.pack(side="left", padx=3)

btn_desactivar_gestos = tk.Button(frame_buttons, text="Desactivar control gestos", bg="gray20", fg="yellow", font=("Courier", 12), command=lambda: btn_action("desactivar control gestos"))
btn_desactivar_gestos.pack(side="left", padx=3)

# --- Control gestual ---
control_gestos_activado = False
def activate_gesture_control(activate):
    global control_gestos_activado
    control_gestos_activado = activate
    estado = "Activado" if control_gestos_activado else "Desactivado"
    insert_text(f"🎮 Control de gestos {estado}")

# --- Variables cámara ---
camera_visible = True
cap = None

def show_camera():
    global camera_visible
    camera_visible = True
    insert_text("📷 Cámara visible")

def hide_camera():
    global camera_visible
    camera_visible = False
    insert_text("📷 Cámara oculta")

# --- Emociones ---
emotion_detector = FER(mtcnn=True)

# --- Mediapipe manos ---
mpHands = mp.solutions.hands
hands = mpHands.Hands(max_num_hands=2)
mpDraw = mp.solutions.drawing_utils

# --- Cascade para rostros ---
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

# --- Procesar gestos ---
def process_gestures(img, handLms):
    if not control_gestos_activado:
        return
    h, w, _ = img.shape
    for hand in handLms.multi_hand_landmarks:
        lmList = []
        for id, lm in enumerate(hand.landmark):
            cx, cy = int(lm.x * w), int(lm.y * h)
            lmList.append((cx, cy))
        if lmList:
            index_finger_tip = lmList[8]
            index_finger_pip = lmList[6]
            x, y = index_finger_tip

            global prev_x, prev_y
            try:
                prev_x, prev_y
            except NameError:
                prev_x, prev_y = x, y

            smooth_factor = 0.3
            cur_x = int(prev_x + (x - prev_x) * smooth_factor)
            cur_y = int(prev_y + (y - prev_y) * smooth_factor)
            prev_x, prev_y = cur_x, cur_y

            pyautogui.moveTo(cur_x, cur_y)

            # Click dedo índice abajo
            if index_finger_tip[1] > index_finger_pip[1]:
                pyautogui.click()

            # Scroll con dedos medio y anular
            if len(lmList) > 16:
                dedo_medio_tip = lmList[12]
                dedo_anular_tip = lmList[16]
                if dedo_medio_tip[1] < dedo_anular_tip[1]:
                    pyautogui.scroll(20)
                elif dedo_medio_tip[1] > dedo_anular_tip[1]:
                    pyautogui.scroll(-20)

# --- Cámara y detección ---
def start_camera():
    global cap
    cap = cv2.VideoCapture(0)
    while True:
        if not camera_visible:
            time.sleep(0.2)
            continue

        ret, img = cap.read()
        if not ret:
            break

        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = hands.process(imgRGB)

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        for (x, y, w, h) in faces:
            cv2.rectangle(img, (x, y), (x+w, y+h), (0, 255, 255), 2)
            face_roi = img[y:y+h, x:x+w]
            result = emotion_detector.detect_emotions(face_roi)
            if result:
                dominant_emotion = max(result[0]["emotions"], key=result[0]["emotions"].get)
                cv2.putText(img, dominant_emotion, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)

        if results.multi_hand_landmarks:
            process_gestures(img, results)
            for handLms in results.multi_hand_landmarks:
                mpDraw.draw_landmarks(img, handLms, mpHands.HAND_CONNECTIONS)

        cv2.imshow("IRONMAN VISION", img)

        if cv2.waitKey(1) & 0xFF == 27:  # ESC para salir cámara
            break

    cap.release()
    cv2.destroyAllWindows()

# --- Hilo para cámara ---
threading.Thread(target=start_camera, daemon=True).start()

insert_text("🧠 Ironman AI Iniciada. Esperando comandos...")
speak("Sistema Ironman activado")

root.mainloop()
