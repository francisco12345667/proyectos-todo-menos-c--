from tkinter import Tk, Frame, Canvas, Text, BOTH
from math import cos, sin
from random import randint
import numpy as np

# ================= LETRA =================
lyrics = [
    ("Y si te parece que yo estoy enamorado tuyo,", 1800, "❤️"),
    ("eso es un invento, intuyo, no des crédito a murmullos.", 2000, "🤫"),
    ("Porque casi nunca llamo para decir que te amo,", 1800, "☎️"),
    ("y más de una vez lo hice a un número equivocado.", 1800, "😅"),
    ("Casi nunca nadie dice que yo estoy enamorado tuyo.", 2000, "💔"),
]

colors = ["red", "green", "yellow", "cyan", "magenta", "orange"]

# ================= CORAZÓN =================
class Heart(Frame):
    def __init__(self, master):
        super().__init__(master)
        self.master = master

        self.canvas = Canvas(master, bg="black")
        self.canvas.pack(fill=BOTH, expand=True)

        self.text = Text(
            master, height=6, bg="black", fg="white",
            font=("Courier", 12), bd=0
        )
        self.text.pack(fill="x")

        self.objects = []
        self.n = 0
        self.lyric_index = 0

        self.create_objects()
        self.update_frame()
        self.show_lyrics()

    def create_objects(self):
        for _ in range(900):
            obj = self.canvas.create_text(0, 0, text="", font=("Courier", 10, "bold"))
            self.objects.append(obj)

    def draw(self, obj, char, x, y, color):
        self.canvas.itemconfig(obj, fill=color, text=char)
        self.canvas.coords(obj, x + 250, y + 80)

    def update_frame(self):
        zbuffer = [0] * 900
        maxz = 0
        chars = " .,-~:!*#$@"

        c, s = cos(self.n), sin(self.n)

        for y in np.arange(-0.5, 0.51, 0.04):
            r = 0.4 + 0.04 * (0.4 + 0.4 * sin(self.n * 6 + y * 2)) ** 8
            for x in np.arange(-0.5, 0.51, 0.04):
                z = -x**2 - (1.2*y - abs(x)*2/3)**2 + r**2
                if z > 0:
                    z = (z**0.5) / (2 - y)
                    for z2 in np.arange(-z, z*7/6, z/6):
                        ax = x*c - z2*s
                        az = x*s + z2*c
                        p = 1 + az/2
                        px = int((ax*p + 0.5) * 30)
                        py = int((-y*p + 0.5) * 30)
                        if 0 <= px < 30 and 0 <= py < 30:
                            pos = px + py*30
                            if zbuffer[pos] <= az:
                                zbuffer[pos] = az
                                maxz = max(maxz, az)

        num = 0
        for py in range(30):
            for px in range(30):
                az = zbuffer[num]
                idx = int((az/maxz)*(len(chars)-1)) if maxz else 0
                color = "#%02x%02x%02x" % (
                    randint(150,255), randint(50,200), randint(50,200)
                )
                self.draw(self.objects[num], chars[idx], px*15, py*15, color)
                num += 1

        self.n += 0.3
        self.after(80, self.update_frame)

    # ================= LETRA EN GUI =================
    def show_lyrics(self):
        if self.lyric_index >= len(lyrics):
            return

        line, delay, emoji = lyrics[self.lyric_index]
        color = colors[self.lyric_index % len(colors)]
        self.text.insert("end", "\n", ())
        self.text.tag_config(color, foreground=color)

        def type_char(i=0):
            if i < len(line):
                self.text.insert("end", line[i], color)
                self.text.see("end")
                self.after(30, type_char, i+1)
            else:
                self.text.insert("end", f" {emoji}\n", color)
                self.lyric_index += 1
                self.after(delay, self.show_lyrics)

        type_char()

# ================= MAIN =================
if __name__ == "__main__":
    root = Tk()
    root.title("Heart + Lyrics")
    root.geometry("1000x650")
    Heart(root)
    root.mainloop()
