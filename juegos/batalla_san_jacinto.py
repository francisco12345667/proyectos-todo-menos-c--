import pygame
import random
import math

# --- CONFIGURACIÓN MAESTRA ---
WIDTH, HEIGHT = 1280, 720
FPS = 60
COLOR_NIC = (0, 70, 140)
COLOR_FIL = (140, 20, 20)
COLOR_UI = (25, 25, 25)
COLOR_GOLD = (212, 175, 55)

class Particle:
    def __init__(self, x, y, color, vel=None, life=255):
        self.pos = pygame.math.Vector2(x, y)
        self.vel = vel if vel else pygame.math.Vector2(random.uniform(-1, 1), random.uniform(-1, 1))
        self.color = color
        self.life = life

    def update(self):
        self.pos += self.vel
        self.life -= 7
        return self.life > 0

    def draw(self, screen):
        s = pygame.Surface((3, 3))
        s.set_alpha(self.life)
        s.fill(self.color)
        screen.blit(s, self.pos)

class Soldier:
    def __init__(self, x, y, side, leader=False):
        self.pos = pygame.math.Vector2(x, y)
        self.target = pygame.math.Vector2(x, y)
        self.side, self.leader = side, leader
        self.health, self.reload = 100, random.randint(0, 120)
        self.selected = False
        self.vel_mod = random.uniform(0.9, 1.1)

    def think(self, enemies, allies, manual):
        if not manual or self.side == "FIL":
            target_enemy = min(enemies, key=lambda e: e.pos.distance_to(self.pos), default=None)
            if target_enemy:
                dist = self.pos.distance_to(target_enemy.pos)
                if dist < 250:
                    self.target = self.pos # Mantener posición para disparar
                else:
                    # IA de Flanqueo: Los filibusteros intentan rodear el muro por arriba o abajo
                    flank_y = 100 if self.pos.y < HEIGHT/2 else 620
                    if self.side == "FIL" and self.pos.x > 400:
                        self.target = pygame.math.Vector2(400, flank_y)
                    else:
                        self.target = target_enemy.pos

    def update(self, all_units):
        if self.pos.distance_to(self.target) > 4:
            move = (self.target - self.pos).normalize() * (2.0 * self.vel_mod)
            # Evitar solapamiento simple
            for other in all_units:
                if other != self and self.pos.distance_to(other.pos) < 12:
                    move *= 0.5
            self.pos += move
        if self.reload > 0: self.reload -= 1

    def draw(self, screen):
        # Sombra dinámica
        pygame.draw.circle(screen, (0,0,0,60), (int(self.pos.x), int(self.pos.y)+5), 8)
        # Uniforme con contorno
        pygame.draw.circle(screen, (10,10,10), (int(self.pos.x), int(self.pos.y)), 9)
        pygame.draw.circle(screen, (COLOR_NIC if self.side == "NIC" else COLOR_FIL), (int(self.pos.x), int(self.pos.y)), 7)
        if self.leader: 
            pygame.draw.circle(screen, (255, 255, 255), (int(self.pos.x), int(self.pos.y-12)), 3) # Icono de rango
        if self.selected:
            pygame.draw.circle(screen, (255,255,255), (int(self.pos.x), int(self.pos.y)), 13, 1)

class MasterSim:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Georgia", 20, bold=True)
        self.manual = False
        self.score = {"NIC": 0, "FIL": 0}
        self.reset()

    def reset(self):
        self.units, self.particles, self.sel_rect = [], [], None
        self.time = 0
        # Tropas Nic
        for i in range(25): self.units.append(Soldier(180+random.randint(0,40), 200+i*18, "NIC"))
        self.units.append(Soldier(240, 360, "NIC", True))
        # Tropas Fil
        for i in range(35): self.units.append(Soldier(1100+random.randint(0,40), 150+i*16, "FIL"))

    def handle_combat(self):
        nics = [u for u in self.units if u.side == "NIC"]
        fils = [u for u in self.units if u.side == "FIL"]
        
        for u in self.units:
            if u.reload <= 0:
                targets = fils if u.side == "NIC" else nics
                for t in targets:
                    if u.pos.distance_to(t.pos) < 320:
                        u.reload = 160
                        # Humo de disparo
                        for _ in range(5): self.particles.append(Particle(u.pos.x, u.pos.y, (200,200,200), life=150))
                        if random.random() < 0.2:
                            t.health -= 40
                            # Sangre
                            for _ in range(8): self.particles.append(Particle(t.pos.x, t.pos.y, (180,0,0), life=100))
                        break
        
        self.units = [u for u in self.units if u.health > 0]
        if not nics or not fils:
            self.score["NIC" if fils else "FIL"] += 1
            self.reset()

    def draw_world(self):
        self.screen.fill((90, 120, 60)) # Pasto oscuro
        # Hacienda Estética
        pygame.draw.rect(self.screen, (190, 160, 130), (150, 200, 150, 350)) # Adobe
        pygame.draw.rect(self.screen, (150, 60, 40), (140, 180, 170, 40))   # Teja
        # Muro de corral con textura
        pygame.draw.rect(self.screen, (70, 70, 70), (300, 200, 30, 400))
        for i in range(15):
            pygame.draw.line(self.screen, (50,50,50), (300, 210+i*26), (330, 210+i*26), 2)

    def run(self):
        while True:
            m = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT: return
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_m: self.manual = not self.manual
                    if event.key == pygame.K_r: self.reset()
                
                if self.manual:
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1: self.sel_rect = [m, m]
                    if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                        if self.sel_rect:
                            r = pygame.Rect(min(self.sel_rect[0][0], m[0]), min(self.sel_rect[0][1], m[1]), 
                                            abs(self.sel_rect[0][0]-m[0]), abs(self.sel_rect[0][1]-m[1]))
                            for u in self.units: 
                                if u.side == "NIC": u.selected = r.collidepoint(u.pos)
                        self.sel_rect = None
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                        for u in self.units:
                            if u.selected: u.target = pygame.math.Vector2(m) + pygame.math.Vector2(random.randint(-20,20), random.randint(-20,20))

            # Update
            self.handle_combat()
            for u in self.units:
                u.think([e for e in self.units if e.side != u.side], [a for a in self.units if a.side == u.side], self.manual)
                u.update(self.units)
            self.particles = [p for p in self.particles if p.update()]
            if self.time < 120: self.time += 0.03

            # Draw
            self.draw_world()
            for p in self.particles: p.draw(self.screen)
            for u in self.units: u.draw(self.screen)
            
            if self.sel_rect:
                pygame.draw.rect(self.screen, (255,255,255), (self.sel_rect[0][0], self.sel_rect[0][1], 
                                 m[0]-self.sel_rect[0][0], m[1]-self.sel_rect[0][1]), 1)

            # Filtro Atardecer
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(int(self.time))
            overlay.fill((255, 100, 0))
            self.screen.blit(overlay, (0,0), special_flags=pygame.BLEND_MULT)

            # UI Panel
            pygame.draw.rect(self.screen, COLOR_UI, (0, HEIGHT-60, WIDTH, 60))
            txt = self.font.render(f"MODO: {'MANUAL' if self.manual else 'IA vs IA'} | VICTORIAS NIC: {self.score['NIC']} FIL: {self.score['FIL']}", True, COLOR_GOLD)
            self.screen.blit(txt, (30, HEIGHT-40))

            pygame.display.flip()
            self.clock.tick(FPS)

if __name__ == "__main__":
    MasterSim().run()