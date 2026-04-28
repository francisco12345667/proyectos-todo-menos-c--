import cv2, sqlite3, tkinter as tk, pandas as pd, random, datetime
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk
import mediapipe as mp

# =========================
# Base de datos
# =========================
conn = sqlite3.connect("pacientes.db")
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS pacientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    edad INTEGER,
    diagnostico TEXT
)
""")
cursor.execute("""
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER,
    fecha TEXT,
    pulso REAL,
    presion REAL,
    temperatura REAL
)
""")
conn.commit()

# =========================
# MediaPipe (compatible protobuf 3.20.1)
# =========================
mp_face = mp.solutions.face_mesh
face_mesh = mp_face.FaceMesh(max_num_faces=1, refine_landmarks=True)
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)

# =========================
# Aplicación
# =========================
class VitaSafe:
    def __init__(self, root):
        self.root = root
        self.root.title("Vita PRO Seguro")
        self.root.geometry("1300x850")

        self.tab_control = ttk.Notebook(root)
        self.tab_cam = ttk.Frame(self.tab_control)
        self.tab_pac = ttk.Frame(self.tab_control)
        self.tab_sim = ttk.Frame(self.tab_control)
        self.tab_stats = ttk.Frame(self.tab_control)
        self.tab_logs = ttk.Frame(self.tab_control)
        self.tab_control.add(self.tab_cam, text="Cámara")
        self.tab_control.add(self.tab_pac, text="Pacientes")
        self.tab_control.add(self.tab_sim, text="Simulación")
        self.tab_control.add(self.tab_stats, text="Estadísticas")
        self.tab_control.add(self.tab_logs, text="Logs")
        self.tab_control.pack(expand=1, fill="both")

        self.cap = cv2.VideoCapture(0)
        self.sim_objects = []
        self.paciente_actual = None

        self.setup_camera_tab()
        self.setup_pacientes_tab()
        self.setup_sim_tab()
        self.setup_stats_tab()
        self.setup_logs_tab()
        self.update_frame()

    # =========================
    # Cámara
    # =========================
    def setup_camera_tab(self):
        self.cam_label = tk.Label(self.tab_cam)
        self.cam_label.pack()
        tk.Button(self.tab_cam, text="Capturar Foto", command=self.capturar_foto).pack(pady=10)

    def capturar_foto(self):
        ret, frame = self.cap.read()
        if ret:
            filename = filedialog.asksaveasfilename(defaultextension=".png")
            if filename:
                cv2.imwrite(filename, frame)
                messagebox.showinfo("Éxito", f"Foto guardada: {filename}")

    # =========================
    # Pacientes
    # =========================
    def setup_pacientes_tab(self):
        frame = tk.Frame(self.tab_pac)
        frame.pack(pady=10)
        tk.Label(frame, text="Nombre").grid(row=0,column=0)
        tk.Label(frame, text="Edad").grid(row=1,column=0)
        tk.Label(frame, text="Diagnóstico").grid(row=2,column=0)
        self.entry_nombre = tk.Entry(frame)
        self.entry_edad = tk.Entry(frame)
        self.entry_diag = tk.Entry(frame)
        self.entry_nombre.grid(row=0,column=1)
        self.entry_edad.grid(row=1,column=1)
        self.entry_diag.grid(row=2,column=1)
        tk.Button(frame,text="Agregar",command=self.agregar_paciente).grid(row=3,column=0,columnspan=2,pady=5)
        tk.Button(frame,text="Actualizar",command=self.mostrar_pacientes).grid(row=4,column=0,columnspan=2,pady=5)
        tk.Button(frame,text="Exportar Excel",command=self.exportar_excel).grid(row=5,column=0,columnspan=2,pady=5)
        self.listbox_pac = tk.Listbox(self.tab_pac,width=100)
        self.listbox_pac.pack(pady=10)
        self.mostrar_pacientes()

    def agregar_paciente(self):
        nombre=self.entry_nombre.get()
        edad=self.entry_edad.get()
        diag=self.entry_diag.get()
        if nombre:
            cursor.execute("INSERT INTO pacientes(nombre,edad,diagnostico) VALUES(?,?,?)",(nombre,edad,diag))
            conn.commit()
            messagebox.showinfo("Éxito","Paciente agregado")
            self.mostrar_pacientes()
        else: messagebox.showwarning("Error","Nombre obligatorio")

    def mostrar_pacientes(self):
        self.listbox_pac.delete(0,tk.END)
        cursor.execute("SELECT * FROM pacientes")
        for p in cursor.fetchall():
            self.listbox_pac.insert(tk.END,f"ID:{p[0]} | {p[1]} | {p[2]} años | {p[3]}")

    def exportar_excel(self):
        cursor.execute("SELECT * FROM pacientes")
        df=pd.DataFrame(cursor.fetchall(),columns=["ID","Nombre","Edad","Diagnóstico"])
        fname=filedialog.asksaveasfilename(defaultextension=".xlsx")
        if fname: df.to_excel(fname,index=False); messagebox.showinfo("Éxito",f"Datos exportados: {fname}")

    # =========================
    # Simulación
    # =========================
    def setup_sim_tab(self):
        self.sim_canvas=tk.Canvas(self.tab_sim,width=1100,height=600,bg="black")
        self.sim_canvas.pack()
        for i in range(5):
            obj=self.sim_canvas.create_oval(50+i*50,50,70+i*50,70,fill="red")
            self.sim_objects.append(obj)

    # =========================
    # Estadísticas
    # =========================
    def setup_stats_tab(self):
        self.stats_text=tk.Text(self.tab_stats,width=140,height=30)
        self.stats_text.pack(pady=10)

    # =========================
    # Logs
    # =========================
    def setup_logs_tab(self):
        frame=tk.Frame(self.tab_logs)
        frame.pack()
        tk.Button(frame,text="Actualizar Logs",command=self.mostrar_logs).pack()
        tk.Button(frame,text="Exportar Logs Excel",command=self.export_logs_excel).pack()
        self.listbox_logs=tk.Listbox(self.tab_logs,width=140)
        self.listbox_logs.pack(pady=10)

    def mostrar_logs(self):
        self.listbox_logs.delete(0,tk.END)
        cursor.execute("SELECT * FROM logs")
        for l in cursor.fetchall():
            self.listbox_logs.insert(tk.END,f"{l}")

    def export_logs_excel(self):
        cursor.execute("SELECT * FROM logs")
        df=pd.DataFrame(cursor.fetchall(),columns=["ID","Paciente_ID","Fecha","Pulso","Presion","Temp"])
        fname=filedialog.asksaveasfilename(defaultextension=".xlsx")
        if fname: df.to_excel(fname,index=False); messagebox.showinfo("Éxito",f"Logs exportados: {fname}")

    # =========================
    # Actualización de cámara y simulación
    # =========================
    def update_frame(self):
        ret,frame=self.cap.read()
        if ret:
            rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
            h,w,_=frame.shape
            pupil=(w//2,h//2)

            # FaceMesh seguro
            res_face=face_mesh.process(rgb)
            if res_face.multi_face_landmarks:
                f = res_face.multi_face_landmarks[0]
                right_eye = f.landmark[468]
                x=int(right_eye.x*w)
                y=int(right_eye.y*h)
                cv2.circle(frame,(x,y),5,(0,255,0),-1)
                pupil=(x,y)

            # Manos
            res_h=hands.process(rgb)
            if res_h.multi_hand_landmarks:
                hnd = res_h.multi_hand_landmarks[0]
                x_idx=int(hnd.landmark[8].x*w)
                y_idx=int(hnd.landmark[8].y*h)
                cv2.circle(frame,(x_idx,y_idx),5,(255,0,0),-1)
                for i,obj in enumerate(self.sim_objects):
                    self.sim_canvas.coords(obj,x_idx+i*20-10,y_idx-10,x_idx+i*20+10,y_idx+10)
            else:
                for i,obj in enumerate(self.sim_objects):
                    self.sim_canvas.coords(obj,pupil[0]+i*20-10,pupil[1]-10,pupil[0]+i*20+10,pupil[1]+10)

            # Mostrar cámara
            img=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
            imgtk=ImageTk.PhotoImage(img)
            self.cam_label.imgtk=imgtk
            self.cam_label.configure(image=imgtk)

            # Signos vitales simulados
            pulso=random.randint(60,100)
            presion=random.randint(110,140)
            temp=round(random.uniform(36.5,37.5),1)
            self.stats_text.delete("1.0",tk.END)
            self.stats_text.insert(tk.END,f"Pulso: {pulso} bpm\nPresión: {presion} mmHg\nTemp: {temp} °C\nPupila: {pupil}\nManos detectadas: {len(res_h.multi_hand_landmarks) if res_h.multi_hand_landmarks else 0}\nObjetos simulados: {len(self.sim_objects)}")

            # Guardar logs
            if self.paciente_actual:
                cursor.execute("INSERT INTO logs(paciente_id,fecha,pulso,presion,temperatura) VALUES(?,?,?,?,?)",
                               (self.paciente_actual,datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),pulso,presion,temp))
                conn.commit()

        self.root.after(30,self.update_frame)

root=tk.Tk()
app=VitaSafe(root)
root.mainloop()
