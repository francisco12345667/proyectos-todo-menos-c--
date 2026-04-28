#!/usr/bin/env python3
"""
Mini Motor Gráfico OpenGL - single-file

Descripción:
  Un mini motor gráfico en un solo archivo Python. Usa PyQt5 + PyOpenGL para
  render 3D (si están disponibles). Provee modo fallback en Tkinter 2D si faltan
  dependencias. Interfaz en modo oscuro, cámara WASD, mouse para orbitar,
  modelos generados proceduralmente (cubo y esfera), sombreado GLSL simple,
  controles en la barra lateral: cambiar modelo, modo wireframe, reset cámara,
  demo mode.

Instalación:
  - Recomendado (pip):
      pip install PyQt5 PyOpenGL numpy
  - Opcional (si quieres mejoras):
      pip install PyOpenGL_accelerate
  - Si no puedes instalar PyQt5/OpenGL, el programa intentará correr un fallback
    simple usando Tkinter (ya incluido en Python).

Cómo ejecutar:
  python mini_motor_opengl.py
  (o) python3 mini_motor_opengl.py

Modo DEMO:
  - Ejecuta con argumento "demo" para inicializar en demo mode:
      python mini_motor_opengl.py demo

Notas:
  - Todo está auto-contenido: no usa assets externos.
  - Si faltan librerías, el programa cae a modo reducido (2D).
  - Diseñado para ser compacto y legible, con comentarios clave.
"""

import sys
import math
import time
import json
from dataclasses import dataclass
from typing import Tuple, List, Optional

DEMO_MODE = ("demo" in sys.argv)

# Try imports for preferred stack: PyQt5 + PyOpenGL + numpy
USE_GL = False
try:
    from PyQt5 import QtCore, QtGui, QtWidgets, QtOpenGL
    from OpenGL import GL
    import numpy as np
    USE_GL = True
except Exception as e:
    print("Aviso: PyQt5/PyOpenGL/numpy no disponibles o fallo import. Entrando en modo fallback 2D.")
    # print(e)
    USE_GL = False

# ----- Utility math & helpers -----
def clamp(x, a, b): return max(a, min(b, x))

@dataclass
class CameraState:
    azimuth: float = 45.0  # degrees
    elevation: float = 20.0
    distance: float = 5.0
    target: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    fov: float = 60.0

# Procedural model generation (vertices, normals, indices)
def make_cube(size=1.0):
    s = size / 2.0
    # positions and normals per face (24 verts)
    positions = [
        # +X
        (s, -s, -s), (s, -s, s), (s, s, s), (s, s, -s),
        # -X
        (-s, -s, s), (-s, -s, -s), (-s, s, -s), (-s, s, s),
        # +Y
        (-s, s, -s), (s, s, -s), (s, s, s), (-s, s, s),
        # -Y
        (-s, -s, s), (s, -s, s), (s, -s, -s), (-s, -s, -s),
        # +Z
        (-s, -s, s), (s, -s, s), (s, s, s), (-s, s, s),
        # -Z
        (s, -s, -s), (-s, -s, -s), (-s, s, -s), (s, s, -s),
    ]
    normals = [
        (1,0,0)]*4 + [(-1,0,0)]*4 + [(0,1,0)]*4 + [(0,-1,0)]*4 + [(0,0,1)]*4 + [(0,0,-1)]*4
    indices = []
    for i in range(0, 24, 4):
        indices += [i, i+1, i+2, i, i+2, i+3]
    return np.array(positions, dtype=np.float32), np.array(normals, dtype=np.float32), np.array(indices, dtype=np.uint32)

