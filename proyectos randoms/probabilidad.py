import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
from datetime import datetime

plt.style.use('dark_background')

# --------------------- Base de Datos ---------------------
DB_NAME = "chicas_probabilidades.db"
conn = sqlite3.connect(DB_NAME)
c = conn.cursor()

c.execute('''
CREATE TABLE IF NOT EXISTS chicas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT,
    miedo REAL,
    interaccion REAL,
    base_p REAL,
    modelo TEXT,
    p_ind REAL,
    fecha TEXT
)
''')
conn.commit()

# --------------------- Funciones Matemáticas ---------------------
def calcular_p_ind(miedo, interaccion, base_p, modelo='exponencial'):
    miedo = np.clip(miedo, 0, 1)
    interaccion = max(interaccion, 0.01)
    base_p = np.clip(base_p, 0, 1)
    if modelo == 'exponencial':
        return base_p * np.exp(-3*miedo) * (1 - np.exp(-interaccion))
    elif modelo == 'cuadratica':
        return base_p * (1 - miedo**2) * (1 - 1/(interaccion+1))
    elif modelo == 'logaritmica':
        return base_p * (1 - np.log1p(miedo)) * np.log1p(interaccion)
    else:  # lineal
        return base_p * (1 - miedo) * min(interaccion/10,1)

def prob_combinada(p_list):
    return 1 - np.prod([1 - p for p in p_list])

def distribucion_binomial(p_list):
    n = len(p_list)
    probs = np.zeros(n+1)
    for i in range(2**n):
        bits = [(i >> j) & 1 for j in range(n)]
        p = 1.0
        for k, b in enumerate(bits):
            p *= p_list[k] if b else (1 - p_list[k])
        probs[sum(bits)] += p
    return probs

