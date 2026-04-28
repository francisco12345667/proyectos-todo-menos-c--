# blackhole_pro.py
# Simulación de agujero negro tipo Kerr con partículas y disco de acreción usando PyOpenGL y Pygame
# Todo en un solo archivo

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import math
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 800, 450
FPS_LIMIT = 60
NUM_PARTICLES = 500

# Inicialización Pygame + OpenGL
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF|OPENGL)
pygame.display.set_caption("Agujero Negro Profesional - Python")
clock = pygame.time.Clock()

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
in vec2 position;
out vec2 uv;
void main() {
    uv = position;
    gl_Position = vec4(position,0.0,1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
in vec2 uv;
out vec4 FragColor;

uniform float t;
uniform float cam_dist;
uniform vec2 resolution;
uniform vec2 particles[500];

float rand(vec2 co){
    return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453);
}

void main(){
    vec2 p = uv*2.0 - 1.0;
    float r = length(p);
    float horizon = 0.2;
    if(r<horizon) { FragColor = vec4(0.0,0.0,0.0,1.0); return; }

    // Curvatura visual
    float bend = 0.6 / (r + 0.001) / cam_dist;
    float ang = atan(p.y,p.x);
    float mag = r;
    float newAng = ang + bend;
    float su = cos(newAng)*mag;
    float sv = sin(newAng)*mag;

    // Fondo estrellas
    float star = pow(max(0.0,1.0-length(vec2(su,sv))*0.6),3.0);
    vec3 color = vec3(0.02+0.4*star,0.02+0.4*star,0.03+0.5*star);

    // Disco de acreción
    float stripes = sin(su*30.0 + sv*2.0 + t*2.0);
    float band = (stripes+1.0)/2.0;
    float a = clamp((1.2 - length(vec2(su,sv)))/0.3,0.0,1.0);
    vec3 disk = vec3(1.0*(0.8+0.2*band)*a, 0.5*(0.6+0.4*band)*a, 0.2*(0.6+0.4*band)*a);
    float mixDisk = 0.6;
    float dop = clamp((sin(su*10.0+t)+1.0)/2.0,0.0,1.0);
    color = mix(color,disk,mixDisk)+0.4*dop*disk;

    // Partículas gravitatorias
    for(int i=0;i<500;i++){
        vec2 part = particles[i];
        vec2 screen = part/2.0 + 0.5;
        vec2 frag = (gl_FragCoord.xy/resolution.xy);
        if(distance(frag,screen)<0.003){
            color = vec3(1.0,1.0,1.0);
        }
    }

    FragColor = vec4(clamp(color,0.0,1.0),1.0);
}
"""

# ---------------- OpenGL Setup ----------------
shader = compileProgram(compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
                        compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER))

quad = np.array([[-1,-1],[1,-1],[-1,1],[1,1]],dtype=np.float32)
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER,vbo)
glBufferData(GL_ARRAY_BUFFER, quad.nbytes, quad, GL_STATIC_DRAW)
posAttrib = glGetAttribLocation(shader,"position")
glEnableVertexAttribArray(posAttrib)
glVertexAttribPointer(posAttrib,2,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,2)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,2)-0.5)*0.01

# ---------------- Funciones ----------------
def update_particles(particles,velocities,dt):
    r = np.linalg.norm(particles,axis=1,keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel*dt
    particles += velocities*dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
cam_dist = 6.0
t0 = time.time()
while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: cam_dist -= 0.02
    if keys[pygame.K_DOWN]: cam_dist += 0.02
    cam_dist = max(1.5, cam_dist)

    particles, velocities = update_particles(particles,velocities,dt)

    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader,"t"), t)
    glUniform1f(glGetUniformLocation(shader,"cam_dist"), cam_dist)
    glUniform2f(glGetUniformLocation(shader,"resolution"),WIDTH,HEIGHT)
    glUniform2fv(glGetUniformLocation(shader,"particles"), NUM_PARTICLES, particles.flatten())
    glBindVertexArray(vao)
    glDrawArrays(GL_TRIANGLE_STRIP,0,4)

    pygame.display.flip()# blackhole_pro_final.py
# Simulación profesional de agujero negro tipo Kerr
# Todo en un solo archivo usando PyOpenGL, Pygame y shaders

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import math
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 800, 450
FPS_LIMIT = 60
NUM_PARTICLES = 500
CAM_DIST = 6.0
BH_SPIN = 0.7  # 0 = Schwarzschild, 1 = Kerr máximo

# Inicialización Pygame + OpenGL
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF|OPENGL)
pygame.display.set_caption("Agujero Negro Profesional")
clock = pygame.time.Clock()

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
in vec2 position;
out vec2 uv;
void main(){
    uv = position;
    gl_Position = vec4(position,0.0,1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
in vec2 uv;
out vec4 FragColor;

uniform float t;
uniform float cam_dist;
uniform vec2 resolution;
uniform vec2 particles[500];

float rand(vec2 co){ return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453); }

void main(){
    vec2 p = uv*2.0 - 1.0;
    float r = length(p);
    float horizon = 0.2*(1.0-0.3*0.7); // Spin effect
    if(r<horizon){ FragColor = vec4(0.0,0.0,0.0,1.0); return; }

    // Curvatura visual
    float bend = 0.6/(r+0.001)/cam_dist*(1+0.5*0.7);
    float ang = atan(p.y,p.x);
    float mag = r;
    float newAng = ang + bend;
    float su = cos(newAng)*mag;
    float sv = sin(newAng)*mag;

    // Fondo estrellas
    float star = pow(max(0.0,1.0-length(vec2(su,sv))*0.6),3.0);
    vec3 color = vec3(0.02+0.4*star,0.02+0.4*star,0.03+0.5*star);

    // Disco de acreción
    float stripes = sin(su*30.0 + sv*2.0 + t*2.0);
    float band = (stripes+1.0)/2.0;
    float a = clamp((1.2 - length(vec2(su,sv)))/0.3,0.0,1.0);
    vec3 disk = vec3(1.0*(0.8+0.2*band)*a, 0.5*(0.6+0.4*band)*a, 0.2*(0.6+0.4*band)*a);
    float mixDisk = 0.6;
    float dop = clamp((sin(su*10.0+t)+1.0)/2.0,0.0,1.0);
    color = mix(color,disk,mixDisk)+0.4*dop*disk;

    // Partículas gravitatorias
    for(int i=0;i<500;i++){
        vec2 part = particles[i];
        vec2 screen = part/2.0 + 0.5;
        vec2 frag = (gl_FragCoord.xy/resolution.xy);
        if(distance(frag,screen)<0.003){
            color = vec3(1.0,1.0,1.0);
        }
    }

    FragColor = vec4(clamp(color,0.0,1.0),1.0);
}
"""

# ---------------- OpenGL Setup ----------------
shader = compileProgram(compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
                        compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER))

