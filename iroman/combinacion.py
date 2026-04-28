import tkinter as tk
from tkinter import ttk

# Diccionario de ingredientes para el laboratorio de pociones
ingredientes = {
    ("luz solar", "baba de rana"): "Invisibilidad",
    ("pelusa de unicornio", "agua de luna"): "Vuelo",
    ("escama de dragón", "tinta de calamar"): "Fuego mágico",
    ("jugo de tomate", "azúcar"): "¡Poción explosiva!",
    ("piedra", "aire"): "Nada... solo decepción.",
}

# === FUNCIONES ARTE ASCII ===
def animar_arte(lineas, index=0):
    if index < len(lineas):
        salida_arte.insert(tk.END, lineas[index] + "\n")
        salida_arte.after(100, animar_arte, lineas, index + 1)

def generar_arte():
    texto = entrada_arte.get().upper()
    estilo = estilo_var.get()
    salida_arte.delete("1.0", tk.END)

    if estilo == "Horizontal":
        animar_arte([" ".join(texto)])
    elif estilo == "Vertical":
        animar_arte(list(texto))
    elif estilo == "Espiral":
        animar_arte([" " * i + letra for i, letra in enumerate(texto)])
    else:
        salida_arte.insert(tk.END, "Selecciona un estilo.")

# === FUNCIONES POCIONES ===
def mezclar():
    resultado_pocion.config(text="🧪 Mezclando ingredientes...", fg="yellow")
    ventana.after(1500, mostrar_resultado)

def mostrar_resultado():
    ing1 = ingr1.get().lower()
    ing2 = ingr2.get().lower()
    clave = tuple(sorted((ing1, ing2)))
    resultado = ingredientes.get(clave, "¡Has creado una mezcla desconocida!")
    resultado_pocion.config(text=f"🔮 Resultado: {resultado}", fg="lime")

# === VENTANA PRINCIPAL ===
ventana = tk.Tk()
ventana.title("🧙‍♂️ Arte ASCII & Pociones Mágicas")
ventana.configure(bg="#1e1e1e")

style = ttk.Style()
style.theme_use("default")
style.configure("TNotebook", background="#1e1e1e", borderwidth=0)
style.configure("TNotebook.Tab", background="#333", foreground="white", font=("Consolas", 10), padding=8)
style.map("TNotebook.Tab", background=[("selected", "#444")])

notebook = ttk.Notebook(ventana)
notebook.pack(padx=10, pady=10, expand=True, fill="both")

# === PESTAÑA ARTE ASCII ===
frame_arte = tk.Frame(notebook, bg="#1e1e1e")
notebook.add(frame_arte, text="🎨 Arte ASCII")

tk.Label(frame_arte, text="Texto:", fg="white", bg="#1e1e1e", font=("Consolas", 12)).pack()
entrada_arte = tk.Entry(frame_arte, width=30, font=("Consolas", 12), bg="#333", fg="white", insertbackground="white")
entrada_arte.pack(pady=5)

estilo_var = tk.StringVar()
estilo_var.set("Horizontal")
menu = tk.OptionMenu(frame_arte, estilo_var, "Horizontal", "Vertical", "Espiral")
menu.config(bg="#333", fg="white", font=("Consolas", 10))
menu["menu"].config(bg="#333", fg="white")
menu.pack()

tk.Button(frame_arte, text="🎨 Generar Arte", command=generar_arte, font=("Consolas", 11),
          bg="#444", fg="white", activebackground="#666").pack(pady=5)

salida_arte = tk.Text(frame_arte, height=10, width=40, bg="#222", fg="lime", font=("Consolas", 12), insertbackground="white")
salida_arte.pack(pady=5)

# === PESTAÑA POCIONES ===
frame_pociones = tk.Frame(notebook, bg="#1e1e1e")
notebook.add(frame_pociones, text="🧪 Laboratorio de Pociones")

tk.Label(frame_pociones, text="Ingrediente 1:", fg="white", bg="#1e1e1e", font=("Consolas", 12)).pack()
ingr1 = tk.Entry(frame_pociones, width=30, font=("Consolas", 12), bg="#333", fg="white", insertbackground="white")
ingr1.pack(pady=5)

tk.Label(frame_pociones, text="Ingrediente 2:", fg="white", bg="#1e1e1e", font=("Consolas", 12)).pack()
ingr2 = tk.Entry(frame_pociones, width=30, font=("Consolas", 12), bg="#333", fg="white", insertbackground="white")
ingr2.pack(pady=5)

tk.Button(frame_pociones, text="⚗️ Mezclar", command=mezclar, font=("Consolas", 11),
          bg="#444", fg="white", activebackground="#666").pack(pady=5)

resultado_pocion = tk.Label(frame_pociones, text="🔮 Resultado:", font=("Consolas", 13, "bold"),
                            bg="#1e1e1e", fg="white")
resultado_pocion.pack(pady=10)

ventana.mainloop()
