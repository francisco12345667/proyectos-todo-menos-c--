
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

# Consumos base (unidades arbitrarias)
CONSUMO_CASA = 1.0
CONSUMO_FABRICA = 4.0
PRODUCCION_SOLAR_BASE = 5.0  # por planta solar
PRODUCCION_HIDRO_BASE = 12.0
PRODUCCION_TERMICA_BASE = 20.0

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
            # permanece en amarillo hasta que timer sobrepase verde+amarillo
            if self.timer >= SEMAFORO_VERDE + SEMAFORO_AMARILLO:
                # cambiar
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

    def a_star(self, start: Tuple[int,int], goal: Tuple[int,int]) -> Optional[List[Tuple[int,int]]]:
        # A* sobre la cuadrícula considerando solo calles como transitable
        W, H = GRID_W, GRID_H
        def vecinos(n):
            x,y = n
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx,ny = x+dx, y+dy
                if 0 <= nx < W and 0 <= ny < H:
                    yield (nx,ny)
        def es_transitable(n):
            tx,ty = n
            return self.grid[ty][tx].tipo == TileType.CALLE
        open_set = {start}
        came_from = {}
        gscore = {start:0}
        fscore = {start:abs(start[0]-goal[0])+abs(start[1]-goal[1])}
        while open_set:
            current = min(open_set, key=lambda o: fscore.get(o, 1e9))
            if current == goal:
                # reconstruir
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
                # si hay calle en dos direcciones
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
    path = ciudad.a_star(origin, dest)
    if not path:
        return None
    vid = ciudad.next_vehicle_id
    ciudad.next_vehicle_id += 1
    v = Vehicle(vid, path, pos_idx=0, velocidad=1.0 + random.random()*0.5, tipo=tipo, pollute_rate=0.05 if tipo=='car' else 0.15)
    ciudad.vehicles[vid] = v
    return vid

# rutina que avanza vehículos (simplificada)
def step_vehicles(ciudad: Ciudad, dt: float):
    # ocupación por celda
    occ = {}
    for v in ciudad.vehicles.values():
        c = v.current_cell()
        if c:
            occ[c] = occ.get(c, []) + [v.id]

    to_remove = []
    for v in ciudad.vehicles.values():
        # si llegó al final
        if v.pos_idx >= len(v.path)-1:
            to_remove.append(v.id)
            continue
        cur = v.current_cell()
        nex = v.next_cell()
        if nex is None:
            to_remove.append(v.id)
            continue
        # comprobar semáforo en la intersección (si existe y está en rojo para la dirección)
        sx,sy = nex
        sem = ciudad.semaforos.get((sx,sy))
        # dirección del movimiento
        dx = nex[0]-cur[0]
        dy = nex[1]-cur[1]
        bloqueado = False
        if sem:
            # si sem.state es NS y movimiento es este-oeste -> bloquear
            if sem.state == 'NS' and dx != 0:
                bloqueado = True
            if sem.state == 'EW' and dy != 0:
                bloqueado = True
            # amarillo permite con precaucion -> pequeña probabilidad de pasar
            if sem.state in ('NSY','EWY'):
                if random.random() < 0.5:
                    bloqueado = False
        # evitar choques: si celda siguiente ocupada -> replanear o esperar
        if occ.get(nex):
            # intentar replanear: buscar ruta alternativa al destino desde cur
            blocked = True
            bloqueado = True
        if bloqueado:
            v.waiting = True
            continue
        # avanzar
        v.waiting = False
        # movimiento discreto: paso por paso según velocidad*dt
        # simplificamos: avanzamos un índice por dt*velocidad >=1
        if random.random() < min(1.0, v.velocidad*dt):
            v.pos_idx += 1
            # generar contaminación en la celda actual
            tx,ty = v.current_cell()
            ciudad.grid[ty][tx].pollution += v.pollute_rate

    # eliminar vehículos que terminaron
    for vid in to_remove:
        if vid in ciudad.vehicles:
            del ciudad.vehicles[vid]

# spawn periódico de vehículos simples para mantener tráfico
spawn_timer = 0.0

