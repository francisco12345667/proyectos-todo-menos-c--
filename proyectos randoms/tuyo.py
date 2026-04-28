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

# Letra con pausas y emojis
lyrics = [
    ("Y si te parece que yo estoy enamorado tuyo,", 1.8, "❤️"),
    ("eso es un invento, intuyo, no des crédito a murmullos.", 2.0, "🤫"),
    ("Porque casi nunca llamo para decir que te amo,", 1.8, "☎️"),
    ("y más de una vez lo hice a un número equivocado.", 1.8, "😅"),
    ("Casi nunca nadie dice que yo estoy enamorado tuyo.", 2.0, "💔"),

    ("Raramente desespero por tenerte aquí a mi lado,", 1.8, "🤲"),
    ("y eso no significa que tenga un significado.", 1.8, "📜"),
    ("Si pensas que amor yo siento, por favor no hagas pamento,", 1.8, "🙃"),
    ("no comentes con tu gente, sobre nuestro asunto.", 1.8, "🤐"),
    ("Casi nunca nadie dice que yo estoy enamorado tuyo.", 2.0, "💔"),

    ("No te vistas, no te hagas la nunca vista.", 1.8, "👗"),
    ("Tengo en vista cantarte: “Hasta la vista”.", 1.8, "🎤"),
    ("No te vistas, no te hagas la nunca vista.", 1.8, "👀"),
    ("Egoísta una canción que dice: “Hasta la vista, señorita”.", 2.5, "🎶")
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
