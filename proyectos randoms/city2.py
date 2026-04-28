

import pygame
import sys
import random
import math
import json
import time
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Optional
import numpy as np

# ------------------------- CONFIGURACIÓN -------------------------
FPS = 30
WINDOW_W, WINDOW_H = 1280, 760
GRID_W, GRID_H = 30, 20  # tamaño del mapa (celdas)
TILE_SIZE = 32  # tamaño base de cada celda (escala antes del zoom)
PANEL_W = 320

# Consumos y costos (unidades arbitrarias)
CONSUMO_CASA = 1.0
CONSUMO_FABRICA = 4.0
PRODUCCION_SOLAR_BASE = 5.0  # por planta solar
PRODUCCION_HIDRO_BASE = 12.0
PRODUCCION_TERMICA_BASE = 20.0

COSTO_SOLAR = 1200.0
COSTO_HIDRO = 4000.0
COSTO_TERMICA = 7000.0

# Probabilidades para generación aleatoria
PROB_CALLE = 0.20
PROB_RESIDENCIAL = 0.30
PROB_COMERCIAL = 0.15
PROB_INDUSTRIAL = 0.10

# Colores (RGB)
COLOR_BG = (24, 30, 40)
COLOR_PANEL = (18, 24, 34)
COLOR_TEXT = (220, 220, 220)
COLOR_ROAD = (60, 60, 60)
COLOR_GRASS = (40, 80, 40)
COLOR_RES = (70, 130, 180)
COLOR_COM = (180, 150, 90)
COLOR_IND = (150, 50, 50)
COLOR_BUILDING_TOP = (200, 200, 200)
COLOR_CAR = (240, 200, 60)
COLOR_BUS = (200, 80, 200)
COLOR_RED = (200, 50, 50)
COLOR_GREEN = (50, 200, 80)
COLOR_BUTTON = (80, 90, 110)
COLOR_BUTTON_HOVER = (120, 130, 150)

# Semáforo timing
SEMAFORO_VERDE = 8  # segundos
SEMAFORO_AMARILLO = 2

# Cámara inicial
cam_x, cam_y = 0, 0
zoom = 1.0

# ------------------------- ESTRUCTURAS DE DATOS -------------------------

class TileType:
    VACIO = 0
    CALLE = 1
    RESIDENCIAL = 2
    COMERCIAL = 3
    INDUSTRIAL = 4
    PLANTA_SOLAR = 5
    PLANTA_HIDRO = 6
    PLANTA_TERMICA = 7

@dataclass
class Tile:
    x: int
    y: int
    tipo: int = TileType.VACIO
    altura: int = 1  # para efecto 3D
    activo: bool = True  # si tiene energia
    pollution: float = 0.0

@dataclass
class Semaforo:
    x: int
    y: int
    timer: float = 0.0
    state: str = "NS"  # "NS" green north-south or "EW" east-west

    def step(self, dt: float):
        self.timer += dt
        ciclo = SEMAFORO_VERDE + SEMAFORO_AMARILLO
        if self.state == "NS":
            if self.timer >= SEMAFORO_VERDE:
                if self.timer < SEMAFORO_VERDE + SEMAFORO_AMARILLO:
                    self.state = "NSY"  # amarillo
                else:
                    self.state = "EW"
                    self.timer = 0.0
        elif self.state == "EW":
            if self.timer >= SEMAFORO_VERDE:
                if self.timer < SEMAFORO_VERDE + SEMAFORO_AMARILLO:
                    self.state = "EWY"
                else:
                    self.state = "NS"
                    self.timer = 0.0
        elif self.state in ("NSY", "EWY"):
            if self.timer >= SEMAFORO_VERDE + SEMAFORO_AMARILLO:
                if self.state == "NSY":
                    self.state = "EW"
                else:
                    self.state = "NS"
                self.timer = 0.0

