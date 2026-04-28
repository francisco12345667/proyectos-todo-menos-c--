import random
import time
import os

def limpiar():
    os.system("cls" if os.name == "nt" else "clear")

simbolos = ["🍋", "🍒", "🍇", "⭐", "💎", "🔔"]

while True:
    limpiar()
    print("🎰 Máquina Tragamonedas de la Suerte 🎰")
    input("Presiona Enter para girar...")

    for _ in range(10):
        a, b, c = random.choices(simbolos, k=3)
        limpiar()
        print("🎰 Máquina Tragamonedas de la Suerte 🎰\n")
        print(f"| {a} | {b} | {c} |")
        time.sleep(0.5)

    print("\n¡Resultado!")
    if a == b == c:
        print("🏆 ¡Jackpot! ¡Increíble!")
    elif a == b or b == c or a == c:
        print("✨ ¡Bien hecho!")
    else:
        print("🥲 ¡Qué mala suerte!")

    input("\nPresiona Enter para jugar de nuevo...")
