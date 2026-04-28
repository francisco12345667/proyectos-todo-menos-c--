from tkinter import Tk, Frame, Canvas
from math import cos, sin
from random import randint
import numpy as np

class Heart(Frame):
    def __init__(self, master):
        super().__init__(master)
        self.master = master
        
        self.canvas = Canvas(master, bg='black')
        self.canvas.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.objects = []
        self.n = 0

        self.create_objects()
        self.update_frame()

    def create_objects(self):
        for _ in range(900):
            obj = self.canvas.create_text(0, 0, text='', font=('Courier', 10, 'bold'))
            self.objects.append(obj)

    def draw(self, obj, char, x, y, color):
        self.canvas.itemconfig(obj, fill=color, text=char)
        self.canvas.coords(obj, x + 200, y + 30)

    def update_frame(self):
        zbuffer = [0] * 900
        maxz = 0
        char_set = " .,-~:!*#$@"
        
        c = cos(self.n)
        s = sin(self.n)
        
        # Fase 1: calcular valores del zbuffer
        for y in np.arange(-0.5, 0.51, 0.04):
            r = 0.4 + 0.04 * (0.4 + 0.4 * sin(self.n * 6 + y * 2)) ** 8
            for x in np.arange(-0.5, 0.51, 0.04):
                z = -x**2 - (1.2 * y - abs(x) * (2/3))**2 + r**2
                if z > 0:
                    z = (z ** 0.5) / (2 - y)
                    for z2 in np.arange(-z, z * 7 / 6, z / 6):
                        ax = x * c - z2 * s
                        az = x * s + z2 * c
                        p = 1 + az / 2

                        px = int((ax * p + 0.5) * 30)
                        py = int((-y * p + 0.5) * 30)

                        if 0 <= px < 30 and 0 <= py < 30:
                            pos = px + py * 30
                            if zbuffer[pos] <= az:
                                zbuffer[pos] = az
                                if az > maxz:
                                    maxz = az

        # Fase 2: dibujar los objetos basados en el zbuffer
        num = 0
        for py in range(30):
            for px in range(30):
                if num < len(self.objects):
                    az = zbuffer[num]
                    idx = int((az / maxz) * (len(char_set) - 1)) if maxz != 0 else 0
                    idx = max(0, min(idx, len(char_set) - 1))  # asegurar que idx esté en rango
                    color = '#{:02x}{:02x}{:02x}'.format(randint(150, 255), randint(50, 200), randint(50, 200))
                    self.draw(self.objects[num], char_set[idx], px * 15, py * 15, color)
                    num += 1

        self.n += 0.3
        self.master.after(80, self.update_frame)

if __name__ == "__main__":
    root = Tk()
    root.title('Heart Animation')
    root.geometry('1000x600')
    app = Heart(root)
    app.mainloop()