@dataclass
class Vehicle:
    id: int
    path: List[Tuple[int,int]]
    pos_idx: int = 0
    velocidad: float = 1.0  # celdas por segundo
    tipo: str = "car"  # 'car' o 'bus'
    waiting: bool = False
    pollute_rate: float = 0.1

    def current_cell(self):
        if self.pos_idx < len(self.path):
            return self.path[self.pos_idx]
        return None

    def next_cell(self):
        if self.pos_idx+1 < len(self.path):
            return self.path[self.pos_idx+1]
        return None

@dataclass
class Ciudad:
    grid: List[List[Tile]]
    semaforos: Dict[Tuple[int,int], Semaforo]
    vehicles: Dict[int, Vehicle]
    next_vehicle_id: int = 1
    tiempo: float = 0.0
    clima: str = "sol"  # 'sol', 'lluvia', 'tormenta'
    presupuesto: float = 10000.0

    def a_star(self, start: Tuple[int,int], goal: Tuple[int,int], permit_goal_nonroad: bool=False) -> Optional[List[Tuple[int,int]]]:
        # A* sobre la cuadrícula; por defecto solo calles son transitables.
        W, H = GRID_W, GRID_H
        def vecinos(n):
            x,y = n
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx,ny = x+dx, y+dy
                if 0 <= nx < W and 0 <= ny < H:
                    yield (nx,ny)
        def es_transitable(n):
            tx,ty = n
            if n == goal and permit_goal_nonroad:
                return True
            return self.grid[ty][tx].tipo == TileType.CALLE
        open_set = {start}
        came_from = {}
        gscore = {start:0}
        fscore = {start:abs(start[0]-goal[0])+abs(start[1]-goal[1])}
        while open_set:
            current = min(open_set, key=lambda o: fscore.get(o, 1e9))
            if current == goal:
                path = [current]
                while current in came_from:
                    current = came_from[current]
                    path.append(current)
                path.reverse()
                return path
            open_set.remove(current)
            for v in vecinos(current):
                if not es_transitable(v) and v != goal:
                    continue
                tentative = gscore[current] + 1
                if tentative < gscore.get(v, 1e9):
                    came_from[v] = current
                    gscore[v] = tentative
                    fscore[v] = tentative + abs(v[0]-goal[0])+abs(v[1]-goal[1])
                    open_set.add(v)
        return None

# ------------------------- INICIALIZACIÓN DE LA CIUDAD -------------------------

def generar_mapa_aleatorio() -> Ciudad:
    grid = [[Tile(x, y, TileType.VACIO, altura=random.randint(1,4)) for x in range(GRID_W)] for y in range(GRID_H)]
    semaforos = {}
    vehicles = {}

    # generar calles principales (retícula simple)
    for y in range(GRID_H):
        for x in range(GRID_W):
            if x % 5 == 0 or y % 5 == 0:
                grid[y][x].tipo = TileType.CALLE
                grid[y][x].altura = 0

    # rellenar zonas alrededor de calles
    for y in range(GRID_H):
        for x in range(GRID_W):
            if grid[y][x].tipo != TileType.CALLE:
                r = random.random()
                if r < PROB_RESIDENCIAL:
                    grid[y][x].tipo = TileType.RESIDENCIAL
                    grid[y][x].altura = random.randint(2,6)
                elif r < PROB_RESIDENCIAL + PROB_COMERCIAL:
                    grid[y][x].tipo = TileType.COMERCIAL
                    grid[y][x].altura = random.randint(3,8)
                elif r < PROB_RESIDENCIAL + PROB_COMERCIAL + PROB_INDUSTRIAL:
                    grid[y][x].tipo = TileType.INDUSTRIAL
                    grid[y][x].altura = random.randint(3,9)
                else:
                    grid[y][x].tipo = TileType.VACIO
                    grid[y][x].altura = 1

    # colocar algunas plantas de energia
    for _ in range(3):
        px = random.randint(0, GRID_W-1)
        py = random.randint(0, GRID_H-1)
        grid[py][px].tipo = random.choice([TileType.PLANTA_SOLAR, TileType.PLANTA_HIDRO, TileType.PLANTA_TERMICA])
        grid[py][px].altura = 1

    # crear semaforos en intersecciones de calles (cuando ambos modulo son 0)
    for y in range(GRID_H):
        for x in range(GRID_W):
            if grid[y][x].tipo == TileType.CALLE:
                neigh_roads = 0
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    nx,ny = x+dx,y+dy
                    if 0<=nx<GRID_W and 0<=ny<GRID_H and grid[ny][nx].tipo == TileType.CALLE:
                        neigh_roads += 1
                if neigh_roads >= 3:
                    semaforos[(x,y)] = Semaforo(x,y)

    ciudad = Ciudad(grid,semaforos,vehicles)
    return ciudad

