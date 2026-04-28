import tkinter as tk
from tkinter import scrolledtext
import time
import threading
import random
import pyttsx3
import sympy as sp  # Para el cálculo simbólico

# Voz
voz = pyttsx3.init()
voz.setProperty('rate', 160)

# Capas de simulación
CAPAS = [
    "Conectando ideas...",
    "Recopilando información...",
    "Procesando emociones...",
    "Sintetizando respuesta...",
    "Listo para responder..."
]

# Memoria básica de contexto
memoria = []

# Respuestas mejoradas, estilo conciso
def generar_respuesta_libre(pregunta):
    pregunta = pregunta.lower().strip()

    # Saludos y despedidas
    saludos = ["hola", "buenas", "hey"]
    despedidas = ["adiós", "bye", "chao"]
    agradecimientos = ["gracias", "gracias!"]
    emociones = ["estoy triste", "me siento mal", "estoy feliz"]

    if any(p in pregunta for p in saludos):
        return "¡Hola! ¿En qué puedo ayudarte?"
    if any(p in pregunta for p in despedidas):
        return "Adiós, cuídate."
    if any(p in pregunta for p in agradecimientos):
        return "De nada."
    if any(p in pregunta for p in emociones):
        return "Lo siento, estoy aquí para ayudarte."

    # Detectar cálculo
    if 'derivar' in pregunta or 'diferencial' in pregunta:
        return resolver_calculo_diferencial(pregunta)
    if 'integrar' in pregunta or 'integral' in pregunta:
        return resolver_integral(pregunta)
    if 'física' in pregunta:
        return resolver_fisica(pregunta)

    # Respuesta general
    return "Eso es interesante. ¿Te gustaría saber más?"

# Resolver cálculo diferencial
def resolver_calculo_diferencial(pregunta):
    try:
        x = sp.symbols('x')
        expr = sp.sympify(pregunta.replace('derivar', '').replace('diferencial', '').strip())
        derivada = sp.diff(expr, x)
        return f"Derivada: {derivada}"
    except:
        return "No entendí el cálculo. ¿Puedes reformularlo?"

# Resolver integrales
def resolver_integral(pregunta):
    try:
        x = sp.symbols('x')
        expr = sp.sympify(pregunta.replace('integrar', '').replace('integral', '').strip())
        integral = sp.integrate(expr, x)
        return f"Integral: {integral}"
    except:
        return "No entendí la integral. Reformula la pregunta."

# Resolver preguntas de física
def resolver_fisica(pregunta):
    if "ley de gravitación" in pregunta:
        return "La ley de gravitación de Newton: F = G * (m1 * m2) / r²."
    if "segunda ley de newton" in pregunta:
        return "F = m * a, fuerza = masa por aceleración."
    if "energía cinética" in pregunta:
        return "E = 1/2 * m * v²."
    return "Esa es una buena pregunta. Reformúlala."

# Animación de red neuronal
def animar_neuronas(canvas):
    canvas.delete("all")
    capas = 4
    neuronas = []
    for i in range(capas):
        capa = []
        for j in range(4):
            x = 100 + i * 120
            y = 50 + j * 60
            nodo = canvas.create_oval(x-12, y-12, x+12, y+12, fill="#333", outline="#666", width=2)
            capa.append((nodo, x, y))
        neuronas.append(capa)

    for i in range(capas - 1):
        for a in neuronas[i]:
            for b in neuronas[i+1]:
                canvas.create_line(a[1], a[2], b[1], b[2], fill="#555")

    for capa in neuronas:
        for nodo, _, _ in capa:
            canvas.itemconfig(nodo, fill="#00ff88")
        canvas.update()
        time.sleep(0.3)
        for nodo, _, _ in capa:
            canvas.itemconfig(nodo, fill="#333")

# Proceso de pensamiento
def pensar(pregunta, mostrar, responder, canvas):
    mostrar.insert(tk.END, f"\n🤖 Procesando: \"{pregunta}\"\n")
    mostrar.see(tk.END)
    for capa in CAPAS:
        mostrar.insert(tk.END, f"🧩 {capa}\n")
        mostrar.see(tk.END)
        animar_neuronas(canvas)
    respuesta = generar_respuesta_libre(pregunta)
    guardar_memoria(pregunta, respuesta)  # Guardar pregunta y respuesta en memoria
    mostrar.insert(tk.END, f"\n🧠 Respuesta:\n{respuesta}\n")
    mostrar.insert(tk.END, "-"*70 + "\n")
    mostrar.see(tk.END)
    voz.say(respuesta)
    voz.runAndWait()
    responder.config(state=tk.NORMAL)

# Guardar memoria
def guardar_memoria(pregunta, respuesta):
    memoria.append(f"Preguntaste: {pregunta}")
    memoria.append(f"Respuesta: {respuesta}")
    if len(memoria) > 10:  # Limitar a 10 interacciones
        memoria.pop(0)

# Enviar
def enviar(entry, mostrar, responder, canvas):
    pregunta = entry.get().strip()
    if not pregunta:
        return
    responder.config(state=tk.DISABLED)
    entry.delete(0, tk.END)
    mostrar.insert(tk.END, f"\n👤 Tú:\n{pregunta}\n")
    mostrar.see(tk.END)
    threading.Thread(target=pensar, args=(pregunta, mostrar, responder, canvas)).start()

# GUI
def interfaz():
    ventana = tk.Tk()
    ventana.title("🧠 IA Pensante Estilo ChatGPT")
    ventana.geometry("780x670")
    ventana.configure(bg="#1e1e2e")

    tk.Label(ventana, text="IA Pensante Estilo ChatGPT", font=("Helvetica", 20, "bold"),
             fg="#00ffcc", bg="#1e1e2e").pack(pady=10)

    canvas = tk.Canvas(ventana, width=720, height=260, bg="#101018", highlightthickness=0)
    canvas.pack(pady=5)

    mostrar = scrolledtext.ScrolledText(ventana, wrap=tk.WORD, width=90, height=13,
                                        font=("Courier", 11), bg="#262626", fg="#e6e6e6", insertbackground="white")
    mostrar.pack(padx=10, pady=10)

    marco = tk.Frame(ventana, bg="#1e1e2e")
    marco.pack(pady=5)

    entry = tk.Entry(marco, width=50, font=("Arial", 12))
    entry.grid(row=0, column=0, padx=6)

    boton = tk.Button(marco, text="Preguntar 🧠", font=("Arial", 12, "bold"), bg="#00ccff", fg="black",
                      command=lambda: enviar(entry, mostrar, boton, canvas))
    boton.grid(row=0, column=1, padx=6)

    entry.bind("<Return>", lambda e: enviar(entry, mostrar, boton, canvas))

    ventana.mainloop()

# Ejecutar
if __name__ == "__main__":
    interfaz()