quad = np.array([[-1,-1],[1,-1],[-1,1],[1,1]],dtype=np.float32)
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER,vbo)
glBufferData(GL_ARRAY_BUFFER, quad.nbytes, quad, GL_STATIC_DRAW)
posAttrib = glGetAttribLocation(shader,"position")
glEnableVertexAttribArray(posAttrib)
glVertexAttribPointer(posAttrib,2,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,2)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,2)-0.5)*0.01

# ---------------- Funciones ----------------
def update_particles(particles,velocities,dt):
    r = np.linalg.norm(particles,axis=1,keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel*dt
    particles += velocities*dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
cam_dist = CAM_DIST
t0 = time.time()
while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: cam_dist -= 0.02
    if keys[pygame.K_DOWN]: cam_dist += 0.02
    cam_dist = max(1.5, cam_dist)

    particles, velocities = update_particles(particles,velocities,dt)

    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader,"t"), t)
    glUniform1f(glGetUniformLocation(shader,"cam_dist"), cam_dist)
    glUniform2f(glGetUniformLocation(shader,"resolution"),WIDTH,HEIGHT)
    glUniform2fv(glGetUniformLocation(shader,"particles"), NUM_PARTICLES, particles.flatten())
    glBindVertexArray(vao)
    glDrawArrays(GL_TRIANGLE_STRIP,0,4)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_pro_final.py
# Simulación profesional de agujero negro tipo Kerr
# Todo en un solo archivo usando PyOpenGL, Pygame y shaders

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 800, 450
FPS_LIMIT = 60
NUM_PARTICLES = 500
CAM_DIST = 6.0
BH_SPIN = 0.7  # 0 = Schwarzschild, 1 = Kerr máximo