ciudad = generar_mapa_aleatorio()

# ------------------------- VEHÍCULOS Y TRÁFICO -------------------------

def spawn_vehicle(ciudad: Ciudad, origin: Tuple[int,int], dest: Tuple[int,int], tipo='car') -> Optional[int]:
    # intención: generar solo si origen y destino son alcanzables
    path = ciudad.a_star(origin, dest, permit_goal_nonroad=True)
    if not path:
        return None
    vid = ciudad.next_vehicle_id
    ciudad.next_vehicle_id += 1
    v = Vehicle(vid, path, pos_idx=0, velocidad=1.0 + random.random()*0.5, tipo=tipo, pollute_rate=0.05 if tipo=='car' else 0.15)
    ciudad.vehicles[vid] = v
    return vid

# rutina que avanza vehículos (mejorada: replan cuando hay bloqueo)
def step_vehicles(ciudad: Ciudad, dt: float):
    occ = {}
    for v in ciudad.vehicles.values():
        c = v.current_cell()
        if c:
            occ[c] = occ.get(c, []) + [v.id]

    to_remove = []
    for v in list(ciudad.vehicles.values()):
        if v.pos_idx >= len(v.path)-1:
            to_remove.append(v.id)
            continue
        cur = v.current_cell()
        nex = v.next_cell()
        if nex is None:
            to_remove.append(v.id)
            continue
        sx,sy = nex
        sem = ciudad.semaforos.get((sx,sy))
        dx = nex[0]-cur[0]
        dy = nex[1]-cur[1]
        bloqueado = False
        if sem:
            if sem.state == 'NS' and dx != 0:
                bloqueado = True
            if sem.state == 'EW' and dy != 0:
                bloqueado = True
            if sem.state in ('NSY','EWY') and random.random() < 0.5:
                bloqueado = False
        if occ.get(nex):
            # replan: intentar generar un nuevo camino desde la celda actual hasta destino (última celda de path)
            goal = v.path[-1]
            nueva = ciudad.a_star(cur, goal, permit_goal_nonroad=True)
            if nueva and len(nueva) > 1:
                # si la nueva ruta inmediatamente da otra siguiente celda diferente a la bloqueada, usarla
                if nueva[1] != nex:
                    v.path = nueva
                    v.pos_idx = 0
                    occ[cur] = [vid for vid in occ.get(cur, []) if vid != v.id]  # ajustar ocup
                    continue
            bloqueado = True
        if bloqueado:
            v.waiting = True
            continue
        v.waiting = False
        if random.random() < min(1.0, v.velocidad*dt):
            v.pos_idx += 1
            tx,ty = v.current_cell()
            ciudad.grid[ty][tx].pollution += v.pollute_rate

    for vid in to_remove:
        if vid in ciudad.vehicles:
            del ciudad.vehicles[vid]

# spawn periódico de vehículos simples para mantener tráfico
spawn_timer = 0.0

# ------------------------- ENERGÍA -------------------------

