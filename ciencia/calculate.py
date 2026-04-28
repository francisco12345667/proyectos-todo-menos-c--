import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import math
import time

MATH_FUNCS = {
    'sin': math.sin,
    'cos': math.cos,
    'tan': math.tan,
    'sinh': math.sinh,
    'cosh': math.cosh,
    'tanh': math.tanh,
    'log': math.log,
    'log10': math.log10,
    'sqrt': math.sqrt,
    'exp': math.exp,
    'pi': math.pi,
    'e': math.e,
    'abs': abs,
    'pow': pow,
    'factorial': math.factorial,
    'comb': math.comb if hasattr(math, 'comb') else lambda n,k: 1,
    'perm': math.perm if hasattr(math, 'perm') else lambda n,k: 1,
}

def deg_to_rad(angle, rad_mode):
    return angle if rad_mode else math.radians(angle)

class Calculator(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Calculadora Científica y Gráfica Completa")
        self.geometry("900x900")
        self.configure(bg="#1e1e1e")
        self.resizable(False, False)

        self.expr = tk.StringVar()
        self.result = tk.StringVar()
        self.history = []

        self.graph_animating = False
        self.animation_speed = 30  # ms
        self.phase = 0
        self.rad_mode = True  # True: radianes, False: grados

        self.zoom_level = 1.0
        self.x_min, self.x_max = -10, 10
        self.y_min, self.y_max = -10, 10

        self.parametric_mode = False
        self.param_expr_x = tk.StringVar()
        self.param_expr_y = tk.StringVar()

        self.create_widgets()
        self.bind_shortcuts()

    def create_widgets(self):
        style = ttk.Style(self)
        style.configure('TEntry', foreground="#eee", fieldbackground="#333", font=("Consolas", 20))
        style.configure('TLabel', foreground="#6f9", background="#1e1e1e", font=("Consolas", 18))
        style.configure('TButton', font=("Consolas", 13), padding=5)

        # Expresión
        ttk.Label(self, text="Expresión (en x):").pack(anchor='w', padx=15, pady=3)
        self.entry = ttk.Entry(self, textvariable=self.expr)
        self.entry.pack(fill='x', padx=15, pady=3)

        # Modo paramétrico
        param_frame = ttk.Frame(self)
        param_frame.pack(fill='x', padx=15, pady=5)
        self.chk_param = tk.IntVar()
        ttk.Checkbutton(param_frame, text="Modo Paramétrico (t):", variable=self.chk_param,
                        command=self.toggle_param_mode).pack(side='left')

        ttk.Label(param_frame, text="x(t):").pack(side='left', padx=(10, 2))
        self.param_x_entry = ttk.Entry(param_frame, textvariable=self.param_expr_x, width=20, state='disabled')
        self.param_x_entry.pack(side='left', padx=2)

        ttk.Label(param_frame, text="y(t):").pack(side='left', padx=(10, 2))
        self.param_y_entry = ttk.Entry(param_frame, textvariable=self.param_expr_y, width=20, state='disabled')
        self.param_y_entry.pack(side='left', padx=2)

        # Resultado
        ttk.Label(self, text="Resultado:").pack(anchor='w', padx=15, pady=2)
        self.lbl_result = ttk.Label(self, textvariable=self.result, anchor='e')
        self.lbl_result.pack(fill='x', padx=15)

        # Historial
        hist_frame = ttk.Frame(self)
        hist_frame.pack(fill='both', expand=False, padx=15, pady=5)
        ttk.Label(hist_frame, text="Historial:").pack(anchor='w')
        self.hist_listbox = tk.Listbox(hist_frame, height=6, bg="#222", fg="#afa", font=("Consolas", 14))
        self.hist_listbox.pack(fill='x')
        self.hist_listbox.bind('<Double-Button-1>', self.use_history)

        # Botones
        buttons_frame = ttk.Frame(self)
        buttons_frame.pack(padx=15, pady=10)

        buttons = [
            '7', '8', '9', '/', 'sin',
            '4', '5', '6', '*', 'cos',
            '1', '2', '3', '-', 'tan',
            '0', '.', '(', ')', '+',
            'pi', 'e', 'sqrt', '^', 'log',
            'sinh', 'cosh', 'tanh', 'factorial', 'exp',
            'comb', 'perm', 'abs', 'C', 'Del',
            '=', 'Graf', 'Anim', 'Stop', 'Zoom+',
            'Zoom-', 'ResetZoom', 'GuardarGraf', 'GuardarHist',
            'Grados', 'Radianes', 'Vel+','Vel-'
        ]

        r = 0
        c = 0
        for b in buttons:
            action = lambda x=b: self.on_button_click(x)
            btn = ttk.Button(buttons_frame, text=b, command=action, width=8)
            btn.grid(row=r, column=c, padx=3, pady=3)
            c += 1
            if c > 6:
                c = 0
                r += 1

        # Canvas para gráfica
        self.canvas = tk.Canvas(self, bg="black", height=400, width=880)
        self.canvas.pack(pady=10)

    def bind_shortcuts(self):
        self.bind('<Return>', lambda e: self.calculate_expression())
        self.bind('<Delete>', lambda e: self.expr.set(''))
        self.bind('<BackSpace>', lambda e: self.expr.set(self.expr.get()[:-1]))

    def toggle_param_mode(self):
        enabled = self.chk_param.get() == 1
        self.parametric_mode = enabled
        state = 'normal' if enabled else 'disabled'
        self.param_x_entry.config(state=state)
        self.param_y_entry.config(state=state)

    def on_button_click(self, label):
        if label == 'C':
            self.expr.set('')
            self.result.set('')
            self.param_expr_x.set('')
            self.param_expr_y.set('')
            self.stop_animation()
            self.canvas.delete("all")
        elif label == 'Del':
            if self.parametric_mode:
                # Borrar de expr x(t) o y(t)
                if self.param_x_entry.focus_get() == self.param_x_entry:
                    self.param_expr_x.set(self.param_expr_x.get()[:-1])
                elif self.param_y_entry.focus_get() == self.param_y_entry:
                    self.param_expr_y.set(self.param_expr_y.get()[:-1])
                else:
                    self.expr.set(self.expr.get()[:-1])
            else:
                self.expr.set(self.expr.get()[:-1])
        elif label == '=':
            self.calculate_expression()
        elif label == 'Graf':
            self.stop_animation()
            self.plot_graph(animate=False)
        elif label == 'Anim':
            self.start_animation()
        elif label == 'Stop':
            self.stop_animation()
        elif label == 'Zoom+':
            self.change_zoom(0.8)
        elif label == 'Zoom-':
            self.change_zoom(1.25)
        elif label == 'ResetZoom':
            self.reset_zoom()
        elif label == 'GuardarGraf':
            self.save_graph_image()
        elif label == 'GuardarHist':
            self.save_history()
        elif label == 'Grados':
            self.rad_mode = False
            messagebox.showinfo("Modo Ángulo", "Modo cambiado a Grados")
        elif label == 'Radianes':
            self.rad_mode = True
            messagebox.showinfo("Modo Ángulo", "Modo cambiado a Radianes")
        elif label == 'Vel+':
            self.change_animation_speed(faster=True)
        elif label == 'Vel-':
            self.change_animation_speed(faster=False)
        else:
            # Para potencias usar **
            text_target = None
            if self.parametric_mode:
                # Insertar en el campo con foco o expr general
                if self.param_x_entry.focus_get() == self.param_x_entry:
                    text_target = self.param_expr_x
                elif self.param_y_entry.focus_get() == self.param_y_entry:
                    text_target = self.param_expr_y
                else:
                    text_target = self.expr
            else:
                text_target = self.expr

            val = label
            if val == '^':
                val = '**'
            elif val == 'pi':
                val = 'pi'
            elif val == 'e':
                val = 'e'
            elif val == 'sqrt':
                val = 'sqrt('

            text_target.set(text_target.get() + val)

    def safe_eval(self, expr, var=None):
        local_vars = MATH_FUNCS.copy()
        local_vars['rad'] = math.radians
        local_vars['deg'] = math.degrees

        # Sobrescribir sin, cos, tan según modo radianes o grados
        if not self.rad_mode:
            local_vars['sin'] = lambda x: math.sin(math.radians(x))
            local_vars['cos'] = lambda x: math.cos(math.radians(x))
            local_vars['tan'] = lambda x: math.tan(math.radians(x))
            local_vars['sinh'] = lambda x: math.sinh(math.radians(x))
            local_vars['cosh'] = lambda x: math.cosh(math.radians(x))
            local_vars['tanh'] = lambda x: math.tanh(math.radians(x))
        else:
            # modo radianes normal
            pass

        if var is not None:
            local_vars['x'] = var
            local_vars['t'] = var
        return eval(expr, {"__builtins__": None}, local_vars)

    def calculate_expression(self):
        expr = self.expr.get()
        try:
            res = self.safe_eval(expr)
            self.result.set(str(res))
            self.add_history(expr)
        except Exception as e:
            self.result.set("Error: " + str(e))

    def add_history(self, expr):
        if expr and expr not in self.history:
            self.history.append(expr)
            self.hist_listbox.insert(tk.END, expr)

    def use_history(self, event):
        selection = self.hist_listbox.curselection()
        if selection:
            expr = self.hist_listbox.get(selection[0])
            if self.parametric_mode:
                # En modo paramétrico, pregunta qué campo llenar
                ans = messagebox.askquestion("Usar en", "¿Quieres usar esta expresión en x(t)?\nNo para y(t).")
                if ans == 'yes':
                    self.param_expr_x.set(expr)
                else:
                    self.param_expr_y.set(expr)
            else:
                self.expr.set(expr)

    def plot_graph(self, animate=False):
        self.canvas.delete("all")

        width = int(self.canvas['width'])
        height = int(self.canvas['height'])

        # Escala con zoom
        x_min, x_max = self.x_min * self.zoom_level, self.x_max * self.zoom_level
        y_min, y_max = self.y_min * self.zoom_level, self.y_max * self.zoom_level
        scale_x = width / (x_max - x_min)
        scale_y = height / (y_max - y_min)

        # Dibujar ejes
        self.draw_axes(width, height, x_min, x_max, y_min, y_max, scale_x, scale_y)

        if self.parametric_mode:
            expr_x = self.param_expr_x.get()
            expr_y = self.param_expr_y.get()
            if not expr_x or not expr_y:
                self.result.set("Para modo paramétrico, x(t) y y(t) deben estar completos.")
                return

            if animate:
                self.graph_animating = True
                self.phase = 0
                def anim_step():
                    if not self.graph_animating:
                        return
                    self.canvas.delete("func")
                    points = []
                    tmin, tmax = x_min, x_max
                    step_t = (tmax - tmin) / width
                    for px in range(width):
                        t = tmin + px * step_t + self.phase
                        try:
                            x = self.safe_eval(expr_x, t)
                            y = self.safe_eval(expr_y, t)
                            if not all(isinstance(v, (int, float)) for v in (x, y)):
                                x, y = 0,0
                        except:
                            x, y = 0, 0
                        cx = (x - x_min)*scale_x
                        cy = height - (y - y_min)*scale_y
                        points.append((cx, cy))
                    for i in range(1, len(points)):
                        self.canvas.create_line(points[i-1][0], points[i-1][1], points[i][0], points[i][1], fill="#00ff00", tags="func")
                    self.phase += 0.1
                    self.after(self.animation_speed, anim_step)
                anim_step()
            else:
                points = []
                tmin, tmax = x_min, x_max
                step_t = (tmax - tmin) / width
                for px in range(width):
                    t = tmin + px * step_t
                    try:
                        x = self.safe_eval(expr_x, t)
                        y = self.safe_eval(expr_y, t)
                        if not all(isinstance(v, (int, float)) for v in (x, y)):
                            x, y = 0, 0
                    except:
                        x, y = 0, 0
                    cx = (x - x_min)*scale_x
                    cy = height - (y - y_min)*scale_y
                    points.append((cx, cy))
                for i in range(1, len(points)):
                    self.canvas.create_line(points[i-1][0], points[i-1][1], points[i][0], points[i][1], fill="#00ff00", tags="func")
        else:
            expr = self.expr.get()
            if not expr:
                return
            points = []
            step_x = (x_max - x_min) / width
            for px in range(width):
                x = x_min + px * step_x
                try:
                    y = self.safe_eval(expr, x)
                    if not isinstance(y, (int, float)):
                        y = 0
                except:
                    y = 0
                cx = (x - x_min)*scale_x
                cy = height - (y - y_min)*scale_y
                points.append((cx, cy))
            for i in range(1, len(points)):
                self.canvas.create_line(points[i-1][0], points[i-1][1], points[i][0], points[i][1], fill="#00ff00", tags="func")

    def draw_axes(self, w, h, x_min, x_max, y_min, y_max, scale_x, scale_y):
        # Eje X
        zero_y = h - (0 - y_min)*scale_y
        self.canvas.create_line(0, zero_y, w, zero_y, fill="#888")
        # Eje Y
        zero_x = (0 - x_min)*scale_x
        self.canvas.create_line(zero_x, 0, zero_x, h, fill="#888")

        # Marcas X
        for i in range(math.ceil(x_min), math.floor(x_max)+1):
            x_pos = (i - x_min)*scale_x
            self.canvas.create_line(x_pos, zero_y-5, x_pos, zero_y+5, fill="#888")
            self.canvas.create_text(x_pos, zero_y+15, text=str(i), fill="#888", font=("Consolas", 10))

        # Marcas Y
        for j in range(math.ceil(y_min), math.floor(y_max)+1):
            y_pos = h - (j - y_min)*scale_y
            self.canvas.create_line(zero_x-5, y_pos, zero_x+5, y_pos, fill="#888")
            if j != 0:
                self.canvas.create_text(zero_x-15, y_pos, text=str(j), fill="#888", font=("Consolas", 10))

    def start_animation(self):
        if self.graph_animating:
            return
        self.graph_animating = True
        self.plot_graph(animate=True)

    def stop_animation(self):
        self.graph_animating = False

    def change_zoom(self, factor):
        self.zoom_level *= factor
        self.plot_graph(animate=False)

    def reset_zoom(self):
        self.zoom_level = 1.0
        self.plot_graph(animate=False)

    def change_animation_speed(self, faster=True):
        if faster:
            self.animation_speed = max(10, self.animation_speed - 10)
        else:
            self.animation_speed = min(1000, self.animation_speed + 10)
        messagebox.showinfo("Velocidad Animación", f"Velocidad: {self.animation_speed} ms por frame")

    def save_graph_image(self):
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            messagebox.showerror("Error", "PIL (Pillow) no está instalado. Instale con 'pip install pillow'")
            return

        width = int(self.canvas['width'])
        height = int(self.canvas['height'])
        postscript = self.canvas.postscript(colormode='color')
        img = Image.open(io.BytesIO(postscript.encode('utf-8')))
        save_path = filedialog.asksaveasfilename(defaultextension=".png",
                                                 filetypes=[("PNG", "*.png")])
        if save_path:
            img.save(save_path)
            messagebox.showinfo("Guardado", f"Gráfico guardado en:\n{save_path}")

    def save_history(self):
        save_path = filedialog.asksaveasfilename(defaultextension=".txt",
                                                 filetypes=[("Texto", "*.txt")])
        if save_path:
            with open(save_path, 'w', encoding='utf-8') as f:
                for item in self.history:
                    f.write(item + '\n')
            messagebox.showinfo("Guardado", f"Historial guardado en:\n{save_path}")


if __name__ == "__main__":
    app = Calculator()
    app.mainloop()