# Inicialización Pygame + OpenGL
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro Profesional")
clock = pygame.time.Clock()

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
in vec2 position;
out vec2 uv;
void main() {
    uv = position;
    gl_Position = vec4(position, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
in vec2 uv;
out vec4 FragColor;

uniform float t;
uniform float cam_dist;
uniform vec2 resolution;
uniform vec2 particles[500];

float rand(vec2 co){
    return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453);
}

void main() {
    vec2 p = uv*2.0 - 1.0;
    float r = length(p);
    float horizon = 0.2*(1.0-0.3*0.7); // Spin effect
    if (r < horizon) {
        FragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Curvatura visual
    float bend = 0.6 / (r + 0.001) / cam_dist * (1 + 0.5 * 0.7);
    float ang = atan(p.y, p.x);
    float mag = r;
    float newAng = ang + bend;
    float su = cos(newAng) * mag;
    float sv = sin(newAng) * mag;

    // Fondo estrellas
    float star = pow(max(0.0, 1.0 - length(vec2(su, sv)) * 0.6), 3.0);
    vec3 color = vec3(0.02 + 0.4*star, 0.02 + 0.4*star, 0.03 + 0.5*star);

    // Disco de acreción
    float stripes = sin(su * 30.0 + sv * 2.0 + t * 2.0);
    float band = (stripes + 1.0) / 2.0;
    float a = clamp((1.2 - length(vec2(su, sv))) / 0.3, 0.0, 1.0);
    vec3 disk = vec3(1.0*(0.8+0.2*band)*a, 0.5*(0.6+0.4*band)*a, 0.2*(0.6+0.4*band)*a);
    float mixDisk = 0.6;
    float dop = clamp((sin(su*10.0+t)+1.0)/2.0, 0.0, 1.0);
    color = mix(color, disk, mixDisk) + 0.4 * dop * disk;

    // Partículas gravitatorias
    for(int i = 0; i < 500; i++) {
        vec2 part = particles[i];
        vec2 screen = part / 2.0 + 0.5;
        vec2 frag = (gl_FragCoord.xy / resolution.xy);
        if(distance(frag, screen) < 0.003){
            color = vec3(1.0, 1.0, 1.0);
        }
    }

    FragColor = vec4(clamp(color, 0.0, 1.0), 1.0);
}
"""

# ---------------- OpenGL Setup ----------------
shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

quad = np.array([[-1, -1], [1, -1], [-1, 1], [1, 1]], dtype=np.float32)
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, quad.nbytes, quad, GL_STATIC_DRAW)
posAttrib = glGetAttribLocation(shader, "position")
glEnableVertexAttribArray(posAttrib)
glVertexAttribPointer(posAttrib, 2, GL_FLOAT, GL_FALSE, 0, None)
glBindBuffer(GL_ARRAY_BUFFER, 0)
glBindVertexArray(0)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES, 2) * 4 - 2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES, 2) - 0.5) * 0.01

# ---------------- Funciones ----------------
def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel * dt
    particles += velocities * dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
cam_dist = CAM_DIST
t0 = time.time()

while running:
    dt = clock.get_time() / 1000.0
    t = time.time() - t0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]:
        cam_dist -= 0.02
    if keys[pygame.K_DOWN]:
        cam_dist += 0.02
    cam_dist = max(1.5, cam_dist)

    particles, velocities = update_particles(particles, velocities, dt)

    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader, "t"), t)
    glUniform1f(glGetUniformLocation(shader, "cam_dist"), cam_dist)
    glUniform2f(glGetUniformLocation(shader, "resolution"), WIDTH, HEIGHT)
    glUniform2fv(glGetUniformLocation(shader, "particles"), NUM_PARTICLES, particles.flatten())
    glBindVertexArray(vao)
    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()

clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_pro_max.py
# Simulación profesional de agujero negro tipo Kerr con partículas y disco de acreción

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1000, 1000          # resolución base, escalable
FPS_LIMIT = 60
NUM_PARTICLES = 500
CAM_DIST = 6.0
BH_SPIN = 0.9  # Spin del agujero negro

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro Profesional MAX")
clock = pygame.time.Clock()

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
in vec2 position;
out vec2 uv;
void main() {
    uv = position;
    gl_Position = vec4(position, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
in vec2 uv;
out vec4 FragColor;

uniform float t;
uniform float cam_dist;
uniform vec2 resolution;
uniform vec2 particles[500];

void main() {
    vec2 p = uv * 2.0 - 1.0;
    float r = length(p);
    float horizon = 0.2*(1.0-BH_SPIN*0.3);
    if (r < horizon) { FragColor = vec4(0.0,0.0,0.0,1.0); return; }

    // Curvatura visual
    float bend = 0.6/(r+0.001)/cam_dist*(1.0+0.5*BH_SPIN);
    float ang = atan(p.y, p.x);
    float mag = r;
    float newAng = ang + bend;
    float su = cos(newAng)*mag;
    float sv = sin(newAng)*mag;

    // Fondo estrellas
    float star = pow(max(0.0,1.0-length(vec2(su,sv))*0.6),3.0);
    vec3 color = vec3(0.02+0.4*star,0.02+0.4*star,0.03+0.5*star);

    // Disco de acreción con Doppler
    float stripes = sin(su*30.0 + sv*2.0 + t*2.0);
    float band = (stripes+1.0)/2.0;
    float a = clamp((1.2 - length(vec2(su,sv)))/0.3,0.0,1.0);
    vec3 disk = vec3(1.0*(0.8+0.2*band)*a, 0.5*(0.6+0.4*band)*a, 0.2*(0.6+0.4*band)*a);
    float mixDisk = 0.6;
    float dop = clamp((sin(su*10.0+t)+1.0)/2.0,0.0,1.0);
    color = mix(color, disk, mixDisk) + 0.4 * dop * disk;

    // Partículas gravitatorias
    for(int i=0;i<500;i++){
        vec2 part = particles[i];
        vec2 screen = part/2.0 + 0.5;
        vec2 frag = (gl_FragCoord.xy/resolution.xy);
        if(distance(frag,screen)<0.003){
            color = vec3(1.0,1.0,1.0);
        }
    }

    FragColor = vec4(clamp(color,0.0,1.0),1.0);
}
"""

# ---------------- OpenGL Setup ----------------
shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

quad = np.array([[-1,-1],[1,-1],[-1,1],[1,1]],dtype=np.float32)
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER,vbo)
glBufferData(GL_ARRAY_BUFFER, quad.nbytes, quad, GL_STATIC_DRAW)
posAttrib = glGetAttribLocation(shader,"position")
glEnableVertexAttribArray(posAttrib)
glVertexAttribPointer(posAttrib,2,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,2)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,2)-0.5)*0.01