def make_uv_sphere(radius=1.0, lat_steps=16, lon_steps=32):
    verts = []
    norms = []
    inds = []
    for i in range(lat_steps+1):
        theta = math.pi * i / lat_steps
        sin_t = math.sin(theta); cos_t = math.cos(theta)
        for j in range(lon_steps+1):
            phi = 2*math.pi * j / lon_steps
            x = sin_t * math.cos(phi)
            y = cos_t
            z = sin_t * math.sin(phi)
            verts.append((radius*x, radius*y, radius*z))
            norms.append((x,y,z))
    for i in range(lat_steps):
        for j in range(lon_steps):
            a = i*(lon_steps+1) + j
            b = a + lon_steps + 1
            inds += [a, b, a+1, b, b+1, a+1]
    return np.array(verts, dtype=np.float32), np.array(norms, dtype=np.float32), np.array(inds, dtype=np.uint32)

# Simple shader sources (GLSL)
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 in_pos;
layout(location=1) in vec3 in_nrm;
uniform mat4 u_model;
uniform mat4 u_view;
uniform mat4 u_proj;
out vec3 v_pos;
out vec3 v_nrm;
void main() {
    vec4 world = u_model * vec4(in_pos, 1.0);
    v_pos = world.xyz;
    v_nrm = mat3(u_model) * in_nrm;
    gl_Position = u_proj * u_view * world;
}
"""

FRAGMENT_SHADER = """
#version 330
in vec3 v_pos;
in vec3 v_nrm;
out vec4 fragColor;
uniform vec3 u_camPos;
uniform vec3 u_lightDir;
uniform vec3 u_baseColor;
void main() {
    vec3 N = normalize(v_nrm);
    vec3 L = normalize(-u_lightDir);
    float lambert = max(dot(N, L), 0.0);
    vec3 V = normalize(u_camPos - v_pos);
    vec3 R = reflect(-L, N);
    float spec = pow(max(dot(R, V), 0.0), 16.0) * step(0.0, lambert);
    vec3 color = u_baseColor * (0.15 + 0.85*lambert) + vec3(1.0)*spec*0.6;
    fragColor = vec4(color, 1.0);
}
"""

# ----- OpenGL widget implementation (PyQt5) -----
if USE_GL:
    class GLWidget(QtOpenGL.QGLWidget):
        def __init__(self, parent=None, app_state=None):
            super().__init__(parent)
            self.app_state = app_state
            self.setMinimumSize(640, 480)
            self.timer = QtCore.QTimer()
            self.timer.timeout.connect(self.update)
            self.timer.start(16)  # ~60fps
            self.last_time = time.time()
            self.rot = 0.0
            self.wireframe = False
            self._keys = set()
            self.setFocusPolicy(QtCore.Qt.StrongFocus)
            # For mouse control
            self.last_mouse = None
            self.setMouseTracking(True)

        # PyQt expects initializeGL, paintGL, resizeGL
        def initializeGL(self):
            GL.glEnable(GL.GL_DEPTH_TEST)
            GL.glEnable(GL.GL_CULL_FACE)
            # Create shader program (simple loader)
            self.program = self._create_program(VERTEX_SHADER, FRAGMENT_SHADER)
            # Generate models
            self.models = {}
            self._setup_models()
            self.current = "cube"
            print("OpenGL initialized. GPU program compiled.")

        def _create_program(self, vs_src, fs_src):
            def compile_shader(src, kind):
                shader = GL.glCreateShader(kind)
                GL.glShaderSource(shader, src)
                GL.glCompileShader(shader)
                ok = GL.glGetShaderiv(shader, GL.GL_COMPILE_STATUS)
                if not ok:
                    err = GL.glGetShaderInfoLog(shader).decode()
                    raise RuntimeError(f"Shader compile error: {err}")
                return shader
            vs = compile_shader(vs_src, GL.GL_VERTEX_SHADER)
            fs = compile_shader(fs_src, GL.GL_FRAGMENT_SHADER)
            prog = GL.glCreateProgram()
            GL.glAttachShader(prog, vs); GL.glAttachShader(prog, fs)
            GL.glLinkProgram(prog)
            ok = GL.glGetProgramiv(prog, GL.GL_LINK_STATUS)
            if not ok:
                err = GL.glGetProgramInfoLog(prog).decode()
                raise RuntimeError(f"Program link error: {err}")
            GL.glDeleteShader(vs); GL.glDeleteShader(fs)
            return prog

        def _setup_models(self):
            # Cube
            pos, nrm, idx = make_cube(1.5)
            self.models["cube"] = self._create_vao(pos, nrm, idx)
            # Sphere
            pos, nrm, idx = make_uv_sphere(1.0, lat_steps=20, lon_steps=36)
            self.models["sphere"] = self._create_vao(pos, nrm, idx)
            # Simple pyramid
            pos = np.array([(0,1,0), (-1,-1,-1), (1,-1,-1), (1,-1,1), (-1,-1,1)], dtype=np.float32)
            nrm = np.zeros_like(pos)
            # compute normals per triangle later (simple)
            idx = np.array([0,1,2, 0,2,3, 0,3,4, 0,4,1, 1,4,3,1,3,2], dtype=np.uint32)
            # approximate normals:
            nrm = np.zeros_like(pos)
            for i in range(0, len(idx), 3):
                a,b,c = idx[i:i+3]
                v1 = pos[b]-pos[a]; v2 = pos[c]-pos[a]
                n = np.cross(v1, v2)
                for k in (a,b,c): nrm[k] += n
            nrm = np.array([tuple(n/np.linalg.norm(n) if np.linalg.norm(n)>0 else (0,1,0)) for n in nrm], dtype=np.float32)
            self.models["pyramid"] = self._create_vao(pos, nrm, idx)

        def _create_vao(self, positions, normals, indices):
            vao = GL.glGenVertexArrays(1)
            GL.glBindVertexArray(vao)
            # positions
            vbo_pos = GL.glGenBuffers(1)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo_pos)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, positions.nbytes, positions, GL.GL_STATIC_DRAW)
            GL.glEnableVertexAttribArray(0)
            GL.glVertexAttribPointer(0, 3, GL.GL_FLOAT, GL.GL_FALSE, 0, None)
            # normals
            vbo_nrm = GL.glGenBuffers(1)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo_nrm)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, normals.nbytes, normals, GL.GL_STATIC_DRAW)
            GL.glEnableVertexAttribArray(1)
            GL.glVertexAttribPointer(1, 3, GL.GL_FLOAT, GL.GL_FALSE, 0, None)
            # indices
            ebo = GL.glGenBuffers(1)
            GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, ebo)
            GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, indices.nbytes, indices, GL.GL_STATIC_DRAW)
            # store counts
            GL.glBindVertexArray(0)
            return {"vao": vao, "count": int(indices.size), "mode": GL.GL_TRIANGLES}

        def resizeGL(self, w, h):
            GL.glViewport(0, 0, w, h)

        def paintGL(self):
            now = time.time()
            dt = now - self.last_time
            self.last_time = now
            self.rot += dt * 20.0  # degrees per second
            # Camera update (WASD)
            self._process_keys(dt)
            GL.glClearColor(0.06, 0.07, 0.08, 1.0)
            GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
            GL.glUseProgram(self.program)
            # matrices
            cam = self.app_state.camera
            view = self._compute_view_matrix(cam)
            proj = self._compute_proj_matrix(cam, self.width() / max(1.0, self.height()))
            model = self._compute_model_matrix(self.rot)
            # send uniforms
            loc = GL.glGetUniformLocation
            GL.glUniformMatrix4fv(loc(self.program, "u_model"), 1, GL.GL_FALSE, model)
            GL.glUniformMatrix4fv(loc(self.program, "u_view"), 1, GL.GL_FALSE, view)
            GL.glUniformMatrix4fv(loc(self.program, "u_proj"), 1, GL.GL_FALSE, proj)
            GL.glUniform3f(loc(self.program, "u_camPos"), *(self._camera_position(cam)))
            GL.glUniform3f(loc(self.program, "u_lightDir"), 0.3, 1.0, 0.5)
            GL.glUniform3f(loc(self.program, "u_baseColor"), *self.app_state.base_color)
            # draw
            m = self.models.get(self.current)
            if m:
                GL.glBindVertexArray(m["vao"])
                if self.wireframe or self.app_state.wireframe:
                    GL.glPolygonMode(GL.GL_FRONT_AND_BACK, GL.GL_LINE)
                else:
                    GL.glPolygonMode(GL.GL_FRONT_AND_BACK, GL.GL_FILL)
                GL.glDrawElements(m["mode"], m["count"], GL.GL_UNSIGNED_INT, None)
                GL.glBindVertexArray(0)
            GL.glUseProgram(0)

        def _compute_model_matrix(self, rot_deg):
            r = math.radians(rot_deg)
            cosr = math.cos(r); sinr = math.sin(r)
            # rotation around Y
            model = np.array([
                [cosr, 0.0, sinr, 0.0],
                [0.0, 1.0, 0.0, 0.0],
                [-sinr, 0.0, cosr, 0.0],
                [0.0, 0.0, 0.0, 1.0]
            ], dtype=np.float32)
            return model

        def _camera_position(self, cam: CameraState):
            az = math.radians(cam.azimuth); el = math.radians(cam.elevation)
            x = cam.target[0] + cam.distance * math.cos(el) * math.cos(az)
            y = cam.target[1] + cam.distance * math.sin(el)
            z = cam.target[2] + cam.distance * math.cos(el) * math.sin(az)
            return (x,y,z)

        def _compute_view_matrix(self, cam: CameraState):
            cx, cy, cz = self._camera_position(cam)
            tx, ty, tz = cam.target
            # build lookAt
            f = np.array([tx-cx, ty-cy, tz-cz], dtype=np.float32)
            f = f / np.linalg.norm(f)
            up = np.array([0.0,1.0,0.0], dtype=np.float32)
            s = np.cross(f, up)
            if np.linalg.norm(s) == 0:
                s = np.array([1.0,0.0,0.0], dtype=np.float32)
            s = s / np.linalg.norm(s)
            u = np.cross(s, f)
            M = np.identity(4, dtype=np.float32)
            M[0,0:3] = s
            M[1,0:3] = u
            M[2,0:3] = -f
            T = np.identity(4, dtype=np.float32)
            T[0:3,3] = -np.array([cx,cy,cz], dtype=np.float32)
            return M.dot(T)

        def _compute_proj_matrix(self, cam: CameraState, aspect):
            f = 1.0 / math.tan(math.radians(cam.fov)/2.0)
            znear, zfar = 0.1, 100.0
            proj = np.zeros((4,4), dtype=np.float32)
            proj[0,0] = f / aspect
            proj[1,1] = f
            proj[2,2] = (zfar + znear) / (znear - zfar)
            proj[2,3] = (2*zfar*znear) / (znear - zfar)
            proj[3,2] = -1.0
            return proj

        # Input handling
        def keyPressEvent(self, ev):
            self._keys.add(ev.key())
            if ev.key() == QtCore.Qt.Key_R:
                self.app_state.reset_camera()
            super().keyPressEvent(ev)
        def keyReleaseEvent(self, ev):
            if ev.key() in self._keys:
                self._keys.remove(ev.key())
            super().keyReleaseEvent(ev)
        def _process_keys(self, dt):
            k = self._keys
            cam = self.app_state.camera
            speed = 2.0 * dt
            if QtCore.Qt.Key_W in k:
                cam.distance = clamp(cam.distance - speed*2.0, 1.0, 50.0)
            if QtCore.Qt.Key_S in k:
                cam.distance = clamp(cam.distance + speed*2.0, 1.0, 50.0)
            if QtCore.Qt.Key_A in k:
                cam.azimuth -= speed*60.0
            if QtCore.Qt.Key_D in k:
                cam.azimuth += speed*60.0
        def mousePressEvent(self, ev):
            self.last_mouse = ev.pos()
        def mouseMoveEvent(self, ev):
            if self.last_mouse:
                dx = ev.x() - self.last_mouse.x()
                dy = ev.y() - self.last_mouse.y()
                self.app_state.camera.azimuth += dx * 0.2
                self.app_state.camera.elevation += -dy * 0.2
                self.app_state.camera.elevation = clamp(self.app_state.camera.elevation, -89.0, 89.0)
                self.last_mouse = ev.pos()
        def mouseReleaseEvent(self, ev):
            self.last_mouse = None

# ----- Fallback simple 2D canvas (Tkinter) -----
if not USE_GL:
    try:
        import tkinter as tk
    except Exception:
        tk = None

    class FallbackCanvas:
        def __init__(self, app_state):
            self.app_state = app_state
            self.root = tk.Tk()
            self.root.title("Mini Motor Gráfico — Fallback 2D")
            self.canvas = tk.Canvas(self.root, width=800, height=600, bg="#0d0f12")
            self.canvas.pack(fill=tk.BOTH, expand=True)
            self.angle = 0.0
            self.last = time.time()
            self.root.bind("<Key>", self.on_key)
            self.running = True
            self.root.protocol("WM_DELETE_WINDOW", self._quit)
            self._loop()

        def _quit(self):
            self.running = False
            self.root.destroy()

        def on_key(self, e):
            if e.char == 'r':
                self.app_state.reset_camera()
        def _loop(self):
            if not self.running: return
            now = time.time()
            dt = now - self.last
            self.last = now
            self.angle += dt * 60.0
            self.draw()
            self.root.after(16, self._loop)

        def draw(self):
            w = self.canvas.winfo_width(); h = self.canvas.winfo_height()
            self.canvas.delete("all")
            cx, cy = w/2, h/2
            r = min(w,h)*0.25
            # rotating triangle to simulate 3D
            a = math.radians(self.angle)
            pts = []
            for i in range(3):
                ang = a + i * 2*math.pi/3
                x = cx + math.cos(ang)*r
                y = cy + math.sin(ang)*r*0.6
                pts += [x,y]
            self.canvas.create_polygon(pts, fill="#334", outline="#9cf")
            self.canvas.create_text(10, 10, anchor="nw", text="Fallback 2D mode (Install PyQt5+PyOpenGL for full 3D).",
                                     fill="#9cf", font=("Helvetica", 10))

# ----- App state and main window (with sidebar HUD) -----
class AppState:
    def __init__(self):
        self.camera = CameraState()
        self.wireframe = False
        self.base_color = (0.6, 0.4, 0.9)
        self.model_name = "cube"
        self.start_time = time.time()
        self.demo = DEMO_MODE

    def reset_camera(self):
        self.camera = CameraState()
        print("Cámara reiniciada.")

# Main application (PyQt5 version if available)
if USE_GL:
    class MainWindow(QtWidgets.QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Mini Motor Gráfico OpenGL - Dark Mode")
            self.app_state = AppState()
            self._setup_ui()
            self.resize(1024, 640)

        def _setup_ui(self):
            # central GL widget
            self.glw = GLWidget(self, app_state=self.app_state)
            # side panel
            side = QtWidgets.QWidget()
            side.setFixedWidth(260)
            side.setStyleSheet("background:#0b0c0f; color:#d7dbe0;")
            layout = QtWidgets.QVBoxLayout(side)
            title = QtWidgets.QLabel("Mini Motor Gráfico")
            title.setStyleSheet("font-weight:bold; font-size:14px;")
            layout.addWidget(title)
            layout.addSpacing(8)
            # model selector
            self.model_combo = QtWidgets.QComboBox()
            self.model_combo.addItems(["cube", "sphere", "pyramid"])
            self.model_combo.setCurrentText("cube")
            self.model_combo.currentTextChanged.connect(self.on_model_change)
            layout.addWidget(QtWidgets.QLabel("Modelo:"))
            layout.addWidget(self.model_combo)
            # wireframe toggle
            self.wire_chk = QtWidgets.QCheckBox("Wireframe")
            self.wire_chk.stateChanged.connect(self.on_wire_toggle)
            layout.addWidget(self.wire_chk)
            # color sliders
            layout.addWidget(QtWidgets.QLabel("Color base:"))
            self.r_slider = self._make_slider(0,1,self.app_state.base_color[0], self.on_color_change)
            self.g_slider = self._make_slider(0,1,self.app_state.base_color[1], self.on_color_change)
            self.b_slider = self._make_slider(0,1,self.app_state.base_color[2], self.on_color_change)
            layout.addWidget(self.r_slider); layout.addWidget(self.g_slider); layout.addWidget(self.b_slider)
            # Demo / reset
            btn_reset = QtWidgets.QPushButton("Reset Cámara (R)")
            btn_reset.clicked.connect(self.app_state.reset_camera)
            layout.addWidget(btn_reset)
            btn_demo = QtWidgets.QPushButton("Toggle DEMO")
            btn_demo.clicked.connect(self.on_toggle_demo)
            layout.addWidget(btn_demo)
            layout.addStretch()
            # FPS label
            self.fps_label = QtWidgets.QLabel("FPS: --")
            layout.addWidget(self.fps_label)
            # main layout
            central = QtWidgets.QWidget()
            h = QtWidgets.QHBoxLayout(central)
            h.setContentsMargins(0,0,0,0)
            h.addWidget(self.glw, 1)
            h.addWidget(side)
            self.setCentralWidget(central)
            # FPS timer
            self._frame_times = []
            timer = QtCore.QTimer(self)
            timer.timeout.connect(self._update_fps)
            timer.start(500)

        def _make_slider(self, lo, hi, val, cb):
            s = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            s.setRange(0,100)
            s.setValue(int(val*100))
            s.valueChanged.connect(lambda _: cb())
            return s

        def on_model_change(self, txt):
            self.app_state.model_name = txt
            self.glw.current = txt

        def on_wire_toggle(self, state):
            self.app_state.wireframe = (state == QtCore.Qt.Checked)
            self.glw.wireframe = self.app_state.wireframe

        def on_color_change(self):
            r = self.r_slider.value()/100.0
            g = self.g_slider.value()/100.0
            b = self.b_slider.value()/100.0
            self.app_state.base_color = (r,g,b)

        def on_toggle_demo(self):
            self.app_state.demo = not self.app_state.demo
            print("Demo:", self.app_state.demo)

        def _update_fps(self):
            # simple FPS measurement from GLWidget.last_time increments
            now = time.time()
            self._frame_times = [t for t in self._frame_times if now - t < 1.0]
            self._frame_times.append(now)
            self.fps_label.setText(f"FPS: {len(self._frame_times)}")

    def main_gl():
        app = QtWidgets.QApplication(sys.argv)
        # Dark palette
        palette = QtGui.QPalette()
        palette.setColor(QtGui.QPalette.Window, QtGui.QColor("#0b0c0f"))
        palette.setColor(QtGui.QPalette.WindowText, QtGui.QColor("#d7dbe0"))
        app.setPalette(palette)
        win = MainWindow()
        win.show()
        sys.exit(app.exec_())

# ----- Fallback main -----
if not USE_GL:
    def main_fallback():
        if tk is None:
            print("No GUI backend available. Please install PyQt5 and PyOpenGL, or ensure tkinter is present.")
            return
        app_state = AppState()
        canvas = FallbackCanvas(app_state)
        canvas.root.mainloop()

# ----- Entrypoint -----
if __name__ == "__main__":
    if USE_GL:
        main_gl()
    else:
        main_fallback()
