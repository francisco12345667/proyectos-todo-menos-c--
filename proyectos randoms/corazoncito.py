import math
from turtle import *

# Definimos las funciones para las coordenadas
def heart1(M):
    return 15 * math.sin(M) ** 3

def heart2(M):
    return 12 * math.cos(M) - 5 * math.cos(2*M) - 2 * math.cos(3*M) - math.cos(4*M)

# Configuración inicial
speed(0)
bgcolor("black")
color("red")
width(2)

penup()
# Ir al primer punto
M = 0
goto(heart1(M) * 10, heart2(M) * 10)
pendown()

# Dibujamos el corazón
for i in range(0, 360):
    M = math.radians(i)
    x = heart1(M) * 10
    y = heart2(M) * 10
    goto(x, y)

done()