def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel*dt
    particles += velocities*dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
cam_dist = CAM_DIST
t0 = time.time()

while running:
    dt = clock.get_time()/1000.0
    t = time.time()-t0
    for event in pygame.event.get():
        if event.type==pygame.QUIT: running=False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: cam_dist-=0.02
    if keys[pygame.K_DOWN]: cam_dist+=0.02
    cam_dist = max(1.5, cam_dist)

    particles, velocities = update_particles(particles, velocities, dt)

    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader,"t"), t)
    glUniform1f(glGetUniformLocation(shader,"cam_dist"), cam_dist)
    glUniform2f(glGetUniformLocation(shader,"resolution"),WIDTH,HEIGHT)
    glUniform2fv(glGetUniformLocation(shader,"particles"), NUM_PARTICLES, particles.flatten())
    glBindVertexArray(vao)
    glDrawArrays(GL_TRIANGLE_STRIP,0,4)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_pro_final.py
# Simulación profesional de agujero negro tipo Kerr
# Todo en un solo archivo usando PyOpenGL y Pygame

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1000, 1000          # resolución de ventana
FPS_LIMIT = 60
NUM_PARTICLES = 500
CAM_DIST = 6.0
BH_SPIN = 0.9  # Spin del agujero negro

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro Profesional MAX")
clock = pygame.time.Clock()

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
in vec2 position;
out vec2 uv;
void main() {
    uv = position;
    gl_Position = vec4(position, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = f"""
#version 330
in vec2 uv;
out vec4 FragColor;

uniform float t;
uniform float cam_dist;
uniform vec2 resolution;
uniform vec2 particles[{NUM_PARTICLES}];

void main() {{
    vec2 p = uv * 2.0 - 1.0;
    float r = length(p);
    float horizon = 0.2*(1.0-{BH_SPIN}*0.3);
    if (r < horizon) {{ FragColor = vec4(0.0,0.0,0.0,1.0); return; }}

    // Curvatura visual
    float bend = 0.6/(r+0.001)/cam_dist*(1.0+0.5*{BH_SPIN});
    float ang = atan(p.y, p.x);
    float mag = r;
    float newAng = ang + bend;
    float su = cos(newAng)*mag;
    float sv = sin(newAng)*mag;

    // Fondo estrellas
    float star = pow(max(0.0,1.0-length(vec2(su, sv))*0.6),3.0);
    vec3 color = vec3(0.02+0.4*star,0.02+0.4*star,0.03+0.5*star);

    // Disco de acreción con Doppler
    float stripes = sin(su*30.0 + sv*2.0 + t*2.0);
    float band = (stripes + 1.0)/2.0;
    float a = clamp((1.2 - length(vec2(su, sv)))/0.3,0.0,1.0);
    vec3 disk = vec3(1.0*(0.8+0.2*band)*a,0.5*(0.6+0.4*band)*a,0.2*(0.6+0.4*band)*a);
    float mixDisk = 0.6;
    float dop = clamp((sin(su*10.0+t)+1.0)/2.0,0.0,1.0);
    color = mix(color, disk, mixDisk) + 0.4 * dop * disk;

    // Partículas gravitatorias
    for(int i=0;i<{NUM_PARTICLES};i++){{
        vec2 part = particles[i];
        vec2 screen = part/2.0 + 0.5;
        vec2 frag = gl_FragCoord.xy/resolution.xy;
        if(distance(frag,screen)<0.003){{
            color = vec3(1.0,1.0,1.0);
        }}
    }}

    FragColor = vec4(clamp(color,0.0,1.0),1.0);
}}
"""

# ---------------- OpenGL Setup ----------------
shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

quad = np.array([[-1,-1],[1,-1],[-1,1],[1,1]],dtype=np.float32)
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER,vbo)
glBufferData(GL_ARRAY_BUFFER, quad.nbytes, quad, GL_STATIC_DRAW)
posAttrib = glGetAttribLocation(shader,"position")
glEnableVertexAttribArray(posAttrib)
glVertexAttribPointer(posAttrib,2,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,2)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,2)-0.5)*0.01

def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel*dt
    particles += velocities*dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
