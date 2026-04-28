import tkinter as tk
import random

# Símbolos de la máquina tragamonedas
simbolos = ["🍋", "🍒", "🍇", "⭐", "💎", "🔔"]

# Crear ventana principal
ventana = tk.Tk()
ventana.title("🎰 Tragamonedas de la Suerte")
ventana.geometry("400x300")
ventana.resizable(False, False)
ventana.configure(bg="#222")

# Variables para los símbolos
slots = [tk.StringVar(value="❔") for _ in range(3)]
mensaje = tk.StringVar(value="¡Presiona GIRAR!")

# Función para girar la máquina
def girar():
    mensaje.set("Girando...")
    ventana.update()

    for _ in range(10):
        valores = random.choices(simbolos, k=3)
        for i in range(3):
            slots[i].set(valores[i])
        ventana.update()
        ventana.after(100)

    # Evaluar resultado final
    a, b, c = [s.get() for s in slots]
    if a == b == c:
        mensaje.set("🏆 ¡JACKPOT! ¡Increíble!")
    elif a == b or b == c or a == c:
        mensaje.set("✨ ¡Buena suerte!")
    else:
        mensaje.set("🥲 ¡Inténtalo de nuevo!")

# Widgets de la interfaz
tk.Label(ventana, text="🎰 TRAGAMONEDAS 🎰", font=("Arial", 18), fg="white", bg="#222").pack(pady=10)

frame_slots = tk.Frame(ventana, bg="#222")
for var in slots:
    tk.Label(frame_slots, textvariable=var, font=("Arial", 40), bg="#000", fg="white", width=2).pack(side="left", padx=10)
frame_slots.pack()

tk.Label(ventana, textvariable=mensaje, font=("Arial", 14), fg="white", bg="#222").pack(pady=10)
tk.Button(ventana, text="🎲 GIRAR", font=("Arial", 16), command=girar, bg="green", fg="white").pack(pady=10)

# Ejecutar la app
ventana.mainloop()
