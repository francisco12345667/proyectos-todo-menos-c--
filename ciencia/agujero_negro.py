import tkinter as tk
import math
import time
import threading
import winsound
import random

class HawkingRadiationSim:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Simulación de Agujero Negro con Radiación de Hawking")
        self.width = 700
        self.height = 700
        self.canvas = tk.Canvas(self.root, width=self.width, height=self.height, bg='black')
        self.canvas.pack()

        self.center_x = self.width // 2
        self.center_y = self.height // 2
        self.radius = 100  # Horizonte de eventos

        self.num_particles = 30
        self.particles = []
        for i in range(self.num_particles):
            angle = 2 * math.pi * i / self.num_particles
            self.particles.append({'angle': angle, 'radius': self.radius * 2, 'size': 4})

        self.hawking_pairs = []  # partículas parejas para radiación de Hawking

        self.running = True

        threading.Thread(target=self.sound_loop, daemon=True).start()

        self.root.after(0, self.animate)
        self.root.after(1000, self.generate_hawking_pair)  # Iniciar generación de pares

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.mainloop()

    def sound_loop(self):
        t_start = time.time()
        while self.running:
            t = time.time() - t_start
            freq = int(600 + 200 * math.sin(5 * t))
            duration = 50
            winsound.Beep(freq, duration)

    def generate_hawking_pair(self):
        # Generar una pareja de partículas cerca del horizonte
        angle = random.uniform(0, 2*math.pi)
        distance = self.radius + 5  # justo fuera del horizonte
        size = 3

        # Partícula que caerá hacia adentro
        inward = {'angle': angle,
                  'radius': distance,
                  'size': size,
                  'speed': -1.5,
                  'alpha': 1.0,
                  'type': 'inward'}

        # Partícula que escapa (radiación de Hawking)
        outward = {'angle': angle + math.pi,  # opuesta
                   'radius': distance,
                   'size': size,
                   'speed': 1.5,
                   'alpha': 1.0,
                   'type': 'outward'}

        self.hawking_pairs.append(inward)
        self.hawking_pairs.append(outward)

        if self.running:
            # Cada 1 segundo genera otro par
            self.root.after(1000, self.generate_hawking_pair)

    def animate(self):
        self.canvas.delete("all")

        # Horizonte de eventos - círculo negro con borde naranja
        self.canvas.create_oval(self.center_x - self.radius, self.center_y - self.radius,
                                self.center_x + self.radius, self.center_y + self.radius,
                                fill='black', outline='orange', width=5)

        # Anillos luminosos alrededor
        for r in range(self.radius + 20, self.radius + 50, 7):
            color_intensity = int(255 * (1 + math.sin(time.time() * 5 + r)) / 2)
            color = f'#{color_intensity:02x}{int(color_intensity*0.6):02x}00'
            self.canvas.create_oval(self.center_x - r, self.center_y - r,
                                    self.center_x + r, self.center_y + r,
                                    outline=color, width=3)

        # Partículas orbitando (simulando materia atrapada)
        for p in self.particles:
            p['angle'] += 0.015 + 0.004 * math.sin(time.time() + p['angle'] * 10)
            x = self.center_x + p['radius'] * math.cos(p['angle'])
            y = self.center_y + p['radius'] * math.sin(p['angle']) * 0.6

            size = 3 + 1.5 * (0.5 + 0.5 * math.sin(p['angle'] * 5 + time.time()))
            p['size'] = size

            self.canvas.create_oval(x - size, y - size, x + size, y + size,
                                    fill='yellow', outline='')

        # Animar partículas Hawking
        to_remove = []
        for i, particle in enumerate(self.hawking_pairs):
            # Actualizar posición
            particle['radius'] += particle['speed']
            # Reducir alpha si es outward para efecto desvanecerse
            if particle['type'] == 'outward':
                particle['alpha'] -= 0.02
            # Si la partícula se ha hundido demasiado o desaparecido, remover
            if particle['radius'] < 0 or particle['alpha'] <= 0:
                to_remove.append(i)
                continue

            # Coordenadas
            x = self.center_x + particle['radius'] * math.cos(particle['angle'])
            y = self.center_y + particle['radius'] * math.sin(particle['angle']) * 0.6

            size = particle['size']
            alpha = int(255 * max(0, min(1, particle['alpha'])))

            # Color según tipo y transparencia
            if particle['type'] == 'inward':
                color = f'#ff3300{alpha:02x}'  # rojo intenso sin transparencia en tkinter no funciona alfa, ignorar
                fill_color = 'red'
            else:
                # Amarillo que se desvanece
                fill_color = f'#{alpha:02x}{alpha:02x}00'

            # Tkinter no soporta transparencia directa, simulamos con colores sólidos
            self.canvas.create_oval(x - size, y - size, x + size, y + size,
                                    fill=fill_color, outline='')

        # Eliminar partículas viejas
        for i in reversed(to_remove):
            del self.hawking_pairs[i]

        if self.running:
            self.root.after(30, self.animate)

    def close(self):
        self.running = False
        self.root.destroy()

if __name__ == "__main__":
    HawkingRadiationSim()
