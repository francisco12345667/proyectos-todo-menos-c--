
import tkinter as tk
from tkinter import simpledialog, messagebox, filedialog
from PIL import Image, ImageDraw
import json

class PlanoArquitectonico:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador de Planos Arquitectónicos")
        self.root.geometry("1200x800")
        self.root.configure(bg="black")

        self.canvas = tk.Canvas(root, width=900, height=650, bg="black", highlightthickness=0)
        self.canvas.pack(padx=20, pady=10, side="left")

        self.canvas_3d = tk.Canvas(root, width=260, height=650, bg="gray15", highlightthickness=0)
        self.canvas_3d.pack(padx=10, pady=10, side="right")

        self.pisos = {"Piso 1": []}
        self.piso_actual = "Piso 1"

        self.menu()

        self.dragging_item = None
        self.dragging_offset = (0, 0)

        self.canvas.bind("<ButtonPress-1>", self.iniciar_arrastre)
        self.canvas.bind("<B1-Motion>", self.mover_elemento)
        self.canvas.bind("<ButtonRelease-1>", self.soltar_elemento)

        self.redibujar()

    def menu(self):
        frame = tk.Frame(self.root, bg="black")
        frame.pack()

        tk.Button(frame, text="➕ Agregar Habitación", command=self.agregar_habitacion).pack(side="left", padx=5)
        tk.Button(frame, text="🚪 Agregar Puerta/Ventana", command=self.agregar_puerta_ventana).pack(side="left", padx=5)
        tk.Button(frame, text="🛋️ Agregar Mueble", command=self.agregar_mueble).pack(side="left", padx=5)
        tk.Button(frame, text="💾 Guardar", command=self.guardar).pack(side="left", padx=5)
        tk.Button(frame, text="📂 Abrir", command=self.abrir).pack(side="left", padx=5)
        tk.Button(frame, text="📷 Exportar Imagen", command=self.exportar_imagen).pack(side="left", padx=5)
        tk.Button(frame, text="🧱 Nuevo Piso", command=self.agregar_piso).pack(side="left", padx=5)
        tk.Button(frame, text="🔄 Cambiar Piso", command=self.cambiar_piso).pack(side="left", padx=5)

    def agregar_habitacion(self):
        nombre = simpledialog.askstring("Nombre", "Nombre de la habitación:")
        try:
            x = int(simpledialog.askstring("X", "Coordenada X:"))
            y = int(simpledialog.askstring("Y", "Coordenada Y:"))
            ancho = int(simpledialog.askstring("Ancho", "Ancho en píxeles:"))
            alto = int(simpledialog.askstring("Alto", "Alto en píxeles:"))
        except:
            return
        self.pisos[self.piso_actual].append({"tipo": "habitacion", "x": x, "y": y, "ancho": ancho, "alto": alto, "nombre": nombre})
        self.redibujar()

    def agregar_puerta_ventana(self):
        tipo = simpledialog.askstring("Tipo", "Tipo (puerta/ventana):")
        x = int(simpledialog.askstring("X", "Coordenada X:"))
        y = int(simpledialog.askstring("Y", "Coordenada Y:"))
        self.pisos[self.piso_actual].append({"tipo": tipo, "x": x, "y": y})
        self.redibujar()

    def agregar_mueble(self):
        nombre = simpledialog.askstring("Nombre", "Nombre del mueble:")
        x = int(simpledialog.askstring("X", "Coordenada X:"))
        y = int(simpledialog.askstring("Y", "Coordenada Y:"))
        self.pisos[self.piso_actual].append({"tipo": "mueble", "x": x, "y": y, "nombre": nombre})
        self.redibujar()

    def redibujar(self):
        self.canvas.delete("all")
        self.dibujar_escala()
        for item in self.pisos[self.piso_actual]:
            x, y = item["x"], item["y"]
            if item["tipo"] == "habitacion":
                ancho, alto = item["ancho"], item["alto"]
                self.canvas.create_rectangle(x, y, x+ancho, y+alto, outline="cyan", width=3, tags=("draggable",))
                self.canvas.create_text(x+ancho//2, y+alto//2, text=item["nombre"], fill="white")
            elif item["tipo"] == "puerta":
                self.canvas.create_rectangle(x, y, x+20, y+5, fill="brown", tags=("draggable",))
            elif item["tipo"] == "ventana":
                self.canvas.create_rectangle(x, y, x+20, y+5, fill="skyblue", tags=("draggable",))
            elif item["tipo"] == "mueble":
                self.canvas.create_oval(x, y, x+30, y+30, fill="gray", tags=("draggable",))
                self.canvas.create_text(x+15, y+15, text=item["nombre"], fill="white", font=("Arial", 6))
        self.dibujar_3d()

    def dibujar_escala(self):
        for i in range(0, 901, 50):
            self.canvas.create_line(i, 0, i, 10, fill="white")
            self.canvas.create_text(i, 20, text=str(i), fill="white", font=("Arial", 8))
        for j in range(0, 651, 50):
            self.canvas.create_line(0, j, 10, j, fill="white")
            self.canvas.create_text(25, j, text=str(j), fill="white", font=("Arial", 8))

    def exportar_imagen(self):
        archivo = filedialog.asksaveasfilename(defaultextension=".png")
        if not archivo:
            return
        img = Image.new("RGB", (900, 650), "black")
        draw = ImageDraw.Draw(img)
        for item in self.pisos[self.piso_actual]:
            x, y = item["x"], item["y"]
            if item["tipo"] == "habitacion":
                draw.rectangle([x, y, x+item["ancho"], y+item["alto"]], outline="cyan")
                draw.text((x+5, y+5), item["nombre"], fill="white")
            elif item["tipo"] == "puerta":
                draw.rectangle([x, y, x+20, y+5], fill="brown")
            elif item["tipo"] == "ventana":
                draw.rectangle([x, y, x+20, y+5], fill="skyblue")
            elif item["tipo"] == "mueble":
                draw.ellipse([x, y, x+30, y+30], fill="gray")
        img.save(archivo)
        messagebox.showinfo("Guardado", "Plano exportado como imagen.")

    def guardar(self):
        archivo = filedialog.asksaveasfilename(defaultextension=".json")
        if archivo:
            with open(archivo, "w") as f:
                json.dump(self.pisos, f)
            messagebox.showinfo("Guardado", "Proyecto guardado correctamente.")

    def abrir(self):
        archivo = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if archivo:
            with open(archivo, "r") as f:
                self.pisos = json.load(f)
            self.piso_actual = list(self.pisos.keys())[0]
            self.redibujar()

    def agregar_piso(self):
        nombre = simpledialog.askstring("Piso", "Nombre del nuevo piso:")
        if nombre and nombre not in self.pisos:
            self.pisos[nombre] = []
            self.piso_actual = nombre
            self.redibujar()

    def cambiar_piso(self):
        pisos = list(self.pisos.keys())
        piso = simpledialog.askstring("Cambiar Piso", f"Disponible: {', '.join(pisos)}")
        if piso in self.pisos:
            self.piso_actual = piso
            self.redibujar()

    def iniciar_arrastre(self, event):
        self.dragging_item = self.canvas.find_closest(event.x, event.y)[0]
        self.dragging_offset = (event.x, event.y)

    def mover_elemento(self, event):
        if self.dragging_item:
            dx = event.x - self.dragging_offset[0]
            dy = event.y - self.dragging_offset[1]
            self.canvas.move(self.dragging_item, dx, dy)
            self.dragging_offset = (event.x, event.y)

    def soltar_elemento(self, event):
        self.dragging_item = None

    def dibujar_3d(self):
        self.canvas_3d.delete("all")
        y_offset = 20
        for item in self.pisos[self.piso_actual]:
            if item["tipo"] == "habitacion":
                self.canvas_3d.create_rectangle(40, y_offset, 240, y_offset+40, fill="cyan", outline="white")
                self.canvas_3d.create_text(140, y_offset+20, text=item["nombre"], fill="black")
                y_offset += 50

if __name__ == "__main__":
    root = tk.Tk()
    app = PlanoArquitectonico(root)
    root.mainloop()
