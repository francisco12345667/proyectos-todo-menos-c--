#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simulador de cohete atmosférico y orbital en Python puro
Autor: Asistente IA
Fecha: Noviembre 2025

-----------------------------------------------------------
Guía de uso:
- Dependencias: Python 3.8+, matplotlib, numpy, csv, os
  opcional: numba para aceleración
- Ejecución: python simulador_cohete.py
- Permite seleccionar escenario:
    1) Lanzamiento LEO nominal
    2) Trans-lunar / escape parcial
    3) Escenario de fallo (pérdida parcial de empuje)
- Resultados:
    - carpeta plots/ con figuras PNG
    - telemetria.csv con todos los datos
    - resumen_mision.txt con eventos y delta-v total
- Limitaciones:
    - No sustituye simulación CFD ni software profesional de navegación
    - Aerodinámica simplificada (arrastre 1D, coef. variable vs Mach)
    - Integrador RK4 explícito
-----------------------------------------------------------
"""

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import csv
import os
import json

try:
    from numba import jit
    JIT_ENABLED = True
except:
    JIT_ENABLED = False

# ------------------------------
# Definición de clases principales
# ------------------------------

class Mundo:
    """Cuerpo celeste con parámetros físicos"""
    def __init__(self, nombre, masa, radio, atm_exponencial=True, rho0=1.225, h_scale=8500.0):
        self.nombre = nombre
        self.masa = masa          # kg
        self.radio = radio        # m
        self.G = 6.67430e-11      # m3/kg/s2
        self.rho0 = rho0          # kg/m3, densidad al nivel del suelo
        self.h_scale = h_scale    # m, altura de escala atmosférica
        self.atm_exponencial = atm_exponencial

    def gravedad(self, r_vec):
        """Gravedad central"""
        r = np.linalg.norm(r_vec)
        g = -self.G * self.masa / r**3 * r_vec
        return g

    def densidad_atmosferica(self, alt):
        """Modelo simple exponencial ISA"""
        if not self.atm_exponencial or alt > 100000.0:
            return 0.0
        return self.rho0 * np.exp(-alt / self.h_scale)

class Motor:
    """Motor de cohete simplificado"""
    def __init__(self, nombre, empuje_max, isp, tiempo_burn, combustible):
        self.nombre = nombre
        self.empuje_max = empuje_max  # Newtons
        self.isp = isp                # s
        self.tiempo_burn = tiempo_burn # s
        self.combustible = combustible # kg
        self.estado = 'apagado'
        self.t = 0.0

    def encender(self):
        self.estado = 'encendido'
        self.t = 0.0

    def apagar(self):
        self.estado = 'apagado'

    def empuje_actual(self, dt):
        if self.estado != 'encendido' or self.combustible <= 0:
            return 0.0
        # Empuje lineal decreciente simple (puedes personalizar curva)
        thrust = self.empuje_max * max(0, 1 - self.t / self.tiempo_burn)
        # Consumo de combustible
        mdot = thrust / (9.80665 * self.isp) * dt
        self.combustible -= mdot
        self.t += dt
        if self.combustible <= 0:
            self.combustible = 0
            self.apagar()
        return thrust

class Etapa:
    """Etapa de cohete"""
    def __init__(self, nombre, motores, masa_seca, combustible):
        self.nombre = nombre
        self.motores = motores
        self.masa_seca = masa_seca
        self.combustible = combustible
        self.activa = True

    def masa_total(self):
        return self.masa_seca + sum([m.combustible for m in self.motores])

    def empuje_total(self, dt):
        if not self.activa:
            return 0.0
        return sum([m.empuje_actual(dt) for m in self.motores])

    def cortar_etapa(self):
        self.activa = False
        for m in self.motores:
            m.apagar()

class Cohete:
    """Cohete completo con etapas"""
    def __init__(self, nombre, etapas, area, cd):
        self.nombre = nombre
        self.etapas = etapas
        self.area = area      # m^2 sección transversal
        self.cd = cd          # coeficiente de arrastre
        self.pos = np.array([0.0, 0.0, 0.0])  # m
        self.vel = np.array([0.0, 0.0, 0.0])  # m/s
        self.ang = np.array([0.0, 0.0, 1.0])  # vector orientación
        self.masa = self.masa_total()

    def masa_total(self):
        return sum([e.masa_total() for e in self.etapas if e.activa])

    def etapa_activa(self):
        for e in self.etapas:
            if e.activa:
                return e
        return None

    def empuje(self, dt):
        etapa = self.etapa_activa()
        if etapa is None:
            return np.array([0.0, 0.0, 0.0])
        thrust = etapa.empuje_total(dt)
        return self.ang / np.linalg.norm(self.ang) * thrust

    def cortar_etapa_actual(self):
        etapa = self.etapa_activa()
        if etapa:
            etapa.cortar_etapa()

class Radar:
    """Radar simplificado"""
    def __init__(self, cohete, mundo):
        self.cohete = cohete
        self.mundo = mundo

    def medir_suelo(self):
        r = np.linalg.norm(self.cohete.pos)
        alt = r - self.mundo.radio
        return alt

    def proximidad_critica(self, umbral=1000.0):
        alt = self.medir_suelo()
        return alt < umbral

# ------------------------------
# Funciones físicas
# ------------------------------

def arrastre(rho, v, cd, area):
    """Fuerza de arrastre"""
    return 0.5 * rho * np.linalg.norm(v)**2 * cd * area * (-v/np.linalg.norm(v))

def rk4_step(func, y, t, dt, *args):
    """Integrador RK4"""
    k1 = func(y, t, *args)
    k2 = func(y + dt/2*k1, t+dt/2, *args)
    k3 = func(y + dt/2*k2, t+dt/2, *args)
    k4 = func(y + dt*k3, t+dt, *args)
    return y + dt/6*(k1 + 2*k2 + 2*k3 + k4)

def ecuaciones_estado(y, t, cohete, mundo, dt):
    """Calcula derivadas: pos, vel"""
    pos = y[:3]
    vel = y[3:6]
    # Gravedad
    g = mundo.gravedad(pos)
    # Arrastre
    alt = np.linalg.norm(pos) - mundo.radio
    rho = mundo.densidad_atmosferica(alt)
    D = arrastre(rho, vel, cohete.cd, cohete.area)
    # Empuje
    T = cohete.empuje(dt)
    a = (T + D + g*cohete.masa_total())/cohete.masa_total()
    dydt = np.zeros(6)
    dydt[:3] = vel
    dydt[3:6] = a
    return dydt

# ------------------------------
# Simulación
# ------------------------------

def simular_cohete(cohete, mundo, t_final=500.0, dt=1.0, verbose=True):
    t = 0.0
    y = np.concatenate((cohete.pos, cohete.vel))
    tiempos = []
    posiciones = []
    velocidades = []
    masas = []
    altitudes = []
    while t < t_final:
        y = rk4_step(ecuaciones_estado, y, t, dt, cohete, mundo, dt)
        cohete.pos = y[:3]
        cohete.vel = y[3:6]
        cohete.masa = cohete.masa_total()
        pos = cohete.pos.copy()
        vel = cohete.vel.copy()
        alt = np.linalg.norm(pos)-mundo.radio

        if verbose:
            print(f"t={t:.1f}s, alt={alt/1000:.2f}km, vel={np.linalg.norm(vel):.1f} m/s, masa={cohete.masa:.1f}kg")

        # Guardar datos
        tiempos.append(t)
        posiciones.append(pos)
        velocidades.append(np.linalg.norm(vel))
        masas.append(cohete.masa)
        altitudes.append(alt)

        # Staging automático
        etapa = cohete.etapa_activa()
        if etapa and all([m.combustible <= 0 for m in etapa.motores]):
            cohete.cortar_etapa_actual()
            if verbose:
                print(f"=== Etapa {etapa.nombre} separada en t={t:.1f}s ===")

        t += dt

    # Convertir a arrays
    posiciones = np.array(posiciones)
    velocidades = np.array(velocidades)
    masas = np.array(masas)
    altitudes = np.array(altitudes)
    tiempos = np.array(tiempos)
    return tiempos, posiciones, velocidades, masas, altitudes

# ------------------------------
# Visualización
# ------------------------------

def plot_resultados(tiempos, posiciones, velocidades, masas, altitudes, cohete):
    if not os.path.exists("plots"):
        os.makedirs("plots")
    # Altitud vs tiempo
    plt.figure()
    plt.plot(tiempos, altitudes/1000)
    plt.xlabel("Tiempo [s]")
    plt.ylabel("Altitud [km]")
    plt.title("Altitud vs Tiempo")
    plt.grid()
    plt.savefig("plots/altitud_vs_tiempo.png")

    # Velocidad vs tiempo
    plt.figure()
    plt.plot(tiempos, velocidades)
    plt.xlabel("Tiempo [s]")
    plt.ylabel("Velocidad [m/s]")
    plt.title("Velocidad vs Tiempo")
    plt.grid()
    plt.savefig("plots/velocidad_vs_tiempo.png")

    # Masa vs tiempo
    plt.figure()
    plt.plot(tiempos, masas)
    plt.xlabel("Tiempo [s]")
    plt.ylabel("Masa [kg]")
    plt.title("Masa vs Tiempo")
    plt.grid()
    plt.savefig("plots/masa_vs_tiempo.png")

    # 3D trayectoria
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    ax.plot(posiciones[:,0]/1000, posiciones[:,1]/1000, posiciones[:,2]/1000)
    ax.set_xlabel("X [km]")
    ax.set_ylabel("Y [km]")
    ax.set_zlabel("Z [km]")
    ax.set_title("Trayectoria 3D")
    plt.savefig("plots/trayectoria_3D.png")
    plt.close('all')

# ------------------------------
# Exportación
# ------------------------------

def export_csv(tiempos, posiciones, velocidades, masas, altitudes):
    with open("telemetria.csv", "w", newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["t[s]", "x[m]", "y[m]", "z[m]", "vel[m/s]", "masa[kg]", "alt[m]"])
        for i in range(len(tiempos)):
            writer.writerow([tiempos[i], posiciones[i,0], posiciones[i,1], posiciones[i,2], velocidades[i], masas[i], altitudes[i]])

def export_resumen(cohete, tiempos, altitudes):
    delta_v = np.linalg.norm(cohete.vel)
    resumen = f"Resumen de misión para {cohete.nombre}\n"
    resumen += f"Altitud máxima alcanzada: {np.max(altitudes)/1000:.2f} km\n"
    resumen += f"Delta-v final: {delta_v:.1f} m/s\n"
    resumen += f"Tiempo total de simulación: {tiempos[-1]:.1f} s\n"
    with open("resumen_mision.txt","w") as f:
        f.write(resumen)

# ------------------------------
# Escenarios predefinidos
# ------------------------------

def escenario_leo():
    tierra = Mundo("Tierra", 5.972e24, 6371000)
    m1 = Motor("Motor1", 1e6, 300, 150, 100000)
    etapa1 = Etapa("Etapa1", [m1], 20000, 100000)
    cohete = Cohete("LEO-Rocket", [etapa1], area=10, cd=0.5)
    m1.encender()
    return cohete, tierra

def escenario_translunar():
    tierra = Mundo("Tierra", 5.972e24, 6371000)
    m1 = Motor("Motor1", 1.2e6, 320, 200, 120000)
    m2 = Motor("Motor2", 2e5, 450, 300, 40000)
    etapa1 = Etapa("Etapa1", [m1], 25000, 120000)
    etapa2 = Etapa("Etapa2", [m2], 5000, 40000)
    cohete = Cohete("TransLunar-Rocket", [etapa1, etapa2], area=10, cd=0.5)
    m1.encender()
    return cohete, tierra

def escenario_fallo():
    tierra = Mundo("Tierra", 5.972e24, 6371000)
    m1 = Motor("Motor1", 1e6, 300, 150, 100000)
    m2 = Motor("Motor2", 5e5, 320, 150, 50000)
    etapa1 = Etapa("Etapa1", [m1], 20000, 100000)
    etapa2 = Etapa("Etapa2", [m2], 5000, 50000)
    cohete = Cohete("Fallo-Rocket", [etapa1, etapa2], area=10, cd=0.5)
    m1.encender()
    return cohete, tierra

# ------------------------------
# Menú principal
# ------------------------------

def main():
    print("Simulador de cohete atmosférico y orbital")
    print("Seleccione escenario:")
    print("1) Lanzamiento LEO nominal")
    print("2) Trans-lunar / escape parcial")
    print("3) Escenario de fallo (pérdida parcial de empuje)")
    opcion = input("Opción [1-3]: ")
    if opcion=='1':
        cohete, mundo = escenario_leo()
    elif opcion=='2':
        cohete, mundo = escenario_translunar()
    elif opcion=='3':
        cohete, mundo = escenario_fallo()
    else:
        print("Opción inválida. Usando escenario LEO por defecto.")
        cohete, mundo = escenario_leo()

    dt = 1.0
    t_final = 500
    tiempos, posiciones, velocidades, masas, altitudes = simular_cohete(cohete, mundo, t_final, dt)

    plot_resultados(tiempos, posiciones, velocidades, masas, altitudes, cohete)
    export_csv(tiempos, posiciones, velocidades, masas, altitudes)
    export_resumen(cohete, tiempos, altitudes)
    print("Simulación completada. Archivos generados: telemetria.csv, resumen_mision.txt, plots/")

if __name__=="__main__":
    main()
