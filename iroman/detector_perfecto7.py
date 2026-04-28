import cv2
import numpy as np
import tkinter as tk
from tkinter import ttk, scrolledtext
from PIL import Image, ImageTk
import os
from datetime import datetime
import threading
import time

photo_counter = 0
log_file = "registro_log.txt"
os.makedirs("capturas", exist_ok=True)
log_text = []

def registrar_log(texto):
    linea = f"{datetime.now().strftime('%H:%M:%S')} - {texto}"
    log_text.append(linea)
    with open(log_file, "a") as f:
        f.write(linea + "\n")

def take_photo(frame):
    global photo_counter
    nombre = f"capturas/foto_{photo_counter}.jpg"
    cv2.imwrite(nombre, frame)
    registrar_log(f"Foto tomada: {nombre}")
    photo_counter += 1

def detectar_pupila(gray, face):
    x, y, w, h = face
    roi_eye = gray[y:y + h // 2, x:x + w]
    _, thresh = cv2.threshold(roi_eye, 30, 255, cv2.THRESH_BINARY_INV)
    contours, _ = cv2.findContours(thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        cnt = max(contours, key=cv2.contourArea)
        (cx, cy), radius = cv2.minEnclosingCircle(cnt)
        if radius > 1:
            return int(cx + x), int(cy + y)
    return None

def contar_dedos(thresh, contour):
    hull = cv2.convexHull(contour, returnPoints=False)
    if hull is None or len(hull) < 3:
        return 0
    defects = cv2.convexityDefects(contour, hull)
    if defects is None:
        return 0
    count = 0
    for i in range(defects.shape[0]):
        s, e, f, d = defects[i, 0]
        start = tuple(contour[s][0])
        end = tuple(contour[e][0])
        far = tuple(contour[f][0])
        a = np.linalg.norm(np.array(end) - np.array(start))
        b = np.linalg.norm(np.array(far) - np.array(start))
        c = np.linalg.norm(np.array(end) - np.array(far))
        angle = np.arccos((b**2 + c**2 - a**2) / (2*b*c))
        if angle <= np.pi / 2 and d > 10000:
            count += 1
    return count + 1

class DetectorApp:
    def __init__(self, master):
        self.master = master
        master.title("Detector Avanzado")

        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', font=('Segoe UI', 12), padding=6)
        style.configure('TLabel', font=('Segoe UI', 12))
        style.configure('Header.TLabel', font=('Segoe UI', 14, 'bold'))

        self.mainframe = ttk.Frame(master, padding=10)
        self.mainframe.pack(fill=tk.BOTH, expand=True)

        self.video_panel = ttk.Frame(self.mainframe)
        self.video_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.label = ttk.Label(self.video_panel)
        self.label.pack()

        self.side_panel = ttk.Frame(self.mainframe, width=300)
        self.side_panel.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Label(self.side_panel, text="Controles", style='Header.TLabel').pack(pady=(0,10))
        self.btn_foto = ttk.Button(self.side_panel, text="Tomar Foto", command=self.btn_tomar_foto)
        self.btn_foto.pack(fill=tk.X, pady=5)

        self.btn_salir = ttk.Button(self.side_panel, text="Salir", command=self.salir)
        self.btn_salir.pack(fill=tk.X, pady=5)

        ttk.Label(self.side_panel, text="Registro de eventos", style='Header.TLabel').pack(pady=(20,10))
        self.log_area = scrolledtext.ScrolledText(self.side_panel, width=40, height=15, font=('Consolas', 10), state='disabled')
        self.log_area.pack()

        self.cap = cv2.VideoCapture(0)
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self.prev_frame = None

        self.circle_pos = np.array([320, 240], dtype=np.float32)
        self.velocity = np.array([0, 0], dtype=np.float32)
        self.alpha = 0.3

        self.actual_frame = None
        self.running = True

        self.frame_lock = threading.Lock()
        self.thread = threading.Thread(target=self.video_loop, daemon=True)
        self.thread.start()

        self.update_gui()

    def log(self, msg):
        registrar_log(msg)
        self.log_area.configure(state='normal')
        self.log_area.insert(tk.END, msg + "\n")
        self.log_area.see(tk.END)
        self.log_area.configure(state='disabled')

    def btn_tomar_foto(self):
        with self.frame_lock:
            if self.actual_frame is not None:
                take_photo(self.actual_frame)
                self.log("Foto tomada.")

    def salir(self):
        self.running = False
        self.cap.release()
        self.master.destroy()

    def video_loop(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.01)
                continue

            frame = cv2.flip(frame, 1)
            draw_frame = frame.copy()
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
            for face in faces:
                x, y, w, h = face
                cv2.rectangle(draw_frame, (x, y), (x + w, y + h), (0, 150, 255), 2)
                pupila = detectar_pupila(gray, face)
                if pupila:
                    cv2.circle(draw_frame, pupila, 5, (0, 0, 255), -1)

            blur = cv2.GaussianBlur(gray, (21, 21), 0)
            if self.prev_frame is None:
                self.prev_frame = blur
                with self.frame_lock:
                    self.actual_frame = draw_frame.copy()
                time.sleep(0.01)
                continue

            delta = cv2.absdiff(self.prev_frame, blur)
            thresh = cv2.threshold(delta, 25, 255, cv2.THRESH_BINARY)[1]
            thresh = cv2.dilate(thresh, None, iterations=2)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            hand_center = None
            max_contour = None
            max_area = 0

            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area < 3000:
                    continue
                if area > max_area:
                    max_area = area
                    max_contour = cnt

            if max_contour is not None:
                (x, y, w, h) = cv2.boundingRect(max_contour)
                hand_center = (x + w // 2, y + h // 2)
                cv2.rectangle(draw_frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

                dedos = contar_dedos(thresh, max_contour)
                cv2.putText(draw_frame, f"Dedos: {dedos}", (x, y - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

            if hand_center:
                destino = np.array(hand_center, dtype=np.float32)
                self.velocity += (destino - self.circle_pos) * self.alpha
                self.circle_pos += self.velocity
                self.velocity *= 0.85

            cx, cy = self.circle_pos.astype(int)
            cv2.circle(draw_frame, (cx, cy), 20, (0, 255, 255), -1)

            with self.frame_lock:
                self.actual_frame = draw_frame.copy()

            self.prev_frame = blur
            time.sleep(0.02)  # Controla FPS aprox 50

    def update_gui(self):
        with self.frame_lock:
            frame = self.actual_frame.copy() if self.actual_frame is not None else None
        if frame is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb)
            imgtk = ImageTk.PhotoImage(image=img)
            self.label.imgtk = imgtk
            self.label.configure(image=imgtk)
        if self.running:
            self.master.after(15, self.update_gui)

if __name__ == "__main__":
    registrar_log("Sistema iniciado.")
    root = tk.Tk()
    root.geometry("1000x600")
    app = DetectorApp(root)
    root.mainloop()
    registrar_log("Sistema cerrado.")