def calcular_energia(ciudad: Ciudad) -> Tuple[float,float,Dict[str,float]]:
    produccion = 0.0
    consumo = 0.0
    desglose = {'solar':0.0,'hidro':0.0,'termica':0.0}
    for y in range(GRID_H):
        for x in range(GRID_W):
            t = ciudad.grid[y][x].tipo
            if t == TileType.PLANTA_SOLAR:
                factor_clima = 1.0 if ciudad.clima == 'sol' else (0.5 if ciudad.clima == 'lluvia' else 0.2)
                produccion += PRODUCCION_SOLAR_BASE * factor_clima
                desglose['solar'] += PRODUCCION_SOLAR_BASE * factor_clima
            elif t == TileType.PLANTA_HIDRO:
                produccion += PRODUCCION_HIDRO_BASE
                desglose['hidro'] += PRODUCCION_HIDRO_BASE
            elif t == TileType.PLANTA_TERMICA:
                produccion += PRODUCCION_TERMICA_BASE
                desglose['termica'] += PRODUCCION_TERMICA_BASE
            elif t == TileType.RESIDENCIAL:
                consumo += CONSUMO_CASA
            elif t == TileType.INDUSTRIAL:
                consumo += CONSUMO_FABRICA
            elif t == TileType.COMERCIAL:
                consumption = CONSUMO_CASA * 1.5
                consumo += consumption
    return produccion, consumo, desglose

# ------------------------- CLIMA -------------------------

clima_timer = 0.0
clima_change_interval = 30.0  # segundos entre cambios aleatorios

def step_clima(ciudad: Ciudad, dt: float):
    global clima_timer
    clima_timer += dt
    if clima_timer >= clima_change_interval:
        clima_timer = 0.0
        r = random.random()
        if r < 0.6:
            ciudad.clima = 'sol'
        elif r < 0.9:
            ciudad.clima = 'lluvia'
        else:
            ciudad.clima = 'tormenta'

# ------------------------- GUARDAR / CARGAR -------------------------

def guardar_ciudad(ciudad: Ciudad, filename: str):
    data = {
        'grid': [[{'tipo':cell.tipo,'altura':cell.altura,'activo':cell.activo,'pollution':cell.pollution} for cell in row] for row in ciudad.grid],
        'semaforos':[{'x':s.x,'y':s.y,'timer':s.timer,'state':s.state} for s in ciudad.semaforos.values()],
        'vehicles':[{'id':v.id,'path':v.path,'pos_idx':v.pos_idx,'velocidad':v.velocidad,'tipo':v.tipo} for v in ciudad.vehicles.values()],
        'tiempo':ciudad.tiempo,'clima':ciudad.clima,'presupuesto':ciudad.presupuesto
    }
    with open(filename,'w',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)

def cargar_ciudad(filename: str) -> Ciudad:
    with open(filename,'r',encoding='utf-8') as f:
        data = json.load(f)
    grid = [[Tile(x,y,cell['tipo'],cell.get('altura',1),cell.get('activo',True),cell.get('pollution',0.0)) for x,cell in enumerate(row)] for y,row in enumerate(data['grid'])]
    sems = {}
    for s in data.get('semaforos',[]):
        sems[(s['x'],s['y'])] = Semaforo(s['x'],s['y'],timer=s.get('timer',0.0),state=s.get('state','NS'))
    vehicles = {}
    for v in data.get('vehicles',[]):
        vid = v['id']
        vehicles[vid] = Vehicle(vid, v['path'], pos_idx=v.get('pos_idx',0), velocidad=v.get('velocidad',1.0), tipo=v.get('tipo','car'))
    c = Ciudad(grid,sems,vehicles,tiempo=data.get('tiempo',0.0),clima=data.get('clima','sol'),presupuesto=data.get('presupuesto',10000.0))
    return c

# ------------------------- RENDER ("3D" simple con pygame) -------------------------

pygame.init()
FONT = pygame.font.SysFont('dejavusans', 16)
SMALL = pygame.font.SysFont('dejavusans', 14)
screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
pygame.display.set_caption('Simulador de Ciudad Inteligente - 3D simple (pygame)')
clock = pygame.time.Clock()

# util para transformar coordenadas del grid a pantalla
def world_to_screen(wx, wy, w=1):
    sx = (wx * TILE_SIZE - cam_x) * zoom
    sy = (wy * TILE_SIZE - cam_y) * zoom
    return int(sx), int(sy)

def draw_text(surf, text, pos, size=16, color=COLOR_TEXT):
    f = FONT if size>=16 else SMALL
    r = f.render(text, True, color)
    surf.blit(r, pos)

