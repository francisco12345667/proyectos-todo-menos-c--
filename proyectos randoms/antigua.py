import time, sys

# Colores ANSI
colors = [
    "\033[91m", # rojo
    "\033[92m", # verde
    "\033[93m", # amarillo
    "\033[94m", # azul
    "\033[95m", # morado
    "\033[96m", # cian
]
reset = "\033[0m"

# Letra de la canción (línea, pausa, emoji)
lyrics = [
    ("Amarte a la antigua", 1.2, "❤️"),
    ("Entregarte mi vida", 1.2, "🌹"),
    ("Llenarte de rosas, cantarte canciones, pintarte caricias", 2.0, "🎶"),
    ("Amarte a la antigua", 1.2, "💌"),
    ("Robarte sonrisas", 1.2, "😊"),
    ("Tomarte la mano, abrirte la puerta, escribirte poesías", 2.0, "✍️"),
    ("Amar como antes", 1.5, "✨")
]

def print_lyrics():
    for i, (line, delay, emoji) in enumerate(lyrics):
        color = colors[i % len(colors)]
        print(color, end='')
        for char in line:
            print(char, end='')
            sys.stdout.flush()
            time.sleep(0.03)  # velocidad de tipeo
        print(f" {emoji}{reset}")
        time.sleep(delay)

print_lyrics()
