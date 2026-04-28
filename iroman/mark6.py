import cv2
import tkinter as tk
from tkinter import scrolledtext
import pyttsx3
import threading
import pyautogui
from fer import FER
import time

# -------- Configuración de voz --------
engine = pyttsx3.init()
def speak(text):
    engine.say(text)
    engine.runAndWait()

# -------- Estados del sistema --------
modo_ironman = False
modo_seguridad = False
orden_ia = ""
respuesta_ia = ""

# -------- Interfaz gráfica principal --------
ventana = tk.Tk()
ventana.title("IronMan Vision 3000 UltraPlusPlus")
ventana.geometry("800x600")
ventana.config(bg="black")

titulo = tk.Label(ventana, text="IronMan Vision 3000", font=("Arial", 24, "bold"), fg="red", bg="black")
titulo.pack(pady=10)

# Zona de cámara
lienzo = tk.Label(ventana)
lienzo.pack()

# Zona de texto de IA
output_text = scrolledtext.ScrolledText(ventana, wrap=tk.WORD, width=70, height=10, font=("Courier", 10), bg="black", fg="lime")
output_text.pack(pady=10)

# -------- Cámara + análisis de emociones --------
detector_emociones = FER()
captura = cv2.VideoCapture(0)

def procesar_camara():
    global modo_seguridad, modo_ironman

    while True:
        ret, frame = captura.read()
        if not ret:
            break

        # Detectar emociones
        emociones = detector_emociones.detect_emotions(frame)
        for emocion in emociones:
            x, y, w, h = emocion["box"]
            cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 0, 0), 2)
            emocion_texto = max(emocion["emotions"], key=emocion["emotions"].get)
            cv2.putText(frame, emocion_texto, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        # Si modo Ironman, añadir HUD visual
        if modo_ironman:
            cv2.putText(frame, "MODO COMBATE ACTIVADO", (10, 50), cv2.FONT_HERSHEY_DUPLEX, 1, (0, 0, 255), 2)

        if modo_seguridad:
            cv2.putText(frame, "SEGURIDAD ACTIVADA", (10, 100), cv2.FONT_HERSHEY_DUPLEX, 1, (0, 255, 255), 2)

        # Mostrar en Tkinter
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        imagen = cv2.resize(frame_rgb, (640, 480))
        img = cv2.cvtColor(imagen, cv2.COLOR_RGB2BGR)
        img = cv2.flip(img, 1)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        foto = cv2.cvtColor(img, cv2.COLOR_RGB2RGBA)
        img_tk = tk.PhotoImage(master=lienzo, data=cv2.imencode('.png', foto)[1].tobytes())
        lienzo.imgtk = img_tk
        lienzo.configure(image=img_tk)

        ventana.update()

threading.Thread(target=procesar_camara, daemon=True).start()

# -------- Funciones de IA --------
def activar_modo_ironman():
    global modo_ironman
    modo_ironman = not modo_ironman
    estado = "activado" if modo_ironman else "desactivado"
    speak(f"Modo Ironman {estado}")
    output_text.insert(tk.END, f"> Modo Ironman {estado}\n")

def activar_modo_seguridad():
    global modo_seguridad
    modo_seguridad = not modo_seguridad
    estado = "activado" if modo_seguridad else "desactivado"
    speak(f"Modo Seguridad {estado}")
    output_text.insert(tk.END, f"> Modo Seguridad {estado}\n")

def ejecutar_orden():
    global orden_ia
    orden_ia = entrada_orden.get()
    output_text.insert(tk.END, f"> Orden: {orden_ia}\n")

    if "pantalla" in orden_ia.lower():
        speak("Tomando captura de pantalla")
        screenshot = pyautogui.screenshot()
        screenshot.save("captura_ironman.png")
        output_text.insert(tk.END, "✓ Captura guardada como 'captura_ironman.png'\n")

    elif "hora" in orden_ia.lower():
        hora_actual = time.strftime("%H:%M:%S")
        speak(f"La hora es {hora_actual}")
        output_text.insert(tk.END, f"✓ Hora actual: {hora_actual}\n")

    elif "emocion" in orden_ia.lower():
        speak("Analizando emoción")
        output_text.insert(tk.END, "✓ Análisis de emoción activado\n")

    else:
        speak("Orden no reconocida")
        output_text.insert(tk.END, "✗ Orden no reconocida\n")

# -------- Controles de botones --------
boton_ironman = tk.Button(ventana, text="Activar Modo Ironman", font=("Arial", 12), bg="red", fg="white", command=activar_modo_ironman)
boton_ironman.pack(pady=5)

boton_seguridad = tk.Button(ventana, text="Modo Seguridad", font=("Arial", 12), bg="blue", fg="white", command=activar_modo_seguridad)
boton_seguridad.pack(pady=5)

entrada_orden = tk.Entry(ventana, font=("Arial", 12), width=40)
entrada_orden.pack(pady=5)

boton_orden = tk.Button(ventana, text="Ejecutar Orden", font=("Arial", 12), bg="green", fg="white", command=ejecutar_orden)
boton_orden.pack(pady=5)

# -------- Iniciar la interfaz --------
speak("IronMan Vision 3000 activado")
ventana.mainloop()
captura.release()
cv2.destroyAllWindows()