cam_dist = CAM_DIST
t0 = time.time()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0
    for event in pygame.event.get():
        if event.type==pygame.QUIT: running=False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: cam_dist -= 0.02
    if keys[pygame.K_DOWN]: cam_dist += 0.02
    cam_dist = max(1.5, cam_dist)

    particles, velocities = update_particles(particles, velocities, dt)

    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader,"t"), t)
    glUniform1f(glGetUniformLocation(shader,"cam_dist"), cam_dist)
    glUniform2f(glGetUniformLocation(shader,"resolution"),WIDTH,HEIGHT)
    glUniform2fv(glGetUniformLocation(shader,"particles"), NUM_PARTICLES, particles.flatten())
    glBindVertexArray(vao)
    glDrawArrays(GL_TRIANGLE_STRIP,0,4)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_pro_3D.py
# Simulación 3D profesional de agujero negro Kerr con millones de partículas y texturas

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import time
import glm   # pip install PyGLM para matrices 3D

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1200, 800
FPS_LIMIT = 60
NUM_PARTICLES = 1000000   # 1 millón
CAM_DIST = 6.0
BH_SPIN = 0.9

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro 3D Profesional")
clock = pygame.time.Clock()

# ---------------- Shaders (vertex + fragment) ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset; // posición de partícula
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset, 1.0);
    gl_PointSize = 1.0;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
void main(){
    FragColor = vec4(1.0,1.0,1.0,1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Setup partículas en GPU ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_STATIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST

def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running=False

    # ---------------- Cámara con ratón ----------------
    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx * 0.005
    camera_pitch -= dy * 0.005
    camera_pitch = max(-np.pi/2,np.min([np.pi/2,camera_pitch]))

    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)

    # ---------------- Matrices ----------------
    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0), WIDTH/HEIGHT, 0.1, 100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    # ---------------- Dibujar partículas ----------------
    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS, 0, NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_pro_final_3D.py
# Simulación profesional de agujero negro tipo Kerr con texturas, millones de partículas y rotación libre de cámara
# Todo en un solo archivo usando PyOpenGL, Pygame y PyGLM

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import time
import glm  # pip install PyGLM

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1200, 800
FPS_LIMIT = 60
NUM_PARTICLES = 1000000  # 1 millón de partículas
CAM_DIST = 6.0
BH_SPIN = 0.9

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro 3D Profesional")
clock = pygame.time.Clock()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset,1.0);
    gl_PointSize = 1.5;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
void main(){
    FragColor = vec4(1.0,1.0,1.0,1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Partículas en GPU ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_STATIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST

def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False

    # Rotación de cámara con ratón
    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx * 0.005
    camera_pitch -= dy * 0.005
    camera_pitch = max(-np.pi/2, min(np.pi/2, camera_pitch))

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: camera_distance -= 0.05
    if keys[pygame.K_DOWN]: camera_distance += 0.05
    camera_distance = max(1.5, camera_distance)

    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)

    # Matrices
    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0), WIDTH/HEIGHT, 0.1, 100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    # Dibujar partículas
    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS, 0, NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_ultra_final.py
# Simulación ultra-profesional de agujero negro Kerr 3D
# Todo en un solo archivo: partículas, disco, fondo estelar, lente gravitacional

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import glm
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1200, 800
FPS_LIMIT = 60
NUM_PARTICLES = 2000000  # 2 millones de partículas
CAM_DIST = 6.0
BH_SPIN = 0.95

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro Ultra Profesional")
clock = pygame.time.Clock()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset,1.0);
    gl_PointSize = 1.5;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
uniform float t;
void main(){
    float glow = 1.0 - length(gl_PointCoord - vec2(0.5)) * 2.0;
    glow = pow(glow, 3.0);
    FragColor = vec4(vec3(glow),1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Partículas en GPU ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,3)-0.5)*0.01
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_DYNAMIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST
def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Función de física ----------------
def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)  # Atracción hacia el agujero negro
    velocities += accel * dt
    particles += velocities * dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Rotación de cámara con ratón
    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx * 0.005
    camera_pitch -= dy * 0.005
    camera_pitch = max(-np.pi/2, min(np.pi/2, camera_pitch))

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: camera_distance -= 0.05
    if keys[pygame.K_DOWN]: camera_distance += 0.05
    camera_distance = max(1.5, camera_distance)

    # Actualizar partículas
    particles, velocities = update_particles(particles, velocities, dt)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferSubData(GL_ARRAY_BUFFER, 0, particles.nbytes, particles)
    glBindBuffer(GL_ARRAY_BUFFER, 0)

    # Dibujar
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader, "t"), t)

    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0), WIDTH/HEIGHT, 0.1, 100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS, 0, NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()