# Dibuja la rejilla con efecto de altura
def render_ciudad(ciudad: Ciudad, surf):
    surf.fill(COLOR_BG)
    for y in range(GRID_H):
        for x in range(GRID_W):
            tile = ciudad.grid[y][x]
            sx,sy = world_to_screen(x,y)
            rect = pygame.Rect(sx, sy, int(TILE_SIZE*zoom), int(TILE_SIZE*zoom))
            if tile.tipo == TileType.CALLE:
                pygame.draw.rect(surf, COLOR_ROAD, rect)
            elif tile.tipo == TileType.VACIO:
                pygame.draw.rect(surf, COLOR_GRASS, rect)
            elif tile.tipo == TileType.RESIDENCIAL:
                h = int(tile.altura * 4 * zoom)
                roof = pygame.Rect(sx, sy - h, int(TILE_SIZE*zoom), int(TILE_SIZE*zoom))
                pygame.draw.rect(surf, darken(COLOR_RES, tile.altura*0.1), roof)
                pygame.draw.rect(surf, COLOR_BUILDING_TOP, (sx, sy - h - 4, int(TILE_SIZE*zoom), 4))
            elif tile.tipo == TileType.COMERCIAL:
                h = int(tile.altura * 5 * zoom)
                roof = pygame.Rect(sx, sy - h, int(TILE_SIZE*zoom), int(TILE_SIZE*zoom))
                pygame.draw.rect(surf, darken(COLOR_COM, tile.altura*0.12), roof)
                pygame.draw.rect(surf, COLOR_BUILDING_TOP, (sx, sy - h - 4, int(TILE_SIZE*zoom), 4))
            elif tile.tipo == TileType.INDUSTRIAL:
                h = int(tile.altura * 6 * zoom)
                roof = pygame.Rect(sx, sy - h, int(TILE_SIZE*zoom), int(TILE_SIZE*zoom))
                pygame.draw.rect(surf, darken(COLOR_IND, tile.altura*0.15), roof)
                pygame.draw.rect(surf, COLOR_BUILDING_TOP, (sx, sy - h - 4, int(TILE_SIZE*zoom), 4))
            elif tile.tipo in (TileType.PLANTA_SOLAR, TileType.PLANTA_HIDRO, TileType.PLANTA_TERMICA):
                pygame.draw.rect(surf, (120,120,120), rect)
                draw_text(surf, planta_nombre(tile.tipo), (sx+2,sy+2), 12)
            if tile.pollution > 0.1:
                alpha = min(180, int(tile.pollution*15))
                s = pygame.Surface((int(TILE_SIZE*zoom), int(TILE_SIZE*zoom)), pygame.SRCALPHA)
                s.fill((150,0,0,alpha))
                surf.blit(s, (sx,sy))

    for (x,y), s in ciudad.semaforos.items():
        sx,sy = world_to_screen(x,y)
        center = (sx + int(TILE_SIZE*zoom/2), sy + int(TILE_SIZE*zoom/2))
        color = COLOR_GREEN if s.state in ('NS','EW') else COLOR_RED if s.state in ('NSY','EWY') else COLOR_RED
        pygame.draw.circle(surf, color, center, max(3,int(4*zoom)))

    for v in ciudad.vehicles.values():
        cell = v.current_cell()
        if not cell: continue
        sx,sy = world_to_screen(cell[0], cell[1])
        r = pygame.Rect(sx+4, sy+4, int(TILE_SIZE*zoom)-8, int(TILE_SIZE*zoom)-8)
        if v.tipo == 'car':
            pygame.draw.rect(surf, COLOR_CAR, r)
        else:
            pygame.draw.rect(surf, COLOR_BUS, r)

# util: oscurecer color
def darken(col, factor):
    r,g,b = col
    r = max(0,int(r*(1-factor)))
    g = max(0,int(g*(1-factor)))
    b = max(0,int(b*(1-factor)))
    return (r,g,b)

def planta_nombre(t):
    if t == TileType.PLANTA_SOLAR: return 'Solar'
    if t == TileType.PLANTA_HIDRO: return 'Hidro'
    if t == TileType.PLANTA_TERMICA: return 'Térmica'
    return 'Planta'

