import winsound
import time
import math
import threading
import tkinter as tk

class BlackHoleSimWithBeep:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Simulador de agujero negro con sonido generado en tiempo real")
        self.width = 600
        self.height = 600
        self.canvas = tk.Canvas(self.root, width=self.width, height=self.height, bg='black')
        self.canvas.pack()

        self.center_x = self.width // 2
        self.center_y = self.height // 2
        self.radius = 200

        self.num_particles = 40
        self.particles = []
        for i in range(self.num_particles):
            angle = 2 * math.pi * i / self.num_particles
            self.particles.append({'angle': angle, 'radius': self.radius, 'size': 4})

        self.running = True

        # Hilo para el sonido generado en tiempo real
        threading.Thread(target=self.sound_loop, daemon=True).start()

        self.animate()

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.mainloop()

    def sound_loop(self):
        # Modula la frecuencia entre 400 y 800 Hz simulando distorsión
        t_start = time.time()
        while self.running:
            t = time.time() - t_start
            freq = int(600 + 200 * math.sin(5 * t))  # frecuencia modulada
            duration = 50  # ms
            winsound.Beep(freq, duration)
            # pausa muy corta para no bloquear la animación

    def animate(self):
        self.canvas.delete("all")

        # Agujero negro: círculo central negro con borde naranja
        self.canvas.create_oval(self.center_x - 50, self.center_y - 50,
                                self.center_x + 50, self.center_y + 50,
                                fill='black', outline='orange', width=4)

        # Anillos luminosos alrededor, con pulsos dinámicos
        for r in range(60, 90, 5):
            color_intensity = int(255 * (1 + math.sin(time.time() * 5 + r)) / 2)
            color = f'#{color_intensity:02x}{int(color_intensity*0.6):02x}00'
            self.canvas.create_oval(self.center_x - r, self.center_y - r,
                                    self.center_x + r, self.center_y + r,
                                    outline=color, width=3)

        # Partículas girando en órbitas elípticas simulando atrapadas
        for p in self.particles:
            p['angle'] += 0.02 + 0.005 * math.sin(time.time() + p['angle'] * 10)
            x = self.center_x + p['radius'] * math.cos(p['angle'])
            y = self.center_y + p['radius'] * math.sin(p['angle']) * 0.6

            size = 3 + 2 * (0.5 + 0.5 * math.sin(p['angle'] * 5 + time.time()))
            p['size'] = size

            # Luz amarilla que simula curvatura y brillo
            self.canvas.create_oval(x - size, y - size, x + size, y + size,
                                    fill='yellow', outline='')

        if self.running:
            self.root.after(16, self.animate)

    def close(self):
        self.running = False
        self.root.destroy()

if __name__ == "__main__":
    BlackHoleSimWithBeep()