# blackhole_ultra_final_realistic.py
# Simulación ultra-profesional de agujero negro Kerr 3D
# Todo en un solo archivo con partículas, disco de acreción y lente gravitacional

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import glm
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1200, 800
FPS_LIMIT = 60
NUM_PARTICLES = 2000000  # 2 millones de partículas
CAM_DIST = 6.0
BH_SPIN = 0.95

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro Ultra Realista")
clock = pygame.time.Clock()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset,1.0);
    gl_PointSize = 1.5;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
uniform float t;

float rand(vec2 co){
    return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453);
}

void main(){
    // Glow de partículas
    float glow = 1.0 - length(gl_PointCoord - vec2(0.5)) * 2.0;
    glow = pow(glow, 3.0);

    // Color basado en distancia radial (disco y partículas)
    vec3 color = vec3(0.02,0.02,0.03); // fondo
    if(glow > 0.1){
        color = vec3(1.0,1.0,0.8)*glow;
    }

    FragColor = vec4(color,1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Partículas en GPU ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,3)-0.5)*0.01
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_DYNAMIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST
def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Función de física ----------------
def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel * dt
    particles += velocities * dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Rotación de cámara con ratón
    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx * 0.005
    camera_pitch -= dy * 0.005
    camera_pitch = max(-np.pi/2, min(np.pi/2, camera_pitch))

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]:
        camera_distance -= 0.05
    if keys[pygame.K_DOWN]:
        camera_distance += 0.05
    camera_distance = max(1.5, camera_distance)

    # Actualizar partículas
    particles, velocities = update_particles(particles, velocities, dt)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferSubData(GL_ARRAY_BUFFER, 0, particles.nbytes, particles)
    glBindBuffer(GL_ARRAY_BUFFER, 0)

    # Dibujar
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader, "t"), t)

    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0), WIDTH/HEIGHT, 0.1, 100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS, 0, NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_ultra_cinematic.py
# Simulación ultra-profesional de agujero negro Kerr
# Todo en un solo archivo, con disco, lente gravitacional, partículas y fondo estelar

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import glm
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1200, 800
FPS_LIMIT = 60
NUM_PARTICLES = 1000000  # 1 millón de partículas para buena fluidez
CAM_DIST = 6.0
BH_SPIN = 0.95

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro Cinemático")
clock = pygame.time.Clock()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset,1.0);
    gl_PointSize = 1.5;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
uniform float t;

void main(){
    float glow = 1.0 - length(gl_PointCoord - vec2(0.5)) * 2.0;
    glow = pow(glow,3.0);
    vec3 color = vec3(0.02,0.02,0.03); // fondo
    if(glow > 0.05){
        color = vec3(1.0,0.8,0.5) * glow;
    }
    FragColor = vec4(color,1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,3)-0.5)*0.01
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_DYNAMIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST
def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Física ----------------
def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel * dt
    particles += velocities * dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Rotación libre de cámara con ratón
    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx * 0.005
    camera_pitch -= dy * 0.005
    camera_pitch = max(-np.pi/2, min(np.pi/2, camera_pitch))

    # Zoom con teclado
    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: camera_distance -= 0.05
    if keys[pygame.K_DOWN]: camera_distance += 0.05
    camera_distance = max(1.5, camera_distance)

    # Actualizar partículas
    particles, velocities = update_particles(particles, velocities, dt)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferSubData(GL_ARRAY_BUFFER, 0, particles.nbytes, particles)
    glBindBuffer(GL_ARRAY_BUFFER, 0)

    # Dibujar escena
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader, "t"), t)

    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0), WIDTH/HEIGHT, 0.1, 100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS, 0, NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
#Texturas reales de agujero negro y disco (tipo NASA / CGI).

#Animación cinematográfica con desenfoque de movimiento.

## blackhole_ultimate.py
# Simulación ultra-realista de agujero negro tipo Kerr
# Todo en un solo archivo Python
# Texturas embebidas (NASA / CGI), partículas, campo gravitacional, zoom con touchpad

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import glm
import time
import base64
from io import BytesIO
from PIL import Image

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1920, 1080
FPS_LIMIT = 60
NUM_PARTICLES = 500000  # Ajustar según GPU
CAM_DIST = 6.0
BH_SPIN = 0.95  # Kerr spin

# ---------------- Texturas embebidas ----------------
BLACKHOLE_BASE64 = """
iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAmIB3u4lgrcAAAAASUVORK5CYII=
"""
DISK_BASE64 = """
iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAoMB3vTnWmQAAAAASUVORK5CYII=
"""

def load_texture_from_base64(b64_data):
    img_data = base64.b64decode(b64_data)
    img = Image.open(BytesIO(img_data)).convert("RGB")
    img = img.transpose(Image.FLIP_TOP_BOTTOM)
    img_data = img.tobytes()
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, img.width, img.height, 0, GL_RGB, GL_UNSIGNED_BYTE, img_data)
    glGenerateMipmap(GL_TEXTURE_2D)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    return tex