# ------------------------- INTERFAZ Y EVENTOS (MEJORADO) -------------------------

mode_edit = False
selected_tile_type = TileType.RESIDENCIAL
last_mouse = (0,0)

# Definir botones del panel (posición relativa al panel)
botones = {
    'solar': {'rect': pygame.Rect(WINDOW_W-PANEL_W+20, 380, 120, 30), 'label': f'Construir Solar ${COSTO_SOLAR:.0f}'},
    'hidro': {'rect': pygame.Rect(WINDOW_W-PANEL_W+20, 420, 120, 30), 'label': f'Construir Hidro ${COSTO_HIDRO:.0f}'},
    'term': {'rect': pygame.Rect(WINDOW_W-PANEL_W+20, 460, 140, 30), 'label': f'Construir Térmica ${COSTO_TERMICA:.0f}'},
    'guardar': {'rect': pygame.Rect(WINDOW_W-PANEL_W+20, 510, 120, 28), 'label': 'Guardar ciudad'},
    'cargar': {'rect': pygame.Rect(WINDOW_W-PANEL_W+160, 510, 120, 28), 'label': 'Cargar ciudad'},
}

modo_juego = False

def pantalla_panel(ciudad: Ciudad, surf):
    panel = pygame.Surface((PANEL_W, WINDOW_H))
    panel.fill(COLOR_PANEL)
    produccion, consumo, desg = calcular_energia(ciudad)
    draw_text(panel, f"Tiempo: {int(ciudad.tiempo)}s", (10,10))
    draw_text(panel, f"Clima: {ciudad.clima}", (10,30))
    draw_text(panel, f"Vehículos: {len(ciudad.vehicles)}", (10,50))
    draw_text(panel, f"Producción: {produccion:.1f}", (10,80))
    draw_text(panel, f"Consumo: {consumo:.1f}", (10,100))
    draw_text(panel, f"Presupuesto: ${ciudad.presupuesto:.2f}", (10,130))
    draw_text(panel, f"Solar: {desg['solar']:.1f}", (10,160))
    draw_text(panel, f"Hidro: {desg['hidro']:.1f}", (10,180))
    draw_text(panel, f"Térmica: {desg['termica']:.1f}", (10,200))
    draw_text(panel, "Controles:", (10,240))
    draw_text(panel, "- E: alternar modo editar", (10,260))
    draw_text(panel, "- Clic izq en mapa: editar / spawn vehículo", (10,280))
    draw_text(panel, "- Botones: construir plantas / guardar / cargar", (10,300))
    draw_text(panel, f"Modo juego: {'ON' if modo_juego else 'OFF'} (G para alternar)", (10,330))

    # dibujar botones
    mx,my = pygame.mouse.get_pos()
    for key,b in botones.items():
        rect = b['rect']
        # hover si mouse encima
        hover = rect.collidepoint(mx,my)
        color = COLOR_BUTTON_HOVER if hover else COLOR_BUTTON
        pygame.draw.rect(surf, color, rect)
        draw_text(surf, b['label'], (rect.x+6, rect.y+6))
 
    surf.blit(panel, (WINDOW_W-PANEL_W, 0))

# Acción de construir planta si hay presupuesto y celda válida

def construir_planta_en(ciudad: Ciudad, gx:int, gy:int, tipo_planta:int) -> bool:
    tile = ciudad.grid[gy][gx]
    # no construir sobre calles
    if tile.tipo == TileType.CALLE:
        return False
    costo = COSTO_SOLAR if tipo_planta==TileType.PLANTA_SOLAR else COSTO_HIDRO if tipo_planta==TileType.PLANTA_HIDRO else COSTO_TERMICA
    if ciudad.presupuesto < costo:
        return False
    ciudad.presupuesto -= costo
    tile.tipo = tipo_planta
    tile.altura = 1
    tile.pollution = 0.0
    return True

# ------------------------- BUCLE PRINCIPAL (MEJORADO) -------------------------

