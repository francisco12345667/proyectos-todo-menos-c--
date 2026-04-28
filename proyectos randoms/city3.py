"""
Simulador de Ciudad Inteligente 3D - Un solo archivo .py
Compatible con Python 3.10.10
Versión pulida: código más limpio, modular y legible
"""

# ------------------------- IMPORTS -------------------------
import sys, random, math, json, time
from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional

# Dependencias de terceros
try:
    import pygame
    from pygame.locals import *
    from OpenGL.GL import *
    from OpenGL.GLU import *
    OPENGL_AVAILABLE = True
except ImportError:
    try:
        import pygame
        from pygame.locals import *
        OPENGL_AVAILABLE = False
    except ImportError:
        raise ImportError("Instale pygame (y opcional PyOpenGL) con:\n pip install pygame numpy PyOpenGL PyOpenGL_accelerate")

import numpy as np

# ------------------------- CONFIGURACIÓN -------------------------
FPS = 30
WINDOW_W, WINDOW_H = 1280, 760
GRID_W, GRID_H = 24, 16
TILE_SIZE = 1.0
PANEL_W = 320

# Consumos y costos
CONSUMO_CASA = 1.0
CONSUMO_FABRICA = 4.0
PRODUCCION_SOLAR_BASE = 5.0
PRODUCCION_HIDRO_BASE = 12.0
PRODUCCION_TERMICA_BASE = 20.0
COSTO_SOLAR = 1200.0
COSTO_HIDRO = 4000.0
COSTO_TERMICA = 7000.0

# Probabilidades de generación
PROB_RESIDENCIAL = 0.3
PROB_COMERCIAL = 0.15
PROB_INDUSTRIAL = 0.1

# Semáforos
SEMAFORO_VERDE = 8
SEMAFORO_AMARILLO = 2

# Cámara 3D
cam_rot_x, cam_rot_y = 45.0, -45.0
cam_dist = 40.0
cam_center = [GRID_W*TILE_SIZE/2, 0.0, GRID_H*TILE_SIZE/2]

# Colores RGB normalizados
def rgb(c): return tuple([v/255.0 for v in c])

COLOR_BG = rgb((24,30,40))
COLOR_ROAD = rgb((60,60,60))
COLOR_GRASS = rgb((40,80,40))
COLOR_RES = rgb((70,130,180))
COLOR_COM = rgb((180,150,90))
COLOR_IND = rgb((150,50,50))
COLOR_CAR = rgb((240,200,60))
COLOR_BUS = rgb((200,80,200))
COLOR_WHITE = (1.0,1.0,1.0)

# ------------------------- ESTRUCTURAS -------------------------
class TileType:
    VACIO, CALLE, RESIDENCIAL, COMERCIAL, INDUSTRIAL, PLANTA_SOLAR, PLANTA_HIDRO, PLANTA_TERMICA = range(8)

@dataclass
class Tile:
    x:int
    y:int
    tipo:int = TileType.VACIO
    altura:int = 1
    activo:bool = True
    pollution:float = 0.0

@dataclass
class Semaforo:
    x:int
    y:int
    timer:float = 0.0
    state:str = 'NS'
    def step(self, dt:float):
        self.timer += dt
        if self.state == 'NS':
            if self.timer >= SEMAFORO_VERDE:
                self.state = 'NSY' if self.timer < SEMAFORO_VERDE+SEMAFORO_AMARILLO else 'EW'; self.timer = 0.0 if self.timer >= SEMAFORO_VERDE+SEMAFORO_AMARILLO else self.timer
        elif self.state == 'EW':
            if self.timer >= SEMAFORO_VERDE:
                self.state = 'EWY' if self.timer < SEMAFORO_VERDE+SEMAFORO_AMARILLO else 'NS'; self.timer = 0.0 if self.timer >= SEMAFORO_VERDE+SEMAFORO_AMARILLO else self.timer
        elif self.state in ('NSY','EWY'):
            self.state = 'EW' if self.state=='NSY' else 'NS'; self.timer=0.0

@dataclass
class Vehicle:
    id:int
    path:List[Tuple[int,int]]
    pos_idx:int = 0
    velocidad:float = 1.0
    tipo:str = 'car'
    pollute_rate:float = 0.05
    def current_cell(self): return self.path[self.pos_idx] if self.pos_idx<len(self.path) else None
    def next_cell(self): return self.path[self.pos_idx+1] if self.pos_idx+1<len(self.path) else None

