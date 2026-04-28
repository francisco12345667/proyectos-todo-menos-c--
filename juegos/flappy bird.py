import pygame
import random

# Inicializar Pygame
pygame.init()

# Tamaño de la ventana
ANCHO, ALTO = 400, 600
ventana = pygame.display.set_mode((ANCHO, ALTO))
pygame.display.set_caption("Flappy Bird Simplificado")

# Colores
AZUL = (0, 155, 255)
NEGRO = (0, 0, 0)
VERDE = (0, 255, 0)
ROJO = (255, 0, 0)

# Fuente para Game Over
fuente = pygame.font.SysFont("Arial", 40)

# Reloj
reloj = pygame.time.Clock()

def mostrar_game_over():
    texto = fuente.render("Game Over - Presiona R para reiniciar", True, ROJO)
    ventana.blit(texto, (20, ALTO // 2 - 20))
    pygame.display.flip()

def reiniciar_juego():
    return pygame.Rect(50, 300, 30, 30), [], 0, True

def juego():
    pajaro, tubos, gravedad, ejecutando = reiniciar_juego()
    salto = -10
    espacio_entre_tubos = 150
    velocidad_tubo = 3
    temporizador = pygame.USEREVENT + 1
    pygame.time.set_timer(temporizador, 1500)
    game_over = False

    while True:
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                return
            if evento.type == pygame.KEYDOWN:
                if evento.key == pygame.K_SPACE and not game_over:
                    gravedad = salto
                if evento.key == pygame.K_r and game_over:
                    pajaro, tubos, gravedad, ejecutando = reiniciar_juego()
                    game_over = False
            if evento.type == temporizador and not game_over:
                altura = random.randint(100, 400)
                tubos.append(pygame.Rect(ANCHO, 0, 50, altura))
                tubos.append(pygame.Rect(ANCHO, altura + espacio_entre_tubos, 50, ALTO))

        if not game_over:
            gravedad += 1
            pajaro.y += gravedad

            for tubo in tubos:
                tubo.x -= velocidad_tubo

            for tubo in tubos:
                if pajaro.colliderect(tubo):
                    game_over = True

            if pajaro.y > ALTO or pajaro.y < 0:
                game_over = True

        # Dibujar
        ventana.fill(AZUL)
        pygame.draw.rect(ventana, NEGRO, pajaro)
        for tubo in tubos:
            pygame.draw.rect(ventana, VERDE, tubo)

        if game_over:
            mostrar_game_over()

        pygame.display.flip()
        reloj.tick(30)

# Iniciar el juego
juego()