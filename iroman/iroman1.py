import cv2
import mediapipe as mp
import numpy as np
import tkinter as tk
from PIL import Image, ImageTk
import threading
import time

class IronManDetectorApp:
    def __init__(self, window, window_title):
        self.window = window
        self.window.title(window_title)
        self.window.geometry("960x720")
        self.window.configure(bg="#121212")  # fondo oscuro estilo Iron Man

        # Mediapipe inicial
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(static_image_mode=False,
                                         max_num_hands=5,
                                         min_detection_confidence=0.6,
                                         min_tracking_confidence=0.5)
        self.mp_face_detection = mp.solutions.face_detection
        self.face_detection = self.mp_face_detection.FaceDetection(min_detection_confidence=0.6)

        self.mp_drawing = mp.solutions.drawing_utils

        # Captura de video
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        # Canvas para video
        self.canvas = tk.Canvas(window, width=960, height=720, bg="#121212", highlightthickness=0)
        self.canvas.pack()

        self.photo = None
        self.running = True

        # Estilo Iron Man: colores y aura
        self.color_hand = (0, 200, 255)  # cian / azul neón
        self.color_face = (255, 70, 0)   # rojo anaranjado

        # Start video thread
        self.thread = threading.Thread(target=self.video_loop, daemon=True)
        self.thread.start()

        # Actualizar GUI
        self.update_gui()
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)

    def video_loop(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                continue

            frame = cv2.flip(frame, 1)  # espejo horizontal
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Detección de manos
            results_hands = self.hands.process(rgb_frame)

            # Detección de rostros
            results_faces = self.face_detection.process(rgb_frame)

            # Dibujo manos
            if results_hands.multi_hand_landmarks:
                for hand_landmarks in results_hands.multi_hand_landmarks:
                    self.mp_drawing.draw_landmarks(
                        frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS,
                        mp.solutions.drawing_styles.get_default_hand_landmarks_style(),
                        mp.solutions.drawing_styles.get_default_hand_connections_style())

                    # Aura/neón alrededor de la mano
                    h, w, _ = frame.shape
                    cx = int(hand_landmarks.landmark[9].x * w)
                    cy = int(hand_landmarks.landmark[9].y * h)
                    cv2.circle(frame, (cx, cy), 40, self.color_hand, thickness=6, lineType=cv2.LINE_AA)

            # Dibujo rostros
            if results_faces.detections:
                for detection in results_faces.detections:
                    bboxC = detection.location_data.relative_bounding_box
                    ih, iw, _ = frame.shape
                    x1 = int(bboxC.xmin * iw)
                    y1 = int(bboxC.ymin * ih)
                    w_box = int(bboxC.width * iw)
                    h_box = int(bboxC.height * ih)

                    # Caja roja estilo Iron Man
                    cv2.rectangle(frame, (x1, y1), (x1 + w_box, y1 + h_box), self.color_face, 3)

                    # Aura/neón rojo
                    cx = x1 + w_box // 2
                    cy = y1 + h_box // 2
                    cv2.circle(frame, (cx, cy), max(w_box, h_box)//2 + 15, self.color_face, thickness=8, lineType=cv2.LINE_AA)

            # Guardamos el frame para mostrar en GUI
            self.frame = frame

            time.sleep(0.015)  # 66 FPS máximo

    def update_gui(self):
        if hasattr(self, "frame"):
            img = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(img)
            self.photo = ImageTk.PhotoImage(image=img)
            self.canvas.create_image(0, 0, image=self.photo, anchor=tk.NW)
        if self.running:
            self.window.after(15, self.update_gui)

    def on_closing(self):
        self.running = False
        self.cap.release()
        self.window.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = IronManDetectorApp(root, "Detector Ultra Fluido Iron Man")
    root.mainloop()