# ------------------------- ENERGÍA -------------------------

def calcular_energia(ciudad: Ciudad) -> Tuple[float,float,Dict[str,float]]:
    # devuelve (produccion, consumo, desglose)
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
                consumo += CONSUMO_CASA * 1.5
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
        'grid': [[{'tipo':cell.tipo,'altura':cell.altura,'activo':cell.activo} for cell in row] for row in ciudad.grid],
        'semaforos':[{'x':s.x,'y':s.y,'timer':s.timer,'state':s.state} for s in ciudad.semaforos.values()],
        'vehicles':[{'id':v.id,'path':v.path,'pos_idx':v.pos_idx,'velocidad':v.velocidad,'tipo':v.tipo} for v in ciudad.vehicles.values()],
        'tiempo':ciudad.tiempo,'clima':ciudad.clima,'presupuesto':ciudad.presupuesto
    }
    with open(filename,'w',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)

def cargar_ciudad(filename: str) -> Ciudad:
    with open(filename,'r',encoding='utf-8') as f:
        data = json.load(f)
    grid = [[Tile(x,y,cell['tipo'],cell.get('altura',1),cell.get('activo',True)) for x,cell in enumerate(row)] for y,row in enumerate(data['grid'])]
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
    # fondo
    surf.fill(COLOR_BG)
    # calcular offset para centrar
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
                # simular edificio con altura -> dibujar una "sombra" y techo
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
            # dibujar contaminación como overlay rojo semitransparente
            if tile.pollution > 0.1:
                alpha = min(180, int(tile.pollution*15))
                s = pygame.Surface((int(TILE_SIZE*zoom), int(TILE_SIZE*zoom)), pygame.SRCALPHA)
                s.fill((150,0,0,alpha))
                surf.blit(s, (sx,sy))

    # dibujar semáforos
    for (x,y), s in ciudad.semaforos.items():
        sx,sy = world_to_screen(x,y)
        center = (sx + int(TILE_SIZE*zoom/2), sy + int(TILE_SIZE*zoom/2))
        # indicar con pequeño circulo color
        color = COLOR_GREEN if s.state in ('NS','EW') else COLOR_RED if s.state in ('NSY','EWY') else COLOR_RED
        pygame.draw.circle(surf, color, center, max(3,int(4*zoom)))

    # dibujar vehículos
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

# ------------------------- INTERFAZ Y EVENTOS -------------------------

mode_edit = False
selected_tile_type = TileType.RESIDENCIAL
last_mouse = (0,0)

def pantalla_panel(ciudad: Ciudad, surf):
    # dibujar panel lateral
    panel_w = 320
    panel = pygame.Surface((panel_w, WINDOW_H))
    panel.fill(COLOR_PANEL)
    # estadísticas
    produccion, consumo, desg = calcular_energia(ciudad)
    draw_text(panel, f"Tiempo: {int(ciudad.tiempo)}s", (10,10))
    draw_text(panel, f"Clima: {ciudad.clima}", (10,30))
    draw_text(panel, f"Vehículos: {len(ciudad.vehicles)}", (10,50))
    draw_text(panel, f"Producción: {produccion:.1f}", (10,80))
    draw_text(panel, f"Consumo: {consumo:.1f}", (10,100))
    draw_text(panel, f"Presupuesto: ${ciudad.presupuesto:.2f}", (10,130))
    # desglose
    draw_text(panel, f"Solar: {desg['solar']:.1f}", (10,160))
    draw_text(panel, f"Hidro: {desg['hidro']:.1f}", (10,180))
    draw_text(panel, f"Térmica: {desg['termica']:.1f}", (10,200))
    # controles rápidos
    draw_text(panel, "Controles:", (10,240))
    draw_text(panel, "- Clic izquierda: editar celda (modo editar)", (10,260))
    draw_text(panel, "- E: alternar modo editar", (10,280))
    draw_text(panel, "- S: guardar ciudad", (10,300))
    draw_text(panel, "- L: cargar ciudad", (10,320))
    draw_text(panel, "- G: modo juego (construir planta $)", (10,340))
    draw_text(panel, "- R: generar mapa aleatorio", (10,360))
    surf.blit(panel, (WINDOW_W-panel_w, 0))

