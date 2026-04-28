import tkinter as tk
from tkinter import filedialog

def animar_arte(lineas, index=0):
    if index < len(lineas):
        salida_arte.insert(tk.END, lineas[index] + "\n")
        salida_arte.see(tk.END)
        salida_arte.after(80, animar_arte, lineas, index + 1)

def generar_arte():
    texto = entrada_arte.get().upper()
    estilo = estilo_var.get()
    salida_arte.delete("1.0", tk.END)

    if not texto:
        salida_arte.insert(tk.END, "⚠️ Ingresa algún texto para generar arte.")
        return

    lineas = []

    if estilo == "Horizontal":
        lineas = [" ".join(texto)]
        salida_arte.config(fg="cyan")
    elif estilo == "Vertical":
        lineas = list(texto)
        salida_arte.config(fg="lime")
    elif estilo == "Espiral":
        lineas = [" " * i + letra for i, letra in enumerate(texto)]
        salida_arte.config(fg="yellow")
    elif estilo == "Ondulado":
        lineas = [(" " * ((i % 4) * 2)) + letra for i, letra in enumerate(texto)]
        salida_arte.config(fg="magenta")
    elif estilo == "Escalera":
        espacio = 0
        for letra in texto:
            lineas.append(" " * espacio + letra)
            espacio += 2
        salida_arte.config(fg="orange")
    else:
        lineas = ["Estilo no reconocido."]

    animar_arte(lineas)

def guardar_arte():
    contenido = salida_arte.get("1.0", tk.END).strip()
    if not contenido:
        return
    archivo = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Archivo de texto", "*.txt")])
    if archivo:
        with open(archivo, "w", encoding="utf-8") as f:
            f.write(contenido)

# === VENTANA PRINCIPAL ===
ventana = tk.Tk()
ventana.title("🎨 Generador de Arte ASCII Mejorado")
ventana.configure(bg="#1e1e1e")

tk.Label(ventana, text="Texto para convertir en arte:", fg="white", bg="#1e1e1e", font=("Consolas", 12)).pack()
entrada_arte = tk.Entry(ventana, width=30, font=("Consolas", 12), bg="#333", fg="white", insertbackground="white")
entrada_arte.pack(pady=5)

estilo_var = tk.StringVar()
estilo_var.set("Horizontal")
estilos = ["Horizontal", "Vertical", "Espiral", "Ondulado", "Escalera"]

menu = tk.OptionMenu(ventana, estilo_var, *estilos)
menu.config(bg="#333", fg="white", font=("Consolas", 10))
menu["menu"].config(bg="#333", fg="white")
menu.pack()

tk.Button(ventana, text="🎨 Generar Arte", command=generar_arte, font=("Consolas", 11),
          bg="#444", fg="white", activebackground="#666").pack(pady=5)

tk.Button(ventana, text="💾 Guardar Arte", command=guardar_arte, font=("Consolas", 10),
          bg="#555", fg="white", activebackground="#777").pack(pady=2)

salida_arte = tk.Text(ventana, height=15, width=50, bg="#121212", fg="lime",
                      font=("Consolas", 12), insertbackground="white")
salida_arte.pack(pady=10)

ventana.mainloop()
