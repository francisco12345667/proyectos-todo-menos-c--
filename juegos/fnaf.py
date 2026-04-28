import pygame
import threading
import random
import time
import sys

# =========================
# CONFIGURACIÓN
# =========================
pygame.init()
WIDTH, HEIGHT = 600, 400
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("FNAF Pixel Art Avanzado")
clock = pygame.time.Clock()

# Colores
BLACK  = (0,0,0)
WHITE  = (255,255,255)
RED    = (255,0,0)
YELLOW = (255,255,0)
ORANGE = (255,165,0)
BLUE   = (0,0,255)
GREY   = (50,50,50)
BROWN  = (139,69,19)
LIGHT  = (200,200,100)
GREEN  = (0,255,0)

# =========================
# VARIABLES DEL JUEGO
# =========================
energy = 100
camera_on = False
door_left = False
door_right = False
game_over = False
flash_light = False

# Animatrónicos con varios frames de animación
animatronics = [
    {"pos":0, "target":0, "color":RED, "frame":0, "name":"Foxy", "frames":[0,1,2]},
    {"pos":2, "target":2, "color":YELLOW, "frame":0, "name":"Chica", "frames":[0,1,2]},
    {"pos":1, "target":1, "color":ORANGE, "frame":0, "name":"Freddy", "frames":[0,1,2]}
]
positions = ["Left","Center","Right"]
steps_per_move = 5

# =========================
# SONIDOS
# =========================
pygame.mixer.init()
def load_sound(name):
    try:
        return pygame.mixer.Sound(name)
    except:
        return None

jump_scare_sound = load_sound("jump_scare.wav")
door_sound = load_sound("door.wav")
camera_sound = load_sound("camera.wav")

# =========================
# FUNCIONES DEL JUEGO
# =========================
def move_animatronics():
    global game_over
    while not game_over:
        for a in animatronics:
            a["target"] = random.randint(0,2)
            for _ in range(steps_per_move):
                if a["pos"] < a["target"]:
                    a["pos"] += 0.2
                elif a["pos"] > a["target"]:
                    a["pos"] -= 0.2
                a["frame"] = (a["frame"] + 1) % len(a["frames"])
                time.sleep(0.2)
                if int(a["pos"]) == 1 and not (door_left or door_right):
                    trigger_jumpscare(a["name"])
                    game_over = True
                    return
        time.sleep(0.5)

def trigger_jumpscare(name):
    for i in range(6):
        screen.fill(RED if i%2==0 else BLACK)
        font = pygame.font.SysFont(None, 70)
        text = font.render(f"¡¡SUSTO!! {name}", True, WHITE)
        screen.blit(text, (WIDTH//2 - 180, HEIGHT//2 - 35))
        pygame.display.update()
        if i==0 and jump_scare_sound:
            jump_scare_sound.play()
        time.sleep(0.3)

def draw_pixel_animatronic(x, y, color, frame):
    # Cambia boca según frame para animación
    pygame.draw.rect(screen, color, (x, y, 20, 20))
    # Ojos
    pygame.draw.rect(screen, BLACK, (x+4, y+5, 4, 4))
    pygame.draw.rect(screen, BLACK, (x+12, y+5, 4, 4))
    # Boca animada
    if frame == 0:
        pygame.draw.rect(screen, BLACK, (x+5, y+14, 10, 2))
    elif frame == 1:
        pygame.draw.rect(screen, BLACK, (x+5, y+13, 10, 4))
    else:
        pygame.draw.rect(screen, BLACK, (x+6, y+14, 8, 2))

def draw_room():
    # Fondo según cámara
    if camera_on:
        screen.fill(GREY)
        # Detalle simple de objetos en cámara
        pygame.draw.rect(screen, BLUE, (520,70,10,10))
        pygame.draw.rect(screen, ORANGE, (540,60,10,10))
    else:
        screen.fill(BROWN)
    # Sala principal
    pygame.draw.rect(screen, BROWN, (250,150,100,100))
    # Puertas
    pygame.draw.rect(screen, BLUE if door_left else BLACK, (200,150,50,100))
    pygame.draw.rect(screen, BLUE if door_right else BLACK, (350,150,50,100))
    # Luz parpadeante
    if flash_light:
        pygame.draw.rect(screen, LIGHT, (0,0,WIDTH,HEIGHT),2)

    # Cámara
    if camera_on:
        pygame.draw.rect(screen, WHITE, (500,50,80,80))
        font = pygame.font.SysFont(None, 18)
        for idx,a in enumerate(animatronics):
            y = 50 + idx*25
            draw_pixel_animatronic(500, y, a["color"], a["frame"])
            text = font.render(positions[int(a["pos"])], True, BLACK)
            screen.blit(text, (530, y))

def draw_energy():
    pygame.draw.rect(screen, RED, (10,10,100,20))
    pygame.draw.rect(screen, GREEN, (10,10,energy,20))
    font = pygame.font.SysFont(None, 20)
    screen.blit(font.render("ENERGÍA", True, WHITE), (10,35))

def reduce_energy():
    global energy, game_over
    while not game_over:
        if door_left or door_right or camera_on:
            energy -= 1
        if energy <= 0:
            energy = 0
            game_over = True
        time.sleep(0.5)

# =========================
# THREADS
# =========================
threading.Thread(target=move_animatronics, daemon=True).start()
threading.Thread(target=reduce_energy, daemon=True).start()

# =========================
# LOOP PRINCIPAL
# =========================
while not game_over:
    flash_light = random.choice([True,False])
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            game_over = True
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                game_over = True
            if event.key == pygame.K_a:
                door_left = not door_left
                if door_sound: door_sound.play()
            if event.key == pygame.K_d:
                door_right = not door_right
                if door_sound: door_sound.play()
            if event.key == pygame.K_c:
                camera_on = not camera_on
                if camera_sound: camera_sound.play()

    draw_room()
    draw_energy()
    pygame.display.update()
    clock.tick(30)

# GAME OVER
screen.fill(BLACK)
font = pygame.font.SysFont(None, 60)
text = font.render("GAME OVER", True, RED)
screen.blit(text, (WIDTH//2-150, HEIGHT//2-30))
pygame.display.update()
time.sleep(3)
pygame.quit()
sys.exit()
