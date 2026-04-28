import pygame
import math
import random

# Configuraciones de la pantalla
WIDTH, HEIGHT = 800, 600
FPS = 60

# Inicializar Pygame
pygame.init()
window = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("StarFox64 Python Edition")
clock = pygame.time.Clock()

# Colores
WHITE = (255, 255, 255)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
BLACK = (0, 0, 0)

# Jugador
player_size = 40
player_x = WIDTH // 2
player_y = HEIGHT - 100
player_speed = 5
bullets = []

# Enemigos
enemies = []
enemy_size = 30
enemy_spawn_timer = 0
enemy_spawn_interval = 40

# Puntuación y vida
score = 0
lives = 3

# Fuente
font = pygame.font.SysFont("Arial", 24)

def draw_window():
    window.fill(BLACK)
    # Jugador
    pygame.draw.polygon(window, BLUE, [
        (player_x, player_y),
        (player_x - 20, player_y + 40),
        (player_x + 20, player_y + 40)
    ])
    # Balas
    for b in bullets:
        pygame.draw.rect(window, WHITE, (b[0] - 2, b[1], 4, 10))
    # Enemigos
    for e in enemies:
        pygame.draw.circle(window, RED, (e[0], e[1]), enemy_size // 2)
    # HUD
    score_text = font.render(f"Score: {score}", True, WHITE)
    lives_text = font.render(f"Lives: {lives}", True, WHITE)
    window.blit(score_text, (10, 10))
    window.blit(lives_text, (WIDTH - 100, 10))
    pygame.display.update()

def handle_input():
    global player_x, player_y
    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT] and player_x - player_speed > 0:
        player_x -= player_speed
    if keys[pygame.K_RIGHT] and player_x + player_speed < WIDTH:
        player_x += player_speed
    if keys[pygame.K_UP] and player_y - player_speed > 0:
        player_y -= player_speed
    if keys[pygame.K_DOWN] and player_y + player_speed < HEIGHT:
        player_y += player_speed

def spawn_enemies():
    global enemy_spawn_timer
    enemy_spawn_timer += 1
    if enemy_spawn_timer >= enemy_spawn_interval:
        x = random.randint(50, WIDTH - 50)
        enemies.append([x, -enemy_size])
        enemy_spawn_timer = 0

def update_bullets():
    global bullets
    for b in bullets:
        b[1] -= 10
    bullets = [b for b in bullets if b[1] > -10]

def update_enemies():
    global enemies, lives
    for e in enemies:
        e[1] += 4
    enemies = [e for e in enemies if e[1] < HEIGHT + enemy_size]
    for e in enemies:
        if abs(e[0] - player_x) < 30 and abs(e[1] - player_y) < 30:
            lives -= 1
            enemies.remove(e)

def check_collisions():
    global bullets, enemies, score
    for b in bullets:
        for e in enemies:
            if abs(b[0] - e[0]) < 20 and abs(b[1] - e[1]) < 20:
                bullets.remove(b)
                enemies.remove(e)
                score += 100
                break

def main():
    global bullets, lives
    running = True
    while running:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                bullets.append([player_x, player_y])

        handle_input()
        spawn_enemies()
        update_bullets()
        update_enemies()
        check_collisions()

        draw_window()

        if lives <= 0:
            print("Game Over")
            running = False

    pygame.quit()

if __name__ == "__main__":
    main()
