import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image
import pytesseract
from sympy import sympify, solve, symbols
import wolframalpha
import threading

# Configuración Tesseract OCR (ajusta la ruta si es necesario)
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Tu API Key WolframAlpha
WOLFRAM_APP_ID = "67E4UU-LT84JR5566"

client = wolframalpha.Client(WOLFRAM_APP_ID)

def ocr_de_imagen(ruta):
    try:
        img = Image.open(ruta)
        texto = pytesseract.image_to_string(img, config='--psm 6')
        return texto.strip()
    except Exception as e:
        return f"Error OCR: {e}"

def resolver_con_wolfram(query):
    try:
        res = client.query(query)
        if res['@success'] == 'false':
            return None
        else:
            # Extraemos la respuesta en texto plano
            resultado = []
            for pod in res.pods:
                if pod.title.lower() in ['result', 'solution', 'definite integral', 'derivative', 'roots', 'solutions']:
                    for sub in pod.subpods:
                        resultado.append(sub.plaintext)
            if resultado:
                return "\n".join(resultado)
            else:
                # Si no encontró un pod claro, devuelve el primer pod
                return next(res.results).text
    except Exception as e:
        return f"Error WolframAlpha: {e}"

def resolver_con_sympy(query):
    try:
        query = query.replace('^', '**')
        x = symbols('x')
        expr = sympify(query)
        sol = solve(expr, x)
        return f"SymPy solucionó: {sol}"
    except Exception as e:
        return f"No se pudo resolver con SymPy: {e}"

def resolver_tarea(texto, output_widget):
    output_widget.config(state='normal')
    output_widget.delete('1.0', tk.END)
    output_widget.insert(tk.END, "Resolviendo...\n")
    output_widget.config(state='disabled')

    def worker():
        # Primero intenta WolframAlpha
        res_wolf = resolver_con_wolfram(texto)
        if res_wolf and not res_wolf.lower().startswith('error'):
            res_final = f"Respuesta WolframAlpha:\n{res_wolf}"
        else:
            # Si falla, intenta con SymPy
            res_sympy = resolver_con_sympy(texto)
            res_final = f"No pudo WolframAlpha.\n{res_sympy}"

        output_widget.config(state='normal')
        output_widget.delete('1.0', tk.END)
        output_widget.insert(tk.END, res_final)
        output_widget.config(state='disabled')

    threading.Thread(target=worker, daemon=True).start()

def cargar_imagen(text_widget):
    archivo = filedialog.askopenfilename(filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.bmp")])
    if archivo:
        texto = ocr_de_imagen(archivo)
        text_widget.delete('1.0', tk.END)
        text_widget.insert(tk.END, texto)

def guardar_resultado(text_widget):
    texto = text_widget.get('1.0', tk.END).strip()
    if not texto:
        messagebox.showwarning("Aviso", "No hay resultado para guardar.")
        return
    archivo = filedialog.asksaveasfilename(defaultextension=".txt",
                                           filetypes=[("Archivo de texto", "*.txt")])
    if archivo:
        with open(archivo, "w", encoding="utf-8") as f:
            f.write(texto)
        messagebox.showinfo("Guardado", f"Resultado guardado en:\n{archivo}")

# -------- INTERFAZ GRÁFICA ---------

app = tk.Tk()
app.title("ResuelveMate Avanzado")
app.geometry("700x600")
app.configure(bg="#121212")

# Fuente para textos
FONT_LABEL = ("Segoe UI", 12)
FONT_TEXT = ("Consolas", 14)
BTN_COLOR = "#007acc"
TXT_BG = "#1e1e1e"
TXT_FG = "#00ff90"

tk.Label(app, text="Ingresa tu tarea matemática o física:", bg="#121212", fg="white", font=FONT_LABEL).pack(pady=8)

entrada = tk.Text(app, height=8, bg=TXT_BG, fg="white", insertbackground="white", font=FONT_TEXT)
entrada.pack(padx=20, fill="x")

frame_botones = tk.Frame(app, bg="#121212")
frame_botones.pack(pady=8)

btn_cargar = tk.Button(frame_botones, text="📤 Subir imagen", bg=BTN_COLOR, fg="white",
                       font=FONT_LABEL, command=lambda: cargar_imagen(entrada), relief="flat")
btn_cargar.pack(side="left", padx=10)

btn_resolver = tk.Button(frame_botones, text="⚡ Resolver", bg=BTN_COLOR, fg="white",
                         font=FONT_LABEL, command=lambda: resolver_tarea(entrada.get("1.0", tk.END).strip(), salida), relief="flat")
btn_resolver.pack(side="left", padx=10)

btn_guardar = tk.Button(frame_botones, text="💾 Guardar resultado", bg=BTN_COLOR, fg="white",
                        font=FONT_LABEL, command=lambda: guardar_resultado(salida), relief="flat")
btn_guardar.pack(side="left", padx=10)

tk.Label(app, text="Resultado:", bg="#121212", fg="white", font=FONT_LABEL).pack(pady=8)

salida = tk.Text(app, height=12, bg=TXT_BG, fg=TXT_FG, font=FONT_TEXT, state='disabled')
salida.pack(padx=20, fill="both", expand=True)

app.mainloop()