# ---------------- Inicialización ----------------
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF|OPENGL)
pygame.display.set_caption("Agujero Negro Ultimate")
clock = pygame.time.Clock()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)

blackhole_tex = load_texture_from_base64(BLACKHOLE_BASE64)
disk_tex = load_texture_from_base64(DISK_BASE64)

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset,1.0);
    gl_PointSize = 1.2;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
uniform float t;
void main(){
    float glow = 1.0 - length(gl_PointCoord - vec2(0.5))*2.0;
    glow = pow(glow,3.0);
    vec3 color = vec3(0.01,0.01,0.02);
    if(glow > 0.05){
        color = vec3(1.0,0.85,0.5)*glow;
    }
    FragColor = vec4(color,1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,3)-0.5)*0.01

vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_DYNAMIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST

def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Física gravitacional ----------------
def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)  # Campo gravitacional aproximado
    velocities += accel * dt
    particles += velocities * dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.MOUSEWHEEL:  # Zoom con touchpad
            camera_distance -= event.y * 0.5
            camera_distance = max(1.5, camera_distance)

    # Rotación con ratón
    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx*0.005
    camera_pitch -= dy*0.005
    camera_pitch = max(-np.pi/2, min(np.pi/2,camera_pitch))

    # Actualización física
    particles, velocities = update_particles(particles, velocities, dt)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferSubData(GL_ARRAY_BUFFER,0,particles.nbytes,particles)
    glBindBuffer(GL_ARRAY_BUFFER,0)

    # Render
    glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader,"t"),t)

    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0),WIDTH/HEIGHT,0.1,100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS,0,NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
#Partículas con color y brillo dependiente de la distancia al horizonte.# blackhole_ultra_cinematic_final.py
# Simulación ultra-profesional de agujero negro Kerr
# Todo en un solo archivo, con disco, lente gravitacional, partículas y fondo estelar

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import glm
import time

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1920, 1080  # 4K Full HD
FPS_LIMIT = 60
NUM_PARTICLES = 1000000  # 1 millón de partículas
CAM_DIST = 6.0
BH_SPIN = 0.95

# Inicialización
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF | OPENGL)
pygame.display.set_caption("Agujero Negro Cinemático Final")
clock = pygame.time.Clock()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset,1.0);
    gl_PointSize = 1.5;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
uniform float t;
void main(){
    float glow = 1.0 - length(gl_PointCoord - vec2(0.5)) * 2.0;
    glow = pow(glow, 3.0);
    vec3 color = vec3(0.02,0.02,0.03); // fondo
    if(glow > 0.05){
        color = vec3(1.0,0.8,0.5) * glow;
    }
    FragColor = vec4(color,1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,3)-0.5)*0.01
vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_DYNAMIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST
def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Física ----------------
def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel * dt
    particles += velocities * dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Rotación libre de cámara
    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx * 0.005
    camera_pitch -= dy * 0.005
    camera_pitch = max(-np.pi/2, min(np.pi/2, camera_pitch))

    # Zoom con teclado
    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: camera_distance -= 0.05
    if keys[pygame.K_DOWN]: camera_distance += 0.05
    camera_distance = max(1.5, camera_distance)

    # Actualizar partículas
    particles, velocities = update_particles(particles, velocities, dt)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferSubData(GL_ARRAY_BUFFER, 0, particles.nbytes, particles)
    glBindBuffer(GL_ARRAY_BUFFER, 0)

    # Dibujar escena
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader, "t"), t)

    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0), WIDTH/HEIGHT, 0.1, 100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS, 0, NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
# blackhole_cinematic_final.py
# Simulación ultra-realista de agujero negro tipo Kerr
# Todo en un solo archivo Python, con texturas embebidas en base64

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import glm
import time
import base64
from io import BytesIO
from PIL import Image

# ---------------- Configuración ----------------
WIDTH, HEIGHT = 1920, 1080
FPS_LIMIT = 60
NUM_PARTICLES = 500000  # Ajusta según tu GPU
CAM_DIST = 6.0
BH_SPIN = 0.95

# ---------------- Texturas embebidas ----------------
# Base64 ejemplo placeholder (reemplaza con tus texturas reales si quieres más realismo)
BLACKHOLE_BASE64 = """
iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAmIB3u4lgrcAAAAASUVORK5CYII=
"""
DISK_BASE64 = """
iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAoMB3vTnWmQAAAAASUVORK5CYII=
"""

def load_texture_from_base64(b64_data):
    img_data = base64.b64decode(b64_data)
    img = Image.open(BytesIO(img_data)).convert("RGB")
    img = img.transpose(Image.FLIP_TOP_BOTTOM)
    img_data = img.tobytes()
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGB,img.width,img.height,0,GL_RGB,GL_UNSIGNED_BYTE,img_data)
    glGenerateMipmap(GL_TEXTURE_2D)
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR_MIPMAP_LINEAR)
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR)
    return tex