def main_loop(ciudad: Ciudad):
    global cam_x, cam_y, zoom, spawn_timer, modo_juego, mode_edit, selected_tile_type, last_mouse
    running = True
    last_time = time.time()
    while running:
        now = time.time()
        dt = now - last_time
        last_time = now
        ciudad.tiempo += dt

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_e:
                    mode_edit = not mode_edit
                elif event.key == pygame.K_r:
                    ciudad = generar_mapa_aleatorio()
                elif event.key == pygame.K_s:
                    guardar_ciudad(ciudad, 'ciudad_guardada.json')
                elif event.key == pygame.K_l:
                    try:
                        c = cargar_ciudad('ciudad_guardada.json')
                        ciudad.grid = c.grid
                        ciudad.semaforos = c.semaforos
                        ciudad.vehicles = c.vehicles
                        ciudad.presupuesto = c.presupuesto
                    except Exception as ex:
                        print('Error cargando:', ex)
                elif event.key == pygame.K_g:
                    modo_juego = not modo_juego
                elif event.key == pygame.K_PLUS or event.key == pygame.K_EQUALS:
                    zoom *= 1.1
                elif event.key == pygame.K_MINUS:
                    zoom /= 1.1
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx,my = event.pos
                # si clic en panel -> botones interactivos
                if mx >= WINDOW_W - PANEL_W:
                    for key,b in botones.items():
                        if b['rect'].collidepoint(mx,my):
                            if key == 'solar':
                                # colocar planta: esperar a que el usuario haga clic en el mapa para elegir celda
                                print('Seleccione en el mapa la celda para construir planta solar (clic izquierdo).')
                                waiting_for_build('solar', ciudad)
                            elif key == 'hidro':
                                print('Seleccione en el mapa la celda para construir planta hidroeléctrica (clic izquierdo).')
                                waiting_for_build('hidro', ciudad)
                            elif key == 'term':
                                print('Seleccione en el mapa la celda para construir planta térmica (clic izquierdo).')
                                waiting_for_build('term', ciudad)
                            elif key == 'guardar':
                                guardar_ciudad(ciudad, 'ciudad_guardada.json')
                                print('Ciudad guardada.')
                            elif key == 'cargar':
                                try:
                                    c = cargar_ciudad('ciudad_guardada.json')
                                    ciudad.grid = c.grid
                                    ciudad.semaforos = c.semaforos
                                    ciudad.vehicles = c.vehicles
                                    ciudad.presupuesto = c.presupuesto
                                    print('Ciudad cargada.')
                                except Exception as ex:
                                    print('Error cargando:', ex)
                    continue

                if event.button == 1:
                    if mx > WINDOW_W - PANEL_W:
                        pass
                    else:
                        gx = int((mx/zoom + cam_x) // TILE_SIZE)
                        gy = int((my/zoom + cam_y) // TILE_SIZE)
                        if 0 <= gx < GRID_W and 0 <= gy < GRID_H:
                            if mode_edit:
                                ciudad.grid[gy][gx].tipo = selected_tile_type
                            else:
                                dest = encontrar_celda_de_tipo(ciudad, TileType.CALLE)
                                if dest:
                                    spawn_vehicle(ciudad, (gx,gy), dest, tipo='car')
                elif event.button == 3:
                    order = [TileType.RESIDENCIAL, TileType.COMERCIAL, TileType.INDUSTRIAL, TileType.PLANTA_SOLAR, TileType.PLANTA_HIDRO, TileType.PLANTA_TERMICA]
                    idx = order.index(selected_tile_type) if selected_tile_type in order else 0
                    selected_tile_type = order[(idx+1)%len(order)]
                elif event.button == 4:
                    zoom *= 1.1
                elif event.button == 5:
                    zoom /= 1.1
            elif event.type == pygame.MOUSEMOTION:
                if pygame.mouse.get_pressed()[1]:
                    dx,dy = event.rel
                    cam_x -= dx/zoom
                    cam_y -= dy/zoom

        for s in ciudad.semaforos.values():
            s.step(dt)

        step_clima(ciudad, dt)

        spawn_timer += dt
        if spawn_timer >= 1.0:
            spawn_timer = 0.0
            entradas = []
            for x in range(GRID_W):
                if ciudad.grid[0][x].tipo == TileType.CALLE:
                    entradas.append((x,0))
                if ciudad.grid[GRID_H-1][x].tipo == TileType.CALLE:
                    entradas.append((x,GRID_H-1))
            for y in range(GRID_H):
                if ciudad.grid[y][0].tipo == TileType.CALLE:
                    entradas.append((0,y))
                if ciudad.grid[y][GRID_W-1].tipo == TileType.CALLE:
                    entradas.append((GRID_W-1,y))
            if entradas:
                o = random.choice(entradas)
                dest = encontrar_celda_de_tipo(ciudad, TileType.RESIDENCIAL)
                if dest:
                    spawn_vehicle(ciudad, o, dest, tipo='car' if random.random()<0.85 else 'bus')

        step_vehicles(ciudad, dt)

        produccion, consumo, desg = calcular_energia(ciudad)
        if produccion < consumo:
            deficit = consumo - produccion
            for y in range(GRID_H):
                for x in range(GRID_W):
                    t = ciudad.grid[y][x]
                    if t.tipo == TileType.INDUSTRIAL and t.activo:
                        t.activo = False
                        deficit -= CONSUMO_FABRICA
                        if deficit <= 0:
                            break
                if deficit <= 0:
                    break
            if deficit > 0:
                for y in range(GRID_H):
                    for x in range(GRID_W):
                        t = ciudad.grid[y][x]
                        if t.tipo == TileType.RESIDENCIAL and t.activo:
                            t.activo = False
                            deficit -= CONSUMO_CASA
                            if deficit <= 0:
                                break
                    if deficit <= 0:
                        break
        else:
            for y in range(GRID_H):
                for x in range(GRID_W):
                    ciudad.grid[y][x].activo = True

        for y in range(GRID_H):
            for x in range(GRID_W):
                ciudad.grid[y][x].pollution *= 0.995

        render_ciudad(ciudad, screen)
        pantalla_panel(ciudad, screen)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit()

# util: espera y construye (bloqueante breve) - implementado simple para UX en este archivo

def waiting_for_build(tipo_str: str, ciudad: Ciudad):
    construyendo = True
    prompt = f"Clic izquierdo en el mapa para colocar {tipo_str} o ESC para cancelar."
    print(prompt)
    while construyendo:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                construyendo = False
                return
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx,my = event.pos
                if mx >= WINDOW_W - PANEL_W:
                    continue
                gx = int((mx/zoom + cam_x) // TILE_SIZE)
                gy = int((my/zoom + cam_y) // TILE_SIZE)
                if 0 <= gx < GRID_W and 0 <= gy < GRID_H:
                    tipo = TileType.PLANTA_SOLAR if tipo_str=='solar' else TileType.PLANTA_HIDRO if tipo_str=='hidro' else TileType.PLANTA_TERMICA
                    ok = construir_planta_en(ciudad, gx, gy, tipo)
                    if ok:
                        print(f'Planta {tipo_str} construida en ({gx},{gy}).')
                    else:
                        print('No se pudo construir (posible coste insuficiente o celda no válida).')
                    construyendo = False
                    return
        # renderizar para que no parezca colgado
        render_ciudad(ciudad, screen)
        pantalla_panel(ciudad, screen)
        pygame.display.flip()
        clock.tick(FPS)

# util: encuentra una celda del tipo dado (aleatoria)
def encontrar_celda_de_tipo(ciudad: Ciudad, tipo: int) -> Optional[Tuple[int,int]]:
    matches = [(x,y) for y in range(GRID_H) for x in range(GRID_W) if ciudad.grid[y][x].tipo == tipo]
    return random.choice(matches) if matches else None

# ------------------------- PUNTO DE ENTRADA -------------------------

if __name__ == '__main__':
    try:
        main_loop(ciudad)
    except Exception as e:
        print('Ocurrió un error en el simulador:', e)
        raise
