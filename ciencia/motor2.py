import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
from vpython import sphere, vector, color, rate, cylinder, canvas
import threading
from fpdf import FPDF
import openpyxl

# Constantes motor
R = 287.05
Cp = 1005
gamma = 1.4
g = 9.81

PR_comp = 20
T_comb = 1500
eta_comp = 0.85
eta_turb = 0.88
eta_comb = 0.98
LHV = 43e6

# Función para simular motor
def simular_motor(Mach, altitud, flujo_aire):
    T0 = 288.15 - 0.0065 * altitud
    P0 = 101325 * (T0 / 288.15)**(g / (R * 0.0065))
    T1 = T0 * (1 + (gamma - 1) / 2 * Mach**2)
    P1 = P0 * (1 + (gamma - 1) / 2 * Mach**2)**(gamma / (gamma - 1))
    P2 = P1 * PR_comp
    T2 = T1 * (1 + (1/eta_comp) * ((PR_comp)**((gamma - 1)/gamma) - 1))
    T3 = T_comb
    f = Cp * (T3 - T2) / (eta_comb * LHV)
    T4 = T3 - (T2 - T1) / eta_turb
    P4 = P2 * (1 - ((T3 - T4)/T3))**(gamma/(gamma - 1))
    V5 = np.sqrt(2 * Cp * (T4 - T0))
    V0 = Mach * np.sqrt(gamma * R * T0)
    empuje_kg = flujo_aire * ((1 + f) * V5 - V0)
    SFC = f / ((1 + f) * (V5 - V0))
    eficiencia_termica = 1 - T0 / T4

    return {
        'Mach': Mach,
        'Altitud (m)': altitud,
        'Empuje (N)': round(empuje_kg, 2),
        'Relación de mezcla (f)': round(f, 6),
        'SFC (kg/N·s)': round(SFC, 6),
        'Eficiencia térmica': round(eficiencia_termica, 4),
        'T0 (K)': round(T0, 2), 'T1 (K)': round(T1, 2), 'T2 (K)': round(T2, 2),
        'T3 (K)': round(T3, 2), 'T4 (K)': round(T4, 2),
        'P0 (Pa)': round(P0), 'P1 (Pa)': round(P1), 'P2 (Pa)': round(P2), 'P4 (Pa)': round(P4),
        'V0 (m/s)': round(V0, 2), 'V5 (m/s)': round(V5, 2)
    }

# Exportar a Excel
def exportar_excel(resultados):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Resultados Motor"
    for i, (k, v) in enumerate(resultados.items(), start=1):
        ws.cell(row=i, column=1, value=k)
        ws.cell(row=i, column=2, value=v)
    wb.save("resultados_motor.xlsx")

# Exportar a PDF
def exportar_pdf(resultados):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    pdf.cell(200, 10, "Resultados de Simulación del Motor", ln=True, align='C')
    pdf.ln()
    for k, v in resultados.items():
        pdf.cell(200, 10, f"{k}: {v}", ln=True)
    pdf.output("resultados_motor.pdf")

# Simulación 3D con controles y cierre limpio
def animar_motor():
    vp_scene = canvas(title="Motor de Aeronave 3D",
                      width=700, height=500, background=color.black, center=vector(4,0,0))

    compresor = cylinder(canvas=vp_scene, pos=vector(0,0,0), axis=vector(2,0,0), radius=0.6, color=color.blue)
    camara_combustion = cylinder(canvas=vp_scene, pos=vector(2,0,0), axis=vector(2,0,0), radius=0.7, color=color.orange)
    turbina = cylinder(canvas=vp_scene, pos=vector(4,0,0), axis=vector(2,0,0), radius=0.65, color=color.red)
    tobera = cylinder(canvas=vp_scene, pos=vector(6,0,0), axis=vector(1.5,0,0), radius=0.55, color=color.white)

    eje_compresor = cylinder(canvas=vp_scene, pos=vector(1,0,0), axis=vector(0,0.1,0), radius=0.1, color=color.gray(0.5))
    eje_turbina = cylinder(canvas=vp_scene, pos=vector(5,0,0), axis=vector(0,0.1,0), radius=0.1, color=color.gray(0.5))

    particulas = []
    n_particulas = 15
    for i in range(n_particulas):
        p = sphere(canvas=vp_scene, pos=vector(-2 - i*0.5, 0, 0), radius=0.12, color=color.cyan, make_trail=True, retain=30)
        particulas.append(p)

    velocidad_particula = 0.15
    cam_speed = 0.5

    salir = False  # Flag para salir

    def key_input(evt):
        key = evt.key
        if key == 'w':
            vp_scene.camera.pos += vp_scene.camera.axis.norm() * cam_speed
        elif key == 's':
            vp_scene.camera.pos -= vp_scene.camera.axis.norm() * cam_speed
        elif key == 'a':
            vp_scene.camera.pos += vp_scene.camera.axis.cross(vp_scene.up).norm() * cam_speed
        elif key == 'd':
            vp_scene.camera.pos -= vp_scene.camera.axis.cross(vp_scene.up).norm() * cam_speed
        elif key == 'up':
            vp_scene.camera.pos += vp_scene.up * cam_speed
        elif key == 'down':
            vp_scene.camera.pos -= vp_scene.up * cam_speed

    vp_scene.bind('keydown', key_input)

    vp_scene.append_to_caption('\n')
    boton_cerrar = vp_scene.append_to_caption('<button>Cerrar Simulación 3D</button>\n')

    def cerrar(event=None):
        nonlocal salir
        salir = True
        vp_scene.visible = False  # Oculta sin borrar objetos

    boton_cerrar.bind('click', cerrar)

    while not salir:
        rate(60)
        eje_compresor.rotate(angle=0.15, axis=vector(1,0,0), origin=eje_compresor.pos)
        eje_turbina.rotate(angle=-0.12, axis=vector(1,0,0), origin=eje_turbina.pos)
        compresor.rotate(angle=0.15, axis=vector(1,0,0), origin=compresor.pos)
        turbina.rotate(angle=-0.12, axis=vector(1,0,0), origin=turbina.pos)

        for idx, p in enumerate(particulas):
            p.pos.x += velocidad_particula
            if p.pos.x > 7.5:
                p.pos.x = -2 - idx*0.5

            if 2 <= p.pos.x <= 4:
                p.color = vector(1, 0.5, 0)
            elif 6 <= p.pos.x <= 7.5:
                p.color = vector(1, 1, 0.5)
            else:
                p.color = color.cyan

class MotorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Completo de Motor de Aeronave")
        self.root.configure(bg="#1e1e1e")

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TLabel", background="#1e1e1e", foreground="white")
        style.configure("TButton", background="#2c2c2c", foreground="white")

        self.inputs_frame = ttk.Frame(self.root)
        self.inputs_frame.pack(padx=10, pady=10)

        ttk.Label(self.inputs_frame, text="Mach:").grid(row=0, column=0)
        self.mach_entry = ttk.Entry(self.inputs_frame)
        self.mach_entry.grid(row=0, column=1)
        self.mach_entry.insert(0, "0.85")

        ttk.Label(self.inputs_frame, text="Altitud (m):").grid(row=1, column=0)
        self.alt_entry = ttk.Entry(self.inputs_frame)
        self.alt_entry.grid(row=1, column=1)
        self.alt_entry.insert(0, "10000")

        ttk.Label(self.inputs_frame, text="Flujo de aire (kg/s):").grid(row=2, column=0)
        self.flujo_entry = ttk.Entry(self.inputs_frame)
        self.flujo_entry.grid(row=2, column=1)
        self.flujo_entry.insert(0, "60")

        self.button_simular = ttk.Button(self.inputs_frame, text="Simular Motor", command=self.simular)
        self.button_simular.grid(row=3, columnspan=2, pady=10)

        self.button_grafica = ttk.Button(self.inputs_frame, text="Guardar Gráfica", command=self.guardar_grafica)
        self.button_grafica.grid(row=4, columnspan=2, pady=5)

        self.button_rendimiento = ttk.Button(self.inputs_frame, text="Rendimiento vs Altitud", command=self.simular_rendimiento_altitud)
        self.button_rendimiento.grid(row=5, columnspan=2, pady=5)

        self.button_3d = ttk.Button(self.inputs_frame, text="Abrir Simulación 3D", command=self.abrir_simulacion_3d)
        self.button_3d.grid(row=6, columnspan=2, pady=10)

        self.result_text = tk.Text(self.root, height=18, width=45, bg="black", fg="lime", font=("Courier", 10))
        self.result_text.pack(pady=5)

        self.figure, self.ax = plt.subplots(figsize=(4.5, 3.5), facecolor="#1e1e1e")
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.root)
        self.canvas.get_tk_widget().pack()

    def simular(self):
        try:
            mach = float(self.mach_entry.get())
            alt = float(self.alt_entry.get())
            flujo = float(self.flujo_entry.get())
            resultados = simular_motor(mach, alt, flujo)

            exportar_excel(resultados)
            exportar_pdf(resultados)

            self.result_text.delete(1.0, tk.END)
            for k, v in resultados.items():
                self.result_text.insert(tk.END, f"{k}: {v}\n")

            etapas = ["T0", "T1", "T2", "T3", "T4"]
            valores = [resultados[f"{e} (K)"] for e in etapas]

            self.ax.clear()
            self.ax.plot(etapas, valores, marker='o', color='cyan')
            self.ax.set_title("Temperaturas del Ciclo Brayton", color="white")
            self.ax.set_ylabel("Temperatura (K)", color="white")
            self.ax.tick_params(colors='white')
            self.ax.set_facecolor("#2e2e2e")
            self.figure.tight_layout()
            self.canvas.draw()

        except Exception as e:
            self.result_text.delete(1.0, tk.END)
            self.result_text.insert(tk.END, f"Error: {e}")

    def guardar_grafica(self):
        self.figure.savefig("grafica_motor.png")

    def simular_rendimiento_altitud(self):
        try:
            mach = float(self.mach_entry.get())
            flujo = float(self.flujo_entry.get())
            altitudes = list(range(0, 13000, 2000))  # 0 a 12000 m
            empujes = []
            for alt in altitudes:
                res = simular_motor(mach, alt, flujo)
                empujes.append(res['Empuje (N)'])

            ventana = tk.Toplevel(self.root)
            ventana.title("Rendimiento: Empuje vs Altitud")
            fig, ax = plt.subplots(figsize=(6,4), facecolor="#1e1e1e")
            ax.plot(altitudes, empujes, marker='o', color='lime')
            ax.set_xlabel("Altitud (m)", color='white')
            ax.set_ylabel("Empuje (N)", color='white')
            ax.set_title(f"Empuje vs Altitud a Mach={mach}", color='white')
            ax.tick_params(colors='white')
            ax.set_facecolor("#2e2e2e")
            fig.tight_layout()

            canvas = FigureCanvasTkAgg(fig, master=ventana)
            canvas.get_tk_widget().pack()
            canvas.draw()
        except Exception as e:
            self.result_text.delete(1.0, tk.END)
            self.result_text.insert(tk.END, f"Error: {e}")

    def abrir_simulacion_3d(self):
        thread = threading.Thread(target=animar_motor, daemon=True)
        thread.start()

if __name__ == "__main__":
    root = tk.Tk()
    app = MotorGUI(root)
    root.mainloop()
