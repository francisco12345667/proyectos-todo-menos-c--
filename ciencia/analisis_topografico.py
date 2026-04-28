import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.animation import FuncAnimation
from mpl_toolkits.mplot3d import Axes3D
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report
import csv
from fpdf import FPDF
import json
import datetime

class TopografiaApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Sistema Completo de Análisis Topográfico y Suelo")
        self.root.geometry("1400x800")
        self.root.configure(bg="#eee")

        self.tabs = ttk.Notebook(root)
        self.tab_terreno = ttk.Frame(self.tabs)
        self.tab_analisis = ttk.Frame(self.tabs)
        self.tab_reportes = ttk.Frame(self.tabs)
        self.tab_proyectos = ttk.Frame(self.tabs)
        self.tab_dibujo = ttk.Frame(self.tabs)
        self.tabs.add(self.tab_terreno, text="Terreno 3D")
        self.tabs.add(self.tab_analisis, text="Análisis de Suelo")
        self.tabs.add(self.tab_reportes, text="Reportes")
        self.tabs.add(self.tab_proyectos, text="Proyectos")
        self.tabs.add(self.tab_dibujo, text="Dibujo & Corte")
        self.tabs.pack(expand=1, fill="both")

        # Variables principales
        self.x, self.y, self.z = self.generar_terreno()
        self.anim = None
        self.suelo_modelos = {}
        self.ultimos_resultados = None
        self.muestras_suelo = []
        self.perfiles_cortados = []
        self.lineas_dibujo = []

        # Crear UI
        self.crear_tab_terreno()
        self.crear_tab_analisis()
        self.crear_tab_reportes()
        self.crear_tab_proyectos()
        self.crear_tab_dibujo()

    # --- Terreno 3D y animación ---
    def crear_tab_terreno(self):
        frame = ttk.Frame(self.tab_terreno, padding=10)
        frame.pack(fill="both", expand=True)

        self.fig_3d = plt.figure(figsize=(8,6))
        self.ax_3d = self.fig_3d.add_subplot(111, projection='3d')
        self.canvas_3d = FigureCanvasTkAgg(self.fig_3d, master=frame)
        self.canvas_3d.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        control_frame = ttk.Frame(frame)
        control_frame.pack(fill="x", pady=5)
        ttk.Button(control_frame, text="Cortar perfil topográfico", command=self.activar_corte_perfil).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Regenerar terreno", command=self.regenerar_terreno).pack(side=tk.LEFT, padx=5)

        self.anim = FuncAnimation(self.fig_3d, self.animar_terreno, frames=300, interval=70)
        self.canvas_3d.draw()

    def generar_terreno(self, N=100):
        x = np.linspace(0, 10, N)
        y = np.linspace(0, 10, N)
        x, y = np.meshgrid(x, y)
        z = np.sin(x)*np.cos(y) + 0.2*np.random.normal(size=x.shape)
        return x, y, z

    def animar_terreno(self, frame):
        self.ax_3d.clear()
        z_anim = self.z + 0.3*np.sin(self.x + self.y + frame*0.1)
        surf = self.ax_3d.plot_surface(self.x, self.y, z_anim, cmap='terrain', edgecolor='none')
        self.ax_3d.set_zlim(-2, 2)
        self.ax_3d.set_title("Terreno animado")
        self.ax_3d.set_xlabel("X")
        self.ax_3d.set_ylabel("Y")
        self.ax_3d.set_zlabel("Altura")

    def regenerar_terreno(self):
        self.x, self.y, self.z = self.generar_terreno()
        self.canvas_3d.draw()

    def activar_corte_perfil(self):
        messagebox.showinfo("Modo Corte", "Haz clic dos puntos en la gráfica para cortar perfil")
        self.corte_puntos = []

        def onclick(event):
            if event.inaxes != self.ax_3d:
                return
            self.corte_puntos.append((event.xdata, event.ydata))
            if len(self.corte_puntos) == 2:
                self.fig_3d.canvas.mpl_disconnect(cid)
                self.cortar_y_mostrar_perfil(self.corte_puntos)
                self.corte_puntos = []

        cid = self.fig_3d.canvas.mpl_connect('button_press_event', onclick)

    def cortar_y_mostrar_perfil(self, puntos):
        (x0, y0), (x1, y1) = puntos
        N = 150
        xs = np.linspace(x0, x1, N)
        ys = np.linspace(y0, y1, N)

        perfil = []
        for xi, yi in zip(xs, ys):
            ix = np.abs(self.x[0,:] - xi).argmin()
            iy = np.abs(self.y[:,0] - yi).argmin()
            perfil.append(self.z[iy, ix])
        self.perfiles_cortados.append(perfil)

        plt.figure(figsize=(8,4))
        plt.plot(perfil, 'g-', label='Perfil topográfico')
        plt.title("Perfil Topográfico Cortado")
        plt.xlabel("Distancia")
        plt.ylabel("Altura")
        plt.grid(True)
        plt.legend()
        plt.show()

    # --- Análisis de Suelo con IA ---
    def crear_tab_analisis(self):
        frame = ttk.Frame(self.tab_analisis, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Datos de muestras de suelo (Profundidad, Humedad, Densidad, Clase)").pack()
        self.text_muestras = tk.Text(frame, height=15, width=100)
        self.text_muestras.pack()

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=5)
        ttk.Button(btn_frame, text="Entrenar modelos IA", command=self.entrenar_modelos).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Validar modelo", command=self.validar_modelo).pack(side=tk.LEFT, padx=10)

        ttk.Label(frame, text="Resultados:").pack()
        self.text_resultados = tk.Text(frame, height=15, width=100, state="disabled")
        self.text_resultados.pack()

    def parsear_muestras(self):
        muestras = []
        etiquetas = []
        texto = self.text_muestras.get("1.0", "end").strip()
        for linea in texto.splitlines():
            if not linea.strip():
                continue
            try:
                p, h, d, c = linea.split(",")
                muestras.append([float(p), float(h), float(d)])
                etiquetas.append(c.strip())
            except:
                continue
        return muestras, etiquetas

    def entrenar_modelos(self):
        muestras, etiquetas = self.parsear_muestras()
        if len(muestras) < 10:
            messagebox.showwarning("Datos insuficientes", "Necesitas al menos 10 muestras con etiqueta.")
            return
        X_train, X_test, y_train, y_test = train_test_split(muestras, etiquetas, test_size=0.3)
        modelo_rf = RandomForestClassifier(n_estimators=100)
        modelo_rf.fit(X_train, y_train)
        self.suelo_modelos['RandomForest'] = modelo_rf

        reporte = classification_report(y_test, modelo_rf.predict(X_test))
        self.ultimos_resultados = reporte

        self.text_resultados.config(state="normal")
        self.text_resultados.delete("1.0", tk.END)
        self.text_resultados.insert(tk.END, "Random Forest:\n"+reporte)
        self.text_resultados.config(state="disabled")

    def validar_modelo(self):
        if 'RandomForest' not in self.suelo_modelos:
            messagebox.showwarning("Sin modelo", "Primero entrena un modelo.")
            return
        muestras, etiquetas = self.parsear_muestras()
        modelo = self.suelo_modelos['RandomForest']
        scores = cross_val_score(modelo, muestras, etiquetas, cv=5)
        msg = f"Validación cruzada (5 folds):\nPrecisión media: {scores.mean():.3f}\nDesviación estándar: {scores.std():.3f}"
        messagebox.showinfo("Validación modelo", msg)

    # --- Reportes ---
    def crear_tab_reportes(self):
        frame = ttk.Frame(self.tab_reportes, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Button(frame, text="Generar Reporte PDF del análisis", command=self.generar_pdf).pack(pady=5)
        ttk.Button(frame, text="Exportar muestras a CSV", command=self.exportar_csv).pack(pady=5)
        ttk.Button(frame, text="Exportar perfiles cortados a JSON", command=self.exportar_perfiles_json).pack(pady=5)

    def generar_pdf(self):
        if not self.ultimos_resultados:
            messagebox.showwarning("Sin datos", "No hay resultados para generar reporte.")
            return
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", "B", 16)
        pdf.cell(0, 10, "Reporte de Análisis Topográfico y Suelo", ln=True, align="C")
        pdf.ln(10)
        pdf.set_font("Arial", size=12)
        for linea in self.ultimos_resultados.split("\n"):
            pdf.cell(0, 8, linea, ln=True)
        archivo = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF","*.pdf")])
        if archivo:
            pdf.output(archivo)
            messagebox.showinfo("Éxito", f"Reporte guardado en {archivo}")

    def exportar_csv(self):
        muestras, etiquetas = self.parsear_muestras()
        if not muestras:
            messagebox.showwarning("Sin datos", "No hay muestras para exportar.")
            return
        archivo = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV","*.csv")])
        if archivo:
            with open(archivo, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["Profundidad", "Humedad", "Densidad", "Clase"])
                for m, c in zip(muestras, etiquetas):
                    writer.writerow([*m, c])
            messagebox.showinfo("Éxito", f"Muestras exportadas a {archivo}")

    def exportar_perfiles_json(self):
        if not self.perfiles_cortados:
            messagebox.showwarning("Sin perfiles", "No hay perfiles para exportar.")
            return
        archivo = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON","*.json")])
        if archivo:
            with open(archivo, "w") as f:
                json.dump(self.perfiles_cortados, f)
            messagebox.showinfo("Éxito", f"Perfiles exportados a {archivo}")

    # --- Gestión de Proyectos ---
    def crear_tab_proyectos(self):
        frame = ttk.Frame(self.tab_proyectos, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Button(frame, text="Guardar Proyecto", command=self.guardar_proyecto).pack(pady=5)
        ttk.Button(frame, text="Cargar Proyecto", command=self.cargar_proyecto).pack(pady=5)
        self.text_proyecto = tk.Text(frame, height=20)
        self.text_proyecto.pack(fill="both", expand=True)

    def guardar_proyecto(self):
        data = {
            'terreno': self.z.tolist(),
            'muestras': self.text_muestras.get("1.0", tk.END),
            'perfiles': self.perfiles_cortados,
            'resultados': self.ultimos_resultados,
        }
        archivo = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON","*.json")])
        if archivo:
            with open(archivo, "w") as f:
                json.dump(data, f)
            messagebox.showinfo("Proyecto guardado", f"Proyecto guardado en {archivo}")

    def cargar_proyecto(self):
        archivo = filedialog.askopenfilename(filetypes=[("JSON","*.json")])
        if archivo:
            with open(archivo, "r") as f:
                data = json.load(f)
            self.z = np.array(data.get('terreno', self.z))
            self.text_muestras.delete("1.0", tk.END)
            self.text_muestras.insert(tk.END, data.get('muestras', ''))
            self.perfiles_cortados = data.get('perfiles', [])
            self.ultimos_resultados = data.get('resultados', None)
            self.canvas_3d.draw()
            self.text_proyecto.delete("1.0", tk.END)
            self.text_proyecto.insert(tk.END, json.dumps(data, indent=2))
            messagebox.showinfo("Proyecto cargado", "Proyecto cargado correctamente")

    # --- Dibujo y corte avanzado ---
    def crear_tab_dibujo(self):
        frame = ttk.Frame(self.tab_dibujo, padding=10)
        frame.pack(fill="both", expand=True)

        self.fig_dibujo, self.ax_dibujo = plt.subplots(figsize=(8,6))
        self.canvas_dibujo = FigureCanvasTkAgg(self.fig_dibujo, master=frame)
        self.canvas_dibujo.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        control_frame = ttk.Frame(frame)
        control_frame.pack(pady=5)
        ttk.Button(control_frame, text="Modo dibujo línea", command=self.modo_dibujo_linea).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Limpiar dibujo", command=self.limpiar_dibujo).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Cortar perfil seleccionado", command=self.cortar_perfil_dibujo).pack(side=tk.LEFT, padx=5)

        self.canvas_dibujo.mpl_connect("button_press_event", self.dibujo_click)

        self.dibujar_terreno_2d()

    def dibujar_terreno_2d(self):
        self.ax_dibujo.clear()
        c = self.ax_dibujo.contourf(self.x, self.y, self.z, cmap="terrain")
        self.fig_dibujo.colorbar(c, ax=self.ax_dibujo, label="Altura")
        self.ax_dibujo.set_title("Mapa topográfico 2D")
        self.canvas_dibujo.draw()

    def modo_dibujo_linea(self):
        self.lineas_dibujo = []
        self.puntos_linea = []
        self.dibujar_terreno_2d()
        self.dibujando = True
        messagebox.showinfo("Modo Dibujo", "Haz clic para dibujar líneas. Pulsa 'Cortar perfil seleccionado' para analizar.")

    def dibujo_click(self, event):
        if not getattr(self, 'dibujando', False):
            return
        if event.inaxes != self.ax_dibujo:
            return
        self.puntos_linea.append((event.xdata, event.ydata))
        self.ax_dibujo.plot(event.xdata, event.ydata, "ro")
        if len(self.puntos_linea) > 1:
            xdata, ydata = zip(*self.puntos_linea)
            self.ax_dibujo.plot(xdata, ydata, 'r-')
        self.canvas_dibujo.draw()

    def limpiar_dibujo(self):
        self.dibujando = False
        self.lineas_dibujo = []
        self.puntos_linea = []
        self.dibujar_terreno_2d()

    def cortar_perfil_dibujo(self):
        if not getattr(self, 'puntos_linea', None) or len(self.puntos_linea) < 2:
            messagebox.showwarning("Error", "Dibuja al menos dos puntos para cortar perfil.")
            return
        self.lineas_dibujo.append(self.puntos_linea[:])
        self.puntos_linea = []
        self.dibujando = False

        for linea in self.lineas_dibujo:
            N = 150
            xs = np.linspace(linea[0][0], linea[-1][0], N)
            ys = np.linspace(linea[0][1], linea[-1][1], N)
            perfil = []
            for xi, yi in zip(xs, ys):
                ix = np.abs(self.x[0,:] - xi).argmin()
                iy = np.abs(self.y[:,0] - yi).argmin()
                perfil.append(self.z[iy, ix])

            plt.figure(figsize=(8,4))
            plt.plot(perfil, label='Perfil cortado desde dibujo')
            plt.title("Perfil topográfico cortado")
            plt.xlabel("Distancia")
            plt.ylabel("Altura")
            plt.grid(True)
            plt.legend()
            plt.show()

if __name__ == "__main__":
    root = tk.Tk()
    app = TopografiaApp(root)
    root.mainloop()