# --------------------- Interfaz ---------------------
class ProbChicasApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Dashboard de Probabilidades")
        self.chicas = []
        self.modelo = tk.StringVar(value='exponencial')
        self.n_sim = tk.IntVar(value=10000)
        self.correlacion = tk.DoubleVar(value=0.3)

        # --- Entrada ---
        frm_input = tk.LabelFrame(root, text="Agregar Chica", padx=5,pady=5)
        frm_input.pack(padx=10,pady=5, fill='x')
        labels = ["Nombre:","Miedo (0-1):","Interacción (>0):","Base P (0-1):","Modelo p_ind:"]
        for i, txt in enumerate(labels):
            tk.Label(frm_input,text=txt).grid(row=i,column=0,sticky='w')
        self.entry_nombre = tk.Entry(frm_input); self.entry_nombre.grid(row=0,column=1)
        self.entry_miedo = tk.Entry(frm_input); self.entry_miedo.grid(row=1,column=1)
        self.entry_interaccion = tk.Entry(frm_input); self.entry_interaccion.grid(row=2,column=1)
        self.entry_base_p = tk.Entry(frm_input); self.entry_base_p.grid(row=3,column=1)
        tk.OptionMenu(frm_input,self.modelo,'exponencial','cuadratica','logaritmica','lineal').grid(row=4,column=1)
        tk.Button(frm_input,text="Agregar",command=self.agregar_chica,bg='green',fg='white').grid(row=5,column=0,columnspan=2,pady=5)
        tk.Button(frm_input,text="Eliminar Todos",command=self.eliminar_todos,bg='red',fg='white').grid(row=6,column=0,columnspan=2,pady=5)
        tk.Button(frm_input,text="Eliminar Seleccionada",command=self.eliminar_seleccionada,bg='darkred',fg='white').grid(row=7,column=0,columnspan=2,pady=5)

        # --- Tabla ---
        frm_tabla = tk.LabelFrame(root,text="Chicas Registradas", padx=5,pady=5)
        frm_tabla.pack(padx=10,pady=5,fill='x')
        self.tree = ttk.Treeview(frm_tabla, columns=("Miedo","Interacción","Base_P","Modelo","P_ind"), show="headings")
        for col in ("Miedo","Interacción","Base_P","Modelo","P_ind"):
            self.tree.heading(col,text=col)
        self.tree.pack(fill='x')

        # --- Controles Monte Carlo ---
        frm_mc = tk.Frame(root); frm_mc.pack(padx=10,pady=5, fill='x')
        tk.Label(frm_mc,text="Iteraciones Monte Carlo:").grid(row=0,column=0)
        tk.Entry(frm_mc,textvariable=self.n_sim,width=10).grid(row=0,column=1)
        tk.Label(frm_mc,text="Correlación (0-1):").grid(row=0,column=2)
        tk.Entry(frm_mc,textvariable=self.correlacion,width=5).grid(row=0,column=3)

        # --- Botones principales ---
        frm_btn = tk.Frame(root); frm_btn.pack(padx=10,pady=5)
        tk.Button(frm_btn,text="Probabilidades Combinadas",command=self.calcular_combinadas,bg='blue',fg='white').grid(row=0,column=0,padx=5)
        tk.Button(frm_btn,text="Simulación Monte Carlo",command=self.montecarlo_mejorado,bg='orange',fg='black').grid(row=0,column=1,padx=5)
        tk.Button(frm_btn,text="Exportar a Excel/CSV",command=self.exportar,bg='purple',fg='white').grid(row=0,column=2,padx=5)

        # --- Gráficos ---
        frm_plot = tk.LabelFrame(root,text="Visualización Dashboard", padx=5,pady=5)
        frm_plot.pack(padx=10,pady=5, fill='both', expand=True)
        self.fig, self.ax = plt.subplots(figsize=(8,4))
        self.canvas = FigureCanvasTkAgg(self.fig, master=frm_plot)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        self.cargar_datos_existentes()

    # --------------------- Funciones ---------------------
    def cargar_datos_existentes(self):
        df = pd.read_sql_query("SELECT * FROM chicas", conn)
        for _, row in df.iterrows():
            chica_dict = {"nombre":row['nombre'], "miedo":row['miedo'],
                          "interaccion":row['interaccion'], "base_p":row['base_p'],
                          "modelo":row.get('modelo','exponencial'), "p_ind":row['p_ind']}
            self.chicas.append(chica_dict)
            self.tree.insert("", "end", values=(row['nombre'], row['miedo'], row['interaccion'],
                                                row['base_p'], row.get('modelo','exponencial'), round(row['p_ind'],3)))

    def agregar_chica(self):
        nombre = self.entry_nombre.get().strip()
        if not nombre: return messagebox.showerror("Error","Ingrese un nombre válido")
        try:
            miedo = float(self.entry_miedo.get())
            interaccion = float(self.entry_interaccion.get())
            base_p = float(self.entry_base_p.get())
        except:
            return messagebox.showerror("Error","Ingrese valores numéricos correctos")
        if not (0 <= miedo <= 1):
            return messagebox.showerror("Error","Miedo debe estar entre 0 y 1")
        if interaccion <= 0:
            return messagebox.showerror("Error","Interacción debe ser mayor que 0")
        if not (0 <= base_p <=1):
            return messagebox.showerror("Error","Base P debe estar entre 0 y 1")
        modelo_sel = self.modelo.get()
        p_ind = calcular_p_ind(miedo,interaccion,base_p,modelo_sel)
        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        c.execute('INSERT INTO chicas (nombre,miedo,interaccion,base_p,modelo,p_ind,fecha) VALUES (?,?,?,?,?,?,?)',
                  (nombre,miedo,interaccion,base_p,modelo_sel,p_ind,fecha))
        conn.commit()
        chica_dict = {"nombre":nombre,"miedo":miedo,"interaccion":interaccion,"base_p":base_p,"modelo":modelo_sel,"p_ind":p_ind}
        self.chicas.append(chica_dict)
        self.tree.insert("", "end", values=(nombre,miedo,interaccion,base_p,modelo_sel,round(p_ind,3)))
        self.entry_nombre.delete(0,tk.END)
        self.entry_miedo.delete(0,tk.END)
        self.entry_interaccion.delete(0,tk.END)
        self.entry_base_p.delete(0,tk.END)
        messagebox.showinfo("Agregado",f"{nombre} agregado con P_ind={round(p_ind,3)}")

    def eliminar_todos(self):
        if messagebox.askyesno("Eliminar Todos","¿Desea eliminar todos los registros?"):
            c.execute("DELETE FROM chicas")
            conn.commit()
            self.chicas.clear()
            for i in self.tree.get_children():
                self.tree.delete(i)
            self.ax.clear()
            self.canvas.draw()
            messagebox.showinfo("Eliminados","Todos los registros fueron eliminados")

    def eliminar_seleccionada(self):
        selected = self.tree.selection()
        if not selected:
            return messagebox.showwarning("Aviso", "Seleccione una chica para eliminar")
        if messagebox.askyesno("Eliminar", "¿Desea eliminar la chica seleccionada?"):
            for sel in selected:
                values = self.tree.item(sel, 'values')
                nombre = values[0]
                c.execute("DELETE FROM chicas WHERE nombre=?", (nombre,))
                conn.commit()
                self.chicas = [c for c in self.chicas if c['nombre'] != nombre]
                self.tree.delete(sel)
            self.ax.clear()
            self.canvas.draw()
            messagebox.showinfo("Eliminado", "Chica eliminada correctamente")

    def calcular_combinadas(self):
        if not self.chicas: return messagebox.showwarning("Aviso","Agregue al menos una chica")
        p_list = [c['p_ind'] for c in self.chicas]
        p_total = prob_combinada(p_list)
        distrib = distribucion_binomial(p_list)
        self.ax.clear()
        self.ax.bar(range(len(distrib)),distrib,color='cyan',label='Distribución Exacta')
        self.ax.set_xticks(range(len(distrib)))
        self.ax.set_xlabel("Cantidad de éxitos")
        self.ax.set_ylabel("Probabilidad")
        self.ax.set_title(f"Distribución Exacta (P_total={round(p_total,3)})")
        for i,v in enumerate(distrib):
            self.ax.text(i,v+0.01,f"{v:.2f}",ha='center',fontsize=8)
        self.ax.legend()
        self.canvas.draw()
        messagebox.showinfo("Resultados Combinados",f"P_total (al menos un éxito) = {round(p_total,3)}")

    # --------------------- Monte Carlo Mejorado ---------------------
    def montecarlo_mejorado(self):
        if not self.chicas:
            return messagebox.showwarning("Aviso","Agregue al menos una chica")
        import tkinter.ttk as ttk
        n_sim = self.n_sim.get()
        correl = self.correlacion.get()

        # Barra de progreso
        top = tk.Toplevel(self.root)
        top.title("Simulación Monte Carlo")
        tk.Label(top, text="Monte Carlo en progreso...").pack(pady=5)
        progress = ttk.Progressbar(top, length=300, mode='determinate', maximum=n_sim)
        progress.pack(pady=10)
        top.update()

        resultados = np.zeros(len(self.chicas))
        colores_modelo = {'exponencial':'deepskyblue','cuadratica':'lime','logaritmica':'magenta','lineal':'orange'}

        for i, chica in enumerate(self.chicas):
            muestras = []
            batch = max(1, n_sim//100)
            for j in range(n_sim):
                miedo_sim = np.clip(chica['miedo'] + 0.1*np.random.randn(),0,1)
                inter_sim = np.clip(chica['interaccion'] + 0.5*np.random.randn(),0.01,None)
                base_sim = np.clip(chica['base_p'] + 0.1*np.random.randn(),0,1)
                p = calcular_p_ind(miedo_sim, inter_sim, base_sim, chica['modelo'])
                muestras.append(p)
                if j % batch == 0:
                    progress['value'] = j
                    top.update()
            resultados[i] = np.mean(muestras)
        top.destroy()

        # Graficar
        self.ax.clear()
        for i, chica in enumerate(self.chicas):
            self.ax.bar(i, chica['p_ind'], color=colores_modelo.get(chica['modelo'],'white'), label=chica['modelo'])
        self.scatter_points = self.ax.scatter(range(len(self.chicas)), resultados, color='yellow', s=50, label='Monte Carlo')

        nombres = [c['nombre'] for c in self.chicas]
        self.ax.set_xticks(range(len(nombres)))
        self.ax.set_xticklabels(nombres, rotation=45, ha='right')
        self.ax.set_xlabel("Chicas")
        self.ax.set_ylabel("Probabilidad / Frecuencia")
        self.ax.set_title(f"Monte Carlo Mejorado ({n_sim} iteraciones)")
        self.ax.legend()

        # Hover interactivo
        annot = self.ax.annotate("", xy=(0,0), xytext=(10,10), textcoords="offset points",
                                 bbox=dict(boxstyle="round", fc="yellow", alpha=0.8))
        annot.set_visible(False)

        def update_annot(ind, tipo='bar'):
            if tipo=='bar':
                bar = self.ax.patches[ind]
                x = bar.get_x() + bar.get_width()/2
                y = bar.get_height()
            else:
                x = self.scatter_points.get_offsets()[ind][0]
                y = self.scatter_points.get_offsets()[ind][1]
            annot.xy = (x,y)
            annot.set_text(f"{self.chicas[ind]['nombre']}: {y:.3f}")
            annot.set_visible(True)
            self.canvas.draw_idle()

        def hover(event):
            vis = annot.get_visible()
            if event.inaxes == self.ax:
                for idx, bar in enumerate(self.ax.patches):
                    if bar.contains(event)[0]:
                        update_annot(idx,'bar')
                        return
                cont, ind = self.scatter_points.contains(event)
                if cont:
                    update_annot(ind['ind'][0],'scatter')
                    return
            if vis:
                annot.set_visible(False)
                self.canvas.draw_idle()

        self.canvas.mpl_connect("motion_notify_event", hover)
        self.canvas.draw()
        messagebox.showinfo("Monte Carlo","Simulación completada correctamente")

    # --------------------- Exportar ---------------------
    def exportar(self):
        df = pd.read_sql_query("SELECT * FROM chicas", conn)
        file_path = filedialog.asksaveasfilename(defaultextension=".xlsx",
                                                 filetypes=[("Excel files","*.xlsx"),("CSV files","*.csv")])
        if file_path:
            if file_path.endswith(".csv"): df.to_csv(file_path,index=False)
            else: df.to_excel(file_path,index=False)
            messagebox.showinfo("Exportado",f"Datos exportados a {file_path}")

# --------------------- Ejecutar ---------------------
root = tk.Tk()
app = ProbChicasApp(root)
root.mainloop()