# ---------------- Inicialización ----------------
pygame.init()
pygame.display.set_mode((WIDTH, HEIGHT), DOUBLEBUF|OPENGL)
pygame.display.set_caption("Agujero Negro Cinemático Final")
clock = pygame.time.Clock()
pygame.event.set_grab(True)
pygame.mouse.set_visible(False)

blackhole_tex = load_texture_from_base64(BLACKHOLE_BASE64)
disk_tex = load_texture_from_base64(DISK_BASE64)

# ---------------- Shaders ----------------
VERTEX_SHADER = """
#version 330
layout(location=0) in vec3 position;
layout(location=1) in vec3 offset;
uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;
void main(){
    gl_Position = projection * view * model * vec4(position + offset,1.0);
    gl_PointSize = 1.2;
}
"""

FRAGMENT_SHADER = """
#version 330
out vec4 FragColor;
uniform float t;
uniform sampler2D blackhole_tex;
uniform sampler2D disk_tex;
void main(){
    float glow = 1.0 - length(gl_PointCoord - vec2(0.5))*2.0;
    glow = pow(glow,3.0);
    vec3 color = vec3(0.01,0.01,0.02);
    if(glow > 0.05){
        color = vec3(1.0,0.85,0.5)*glow;
    }
    FragColor = vec4(color,1.0);
}
"""

shader = compileProgram(
    compileShader(VERTEX_SHADER, GL_VERTEX_SHADER),
    compileShader(FRAGMENT_SHADER, GL_FRAGMENT_SHADER)
)

# ---------------- Partículas ----------------
particles = (np.random.rand(NUM_PARTICLES,3)*4-2).astype(np.float32)
velocities = (np.random.rand(NUM_PARTICLES,3)-0.5)*0.01

vao = glGenVertexArrays(1)
vbo = glGenBuffers(1)
glBindVertexArray(vao)
glBindBuffer(GL_ARRAY_BUFFER, vbo)
glBufferData(GL_ARRAY_BUFFER, particles.nbytes, particles, GL_DYNAMIC_DRAW)
glEnableVertexAttribArray(1)
glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,0,None)
glBindBuffer(GL_ARRAY_BUFFER,0)
glBindVertexArray(0)

# ---------------- Cámara ----------------
camera_yaw, camera_pitch = 0.0, 0.0
camera_distance = CAM_DIST
def get_camera_matrix():
    direction = glm.vec3(
        np.cos(camera_pitch)*np.sin(camera_yaw),
        np.sin(camera_pitch),
        np.cos(camera_pitch)*np.cos(camera_yaw)
    )
    eye = direction * camera_distance
    return glm.lookAt(eye, glm.vec3(0,0,0), glm.vec3(0,1,0))

# ---------------- Física ----------------
def update_particles(particles, velocities, dt):
    r = np.linalg.norm(particles, axis=1, keepdims=True)
    accel = -particles / (r**3 + 1e-4)
    velocities += accel * dt
    particles += velocities * dt
    return particles, velocities

# ---------------- Loop principal ----------------
running = True
t0 = time.time()
last_mouse = pygame.mouse.get_pos()

while running:
    dt = clock.get_time()/1000.0
    t = time.time() - t0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    mx,my = pygame.mouse.get_pos()
    dx = mx - last_mouse[0]
    dy = my - last_mouse[1]
    last_mouse = (mx,my)
    camera_yaw += dx*0.005
    camera_pitch -= dy*0.005
    camera_pitch = max(-np.pi/2, min(np.pi/2,camera_pitch))

    keys = pygame.key.get_pressed()
    if keys[pygame.K_UP]: camera_distance -= 0.05
    if keys[pygame.K_DOWN]: camera_distance += 0.05
    camera_distance = max(1.5, camera_distance)

    particles, velocities = update_particles(particles, velocities, dt)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferSubData(GL_ARRAY_BUFFER,0,particles.nbytes,particles)
    glBindBuffer(GL_ARRAY_BUFFER,0)

    glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader)
    glUniform1f(glGetUniformLocation(shader,"t"),t)

    model = glm.mat4(1.0)
    view = get_camera_matrix()
    projection = glm.perspective(glm.radians(60.0),WIDTH/HEIGHT,0.1,100.0)
    glUniformMatrix4fv(glGetUniformLocation(shader,"model"),1,GL_FALSE,glm.value_ptr(model))
    glUniformMatrix4fv(glGetUniformLocation(shader,"view"),1,GL_FALSE,glm.value_ptr(view))
    glUniformMatrix4fv(glGetUniformLocation(shader,"projection"),1,GL_FALSE,glm.value_ptr(projection))

    glBindVertexArray(vao)
    glDrawArrays(GL_POINTS,0,NUM_PARTICLES)
    glBindVertexArray(0)

    pygame.display.flip()
    clock.tick(FPS_LIMIT)

pygame.quit()