# ------------------------- MODO JUEGO (simplificado) -------------------------

modo_juego = False

def modo_juego_accion(ciudad: Ciudad, surf):
    # si el usuario presiona construir planta, cobramos y colocamos
    pass

# ------------------------- BUCLE PRINCIPAL -------------------------

def main_loop(ciudad: Ciudad):
    global cam_x, cam_y, zoom, spawn_timer, modo_juego, mode_edit, selected_tile_type, last_mouse
    running = True
    last_time = time.time()
    while running:
        now = time.time()
        dt = now - last_time
        last_time = now
        ciudad.tiempo += dt

        # eventos
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_e:
                    mode_edit = not mode_edit
                elif event.key == pygame.K_r:
                    # regenerar
                    ciudad = generar_mapa_aleatorio()
                elif event.key == pygame.K_s:
                    guardar_ciudad(ciudad, 'ciudad_guardada.json')
                elif event.key == pygame.K_l:
                    try:
                        ciudad = cargar_ciudad('ciudad_guardada.json')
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
                if event.button == 1:  # clic izquierdo
                    # si clic en panel lateral ignorar
                    if mx > WINDOW_W - 320:
                        # controles de panel (no implementado en detalle)
                        pass
                    else:
                        # convertir a coordenadas del grid
                        gx = int((mx/zoom + cam_x) // TILE_SIZE)
                        gy = int((my/zoom + cam_y) // TILE_SIZE)
                        if 0 <= gx < GRID_W and 0 <= gy < GRID_H:
                            if mode_edit:
                                # editar tipo de tile
                                ciudad.grid[gy][gx].tipo = selected_tile_type
                            else:
                                # generar un vehículo de ejemplo: desde aquí a una calle aleatoria
                                # buscar célula calle cercana
                                dest = encontrar_celda_de_tipo(ciudad, TileType.CALLE)
                                if dest:
                                    spawn_vehicle(ciudad, (gx,gy), dest, tipo='car')
                elif event.button == 3:  # clic derecho -> cambiar tipo seleccionado
                    # rotar tipos
                    order = [TileType.RESIDENCIAL, TileType.COMERCIAL, TileType.INDUSTRIAL, TileType.PLANTA_SOLAR, TileType.PLANTA_HIDRO, TileType.PLANTA_TERMICA]
                    idx = order.index(selected_tile_type) if selected_tile_type in order else 0
                    selected_tile_type = order[(idx+1)%len(order)]
                elif event.button == 4:  # rueda arriba
                    zoom *= 1.1
                elif event.button == 5:
                    zoom /= 1.1
            elif event.type == pygame.MOUSEMOTION:
                if pygame.mouse.get_pressed()[1]:
                    # arrastrar con rueda presionada -> pan
                    dx,dy = event.rel
                    cam_x -= dx/zoom
                    cam_y -= dy/zoom

        # actualizar semáforos
        for s in ciudad.semaforos.values():
            s.step(dt)

        # clima
        step_clima(ciudad, dt)

        # spawn vehículos aleatorios en puntos de la red
        spawn_timer += dt
        if spawn_timer >= 1.0:
            spawn_timer = 0.0
            # spawnear en entradas de la ciudad (bordes con calle)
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

        # mover vehículos
        step_vehicles(ciudad, dt)

        # energía
        produccion, consumo, desg = calcular_energia(ciudad)
        if produccion < consumo:
            # apagar zonas aleatorias hasta equilibrar (priorizar apagar industrial)
            deficit = consumo - produccion
            # apagar industrias primero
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
            # si sigue deficit apagar residenciales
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
            # encender todo
            for y in range(GRID_H):
                for x in range(GRID_W):
                    ciudad.grid[y][x].activo = True

        # contaminación disipa lentamente
        for y in range(GRID_H):
            for x in range(GRID_W):
                ciudad.grid[y][x].pollution *= 0.995

        # render
        render_ciudad(ciudad, screen)
        pantalla_panel(ciudad, screen)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit()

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
