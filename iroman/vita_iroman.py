import cv2
import numpy as np
import tkinter as tk
from tkinter import ttk, scrolledtext
from PIL import Image, ImageTk
import mediapipe as mp
import os
from datetime import datetime
import threading
import math

# Crear carpeta capturas si no existe
os.makedirs("capturas", exist_ok=True)
log_file = "registro_log.txt"

def registrar_log(texto):
    linea = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {texto}"
    with open(log_file, "a") as f:
        f.write(linea + "\n")
    return linea

class VitaIronMan:
    def __init__(self, root):
        self.root = root
        self.root.title("Vita IronMan HUD - Sistema Visual Médico")
        self.root.geometry("1100x700")
        self.root.configure(bg="#101214")

        self.photo_counter = 0
        self.running = True
        self.actual_frame = None
        self.frame_lock = threading.Lock()

        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            self.log(registrar_log("Error: No se pudo acceder a la cámara."))
            return

        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if self.face_cascade.empty():
            self.log(registrar_log("Error: No se pudo cargar el clasificador de rostro."))
            return

        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.75,
            min_tracking_confidence=0.75
        )
        self.mp_draw = mp.solutions.drawing_utils

        self.crear_widgets()

        self.circle_pos = np.array([550, 350], dtype=np.float32)
        self.velocity = np.zeros(2, dtype=np.float32)
        self.alpha = 0.3

        threading.Thread(target=self.video_loop, daemon=True).start()
        self.update_gui()

        self.log(registrar_log("Sistema iniciado. Cámara activa."))

    def log(self, texto):
        self.log_area.configure(state='normal')
        self.log_area.insert(tk.END, texto + "\n")
        self.log_area.see(tk.END)
        self.log_area.configure(state='disabled')

    def crear_widgets(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure('TButton', font=('Segoe UI', 12, 'bold'), foreground='#ff6a00', background='#1b1e21')
        style.map('TButton', background=[('active', '#ff4c00')])
        style.configure('Header.TLabel', font=('Segoe UI', 18, 'bold'), foreground='#ff4c00', background='#101214')

        self.mainframe = ttk.Frame(self.root, padding=10, style='TFrame')
        self.mainframe.pack(fill=tk.BOTH, expand=True)

        self.video_panel = ttk.Label(self.mainframe)
        self.video_panel.grid(row=0, column=0, sticky='nw')

        self.controls = ttk.Frame(self.mainframe, width=320)
        self.controls.grid(row=0, column=1, sticky='n')

        ttk.Label(self.controls, text="Controles", style='Header.TLabel').pack(pady=(0, 10))
        ttk.Button(self.controls, text="Tomar Foto", command=self.tomar_foto).pack(fill=tk.X, pady=8)
        ttk.Button(self.controls, text="Salir", command=self.salir).pack(fill=tk.X, pady=8)

        ttk.Label(self.controls, text="Registro de eventos", style='Header.TLabel').pack(pady=(30, 8))
        self.log_area = scrolledtext.ScrolledText(self.controls, width=45, height=20, font=('Consolas', 10), state='disabled', background='#1b1e21', foreground='#ff6a00')
        self.log_area.pack()

        self.status = ttk.Label(self.root, text="Sistema listo.", anchor='w', background='#101214', foreground='#ff6a00', font=('Segoe UI', 11, 'italic'))
        self.status.pack(fill=tk.X, side=tk.BOTTOM)

    def tomar_foto(self):
        with self.frame_lock:
            if self.actual_frame is not None:
                nombre = f"capturas/foto_{self.photo_counter}.png"
                cv2.imwrite(nombre, self.actual_frame)
                self.photo_counter += 1
                msg = registrar_log(f"Foto tomada: {nombre}")
                self.log(msg)
                self.status.config(text="Foto capturada")

    def salir(self):
        self.running = False
        self.cap.release()
        self.root.destroy()
        self.log(registrar_log("Sistema cerrado."))

    def detectar_pupila(self, gray, face):
        x, y, w, h = face
        roi = gray[y:y + h // 2, x:x + w]
        _, thresh = cv2.threshold(roi, 30, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            cnt = max(contours, key=cv2.contourArea)
            (cx, cy), radius = cv2.minEnclosingCircle(cnt)
            if radius > 1:
                return int(cx + x), int(cy + y)
        return None

    def dibujar_circulo_hud(self, img, center):
        cx, cy = center
        colores = [(255, 69, 0), (255, 140, 0), (255, 215, 0)]
        for i, color in enumerate(colores, start=1):
            cv2.circle(img, (cx, cy), 20 + i*5, color, 2)
        line_length = 15
        thickness = 2
        color = (255, 140, 0)
        cv2.line(img, (cx - 30, cy), (cx - 30 + line_length, cy), color, thickness)
        cv2.line(img, (cx + 30, cy), (cx + 30 - line_length, cy), color, thickness)
        cv2.line(img, (cx, cy - 30), (cx, cy - 30 + line_length), color, thickness)
        cv2.line(img, (cx, cy + 30), (cx, cy + 30 - line_length), color, thickness)
        pts = [
            np.array([[cx - 30, cy - 10], [cx - 30, cy + 10], [cx - 20, cy]], np.int32),
            np.array([[cx + 30, cy - 10], [cx + 30, cy + 10], [cx + 20, cy]], np.int32),
            np.array([[cx - 10, cy - 30], [cx + 10, cy - 30], [cx, cy - 20]], np.int32),
            np.array([[cx - 10, cy + 30], [cx + 10, cy + 30], [cx, cy + 20]], np.int32),
        ]
        for pt in pts:
            cv2.polylines(img, [pt], True, color, thickness)

    def video_loop(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                continue
            frame = cv2.flip(frame, 1)
            draw = frame.copy()
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
            for (x, y, w, h) in faces:
                cv2.rectangle(draw, (x, y), (x + w, y + h), (255, 140, 0), 2)
                pupila = self.detectar_pupila(gray, (x, y, w, h))
                if pupila:
                    cv2.circle(draw, pupila, 5, (0, 255, 255), -1)

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(frame_rgb)

            dedos_abiertos = 0
            hand_center = None

            if results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    self.mp_draw.draw_landmarks(draw, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)

                    landmarks = hand_landmarks.landmark
                    tips_ids = [4, 8, 12, 16, 20]

                    dedos_abiertos = 0
                    if landmarks[tips_ids[0]].x < landmarks[tips_ids[0] - 1].x:
                        dedos_abiertos += 1
                    for tip_id in tips_ids[1:]:
                        if landmarks[tip_id].y < landmarks[tip_id - 2].y:
                            dedos_abiertos += 1

                    h, w, _ = frame.shape
                    cx = int(landmarks[9].x * w)
                    cy = int(landmarks[9].y * h)
                    hand_center = (cx, cy)

                    cv2.putText(draw, f"Dedos: {dedos_abiertos}", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 140, 0), 3)

            if hand_center:
                dest = np.array(hand_center, dtype=np.float32)
                self.velocity += (dest - self.circle_pos) * self.alpha
                self.circle_pos += self.velocity
                self.velocity *= 0.85

            cx, cy = self.circle_pos.astype(int)
            self.dibujar_circulo_hud(draw, (cx, cy))

            with self.frame_lock:
                self.actual_frame = draw.copy()

    def update_gui(self):
        with self.frame_lock:
            frame = self.actual_frame.copy() if self.actual_frame is not None else None
        if frame is not None:
            img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            imgtk = ImageTk.PhotoImage(image=img)
            self.video_panel.imgtk = imgtk
            self.video_panel.configure(image=imgtk)
        if self.running:
            self.root.after(15, self.update_gui)

if __name__ == "__main__":
    root = tk.Tk()
    app = VitaIronMan(root)
    root.mainloop()