@dataclass
class Ciudad:
    grid:List[List[Tile]]
    semaforos:Dict[Tuple[int,int], Semaforo]
    vehicles:Dict[int, Vehicle]
    next_vehicle_id:int = 1
    tiempo:float = 0.0
    clima:str = 'sol'
    presupuesto:float = 10000.0

    # ------------------------- PATHFINDING -------------------------
    def a_star(self, start:Tuple[int,int], goal:Tuple[int,int], permit_goal_nonroad=False) -> Optional[List[Tuple[int,int]]]:
        W,H = GRID_W, GRID_H
        def vecinos(n):
            x,y=n
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx,ny=x+dx,y+dy
                if 0<=nx<W and 0<=ny<H: yield (nx,ny)
        def transitable(n):
            if n==goal and permit_goal_nonroad: return True
            tx,ty=n; return self.grid[ty][tx].tipo==TileType.CALLE
        open_set={start}; came={}; g={start:0}; f={start:abs(start[0]-goal[0])+abs(start[1]-goal[1])}
        while open_set:
            current=min(open_set,key=lambda o:f.get(o,1e9))
            if current==goal:
                path=[current]
                while current in came: current=came[current]; path.append(current)
                return path[::-1]
            open_set.remove(current)
            for v in vecinos(current):
                if not transitable(v) and v!=goal: continue
                tentative=g[current]+1
                if tentative<g.get(v,1e9):
                    came[v]=current; g[v]=tentative; f[v]=tentative+abs(v[0]-goal[0])+abs(v[1]-goal[1])
                    open_set.add(v)
        return None

# ------------------------- GENERACIÓN DE MAPA -------------------------
def generar_mapa_aleatorio() -> Ciudad:
    grid=[[Tile(x,y,TileType.VACIO,altura=random.randint(1,4)) for x in range(GRID_W)] for y in range(GRID_H)]
    sems={}; vehicles={}
    # calles
    for y in range(GRID_H):
        for x in range(GRID_W):
            if x%4==0 or y%4==0: grid[y][x].tipo=TileType.CALLE; grid[y][x].altura=0
    # zonas
    for y in range(GRID_H):
        for x in range(GRID_W):
            t=grid[y][x]
            if t.tipo==TileType.CALLE: continue
            r=random.random()
            if r<PROB_RESIDENCIAL: t.tipo=TileType.RESIDENCIAL; t.altura=random.randint(2,6)
            elif r<PROB_RESIDENCIAL+PROB_COMERCIAL: t.tipo=TileType.COMERCIAL; t.altura=random.randint(3,8)
            elif r<PROB_RESIDENCIAL+PROB_COMERCIAL+PROB_INDUSTRIAL: t.tipo=TileType.INDUSTRIAL; t.altura=random.randint(3,9)
            else: t.tipo=TileType.VACIO; t.altura=1
    # plantas
    for _ in range(3):
        px=random.randint(0,GRID_W-1); py=random.randint(0,GRID_H-1)
        grid[py][px].tipo=random.choice([TileType.PLANTA_SOLAR,TileType.PLANTA_HIDRO,TileType.PLANTA_TERMICA])
    return Ciudad(grid,sems,vehicles)

# ------------------------- RENDER -------------------------
def dibujar_tile(t:Tile):
    x,y,z= t.x*TILE_SIZE, t.altura/2, t.y*TILE_SIZE
    s=TILE_SIZE
    color={TileType.VACIO:COLOR_GRASS,TileType.CALLE:COLOR_ROAD,TileType.RESIDENCIAL:COLOR_RES,
           TileType.COMERCIAL:COLOR_COM,TileType.INDUSTRIAL:COLOR_IND,
           TileType.PLANTA_SOLAR:rgb((255,255,0)),TileType.PLANTA_HIDRO:rgb((0,0,255)),
           TileType.PLANTA_TERMICA:rgb((200,0,0))}.get(t.tipo,COLOR_GRASS)
    glColor3fv(color)
    glPushMatrix()
    glTranslatef(x,y,z)
    glScalef(s,t.altura,s)
    glutSolidCube(1)
    glPopMatrix()

# ------------------------- MAIN -------------------------
def main():
    ciudad = generar_mapa_aleatorio()
    pygame.init()
    screen=pygame.display.set_mode((WINDOW_W,WINDOW_H),DOUBLEBUF|OPENGL if OPENGL_AVAILABLE else 0)
    clock=pygame.time.Clock()
    running=True
    while running:
        dt=clock.tick(FPS)/1000.0
        for e in pygame.event.get():
            if e.type==QUIT: running=False
        if OPENGL_AVAILABLE:
            glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT)
            glLoadIdentity()
            gluLookAt(cam_center[0]+cam_dist*math.cos(math.radians(cam_rot_y))*math.cos(math.radians(cam_rot_x)),
                      cam_center[1]+cam_dist*math.sin(math.radians(cam_rot_x)),
                      cam_center[2]+cam_dist*math.sin(math.radians(cam_rot_y))*math.cos(math.radians(cam_rot_x)),
                      cam_center[0],cam_center[1],cam_center[2],0,1,0)
            for row in ciudad.grid:
                for t in row:
                    dibujar_tile(t)
            pygame.display.flip()
        else:
            screen.fill((40,40,50))
            pygame.display.flip()
    pygame.quit()

if __name__=="__main__":
    main()
