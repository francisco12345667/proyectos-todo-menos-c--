import customtkinter as ctk
from tkinter import messagebox

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

class TestFuturoAfinidad:
    def __init__(self, root):
        self.root = root
        self.root.title("¿Dónde estudiar ingeniería?")
        self.root.geometry("600x600")

        self.preguntas = [
            ("¿Qué tan importante es tu bienestar mental?", "salud_mental"),
            ("¿Qué calidad educativa esperás?", "calidad_educacion"),
            ("¿Qué tanto te importan las oportunidades laborales?", "oportunidades_laborales"),
            ("¿Qué tan importante es el bajo costo de vida?", "costo_vida"),
            ("¿Qué tanto valorás adaptarte fácilmente a la cultura?", "cultura"),
            ("¿Qué tan importante es estar cerca de tu familia?", "distancia_familia")
        ]

        self.respuestas = {}

        ctk.CTkLabel(root, text="Test para decidir tu país ideal", font=("Arial", 22, "bold")).pack(pady=20)

        self.sliders_frame = ctk.CTkFrame(root)
        self.sliders_frame.pack(pady=10, padx=10, fill="both", expand=True)

        for texto, clave in self.preguntas:
            ctk.CTkLabel(self.sliders_frame, text=texto, anchor="w").pack(anchor="w", padx=10)
            slider = ctk.CTkSlider(self.sliders_frame, from_=0, to=10, number_of_steps=10,
                                   command=lambda val, k=clave: self.guardar_respuesta(k, val))
            slider.set(5)
            slider.pack(fill="x", padx=10, pady=5)

        ctk.CTkButton(root, text="Obtener recomendación", command=self.mostrar_resultado).pack(pady=15)

        self.resultado_label = ctk.CTkLabel(root, text="", font=("Arial", 16))
        self.resultado_label.pack(pady=10)

    def guardar_respuesta(self, clave, valor):
        self.respuestas[clave] = int(float(valor))

    def mostrar_resultado(self):
        if len(self.respuestas) < len(self.preguntas):
            messagebox.showwarning("Incompleto", "Responde todas las preguntas.")
            return

        r = self.respuestas

        perfil_paises = {
            "Argentina": {"salud_mental": 6, "calidad_educacion": 8, "oportunidades_laborales": 6, "costo_vida": 7, "cultura": 8, "distancia_familia": 7},
            "Panamá": {"salud_mental": 7, "calidad_educacion": 7, "oportunidades_laborales": 8, "costo_vida": 6, "cultura": 6, "distancia_familia": 9},
            "España": {"salud_mental": 8, "calidad_educacion": 9, "oportunidades_laborales": 8, "costo_vida": 5, "cultura": 9, "distancia_familia": 5},
            "Estados Unidos": {"salud_mental": 5, "calidad_educacion": 10, "oportunidades_laborales": 10, "costo_vida": 3, "cultura": 5, "distancia_familia": 3},
            "Nicaragua": {"salud_mental": 9, "calidad_educacion": 5, "oportunidades_laborales": 4, "costo_vida": 9, "cultura": 8, "distancia_familia": 10}
        }

        puntajes = {}
        for pais, factores in perfil_paises.items():
            total = 0
            for clave, valor_usuario in r.items():
                afinidad = 10 - abs(valor_usuario - factores[clave])  # mientras más cerca estén, mayor afinidad
                total += afinidad * (valor_usuario + 1)  # peso según importancia personal
            puntajes[pais] = total

        mejor_pais = max(puntajes, key=puntajes.get)
        self.resultado_label.configure(text=f"🌎 Según tus prioridades, te conviene: {mejor_pais}")

# Ejecutar app
root = ctk.CTk()
app = TestFuturoAfinidad(root)
root.mainloop()
