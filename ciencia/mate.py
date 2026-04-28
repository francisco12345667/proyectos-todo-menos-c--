# laboratorio_integral_final.py
# Python 3.10
# Laboratorio Científico Integral Final PRO
# Física, Computación Cuántica, Bioinformática, Big Data, Matemáticas, Criptografía Avanzada
# GUI moderna, visualizaciones 3D interactivas, animaciones y exportación completa

import sys, os, random, time, threading, multiprocessing
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from mpl_toolkits.mplot3d import Axes3D
import sympy as sp
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import rsa
from Crypto.Cipher import AES
import hashlib

# ===========================
# MÓDULO 1: Física Interactiva
# ===========================
class FisicaFinal:
    def __init__(self):
        self.N = 200
        self.velocidad = 0.05
        self.pos = np.random.rand(self.N,3)

    def actualizar_fluido(self):
        vel = (np.random.rand(self.N,3)-0.5)*self.velocidad
        self.pos += vel
        self.pos = np.clip(self.pos,0,1)

    def animar_fluido(self, steps=200):
        fig = plt.figure()
        ax = fig.add_subplot(111, projection='3d')
        scat = ax.scatter(self.pos[:,0], self.pos[:,1], self.pos[:,2])
        ax.set_title("Fluido 3D Interactivo")

        def update(frame):
            self.actualizar_fluido()
            scat._offsets3d = (self.pos[:,0], self.pos[:,1], self.pos[:,2])
            return scat,

        anim = FuncAnimation(fig, update, frames=steps, interval=50)
        anim.save("fluido3d_final.mp4", writer="ffmpeg")
        plt.show()

    def agujero_negro(self):
        r = np.linspace(1,10,1000)
        phi = np.linspace(0,10*np.pi,1000)
        x = r*np.cos(phi)
        y = r*np.sin(phi)
        plt.plot(x,y)
        plt.title("Trayectorias partículas agujero negro")
        plt.savefig("agujero_negro_final.png")
        plt.show()

# ===========================
# MÓDULO 2: Computación Cuántica Interactiva
# ===========================
class CuanticaFinal:
    def __init__(self):
        self.qubit = np.array([1,0], dtype=complex)

    def hadamard(self):
        H = np.array([[1,1],[1,-1]])/np.sqrt(2)
        self.qubit = H @ self.qubit
        return self.qubit

    def teleportacion(self):
        psi = np.array([1,0], dtype=complex)
        entangled = np.array([1,0,0,1])/np.sqrt(2)
        return np.kron(psi, entangled)

    def esfera_bloch_anim(self, steps=100):
        fig = plt.figure()
        ax = fig.add_subplot(111, projection='3d')
        u = np.linspace(0, 2*np.pi, 100)
        v = np.linspace(0, np.pi, 100)
        x = np.outer(np.cos(u), np.sin(v))
        y = np.outer(np.sin(u), np.sin(v))
        z = np.outer(np.ones_like(u), np.cos(v))
        ax.plot_surface(x, y, z, alpha=0.1, color='c')
        line, = ax.plot([],[],[],'r',linewidth=3)

        def update(frame):
            theta = 2*np.arccos(np.abs(self.qubit[0]))
            phi = np.angle(self.qubit[1])-np.angle(self.qubit[0])
            vx = np.sin(theta)*np.cos(phi)*np.cos(frame/10)
            vy = np.sin(theta)*np.sin(phi)*np.cos(frame/10)
            vz = np.cos(theta)
            line.set_data([0,vx],[0,vy])
            line.set_3d_properties([0,vz])
            return line,

        anim = FuncAnimation(fig, update, frames=steps, interval=50)
        anim.save("esfera_bloch_final.mp4", writer="ffmpeg")
        plt.show()

# ===========================
# MÓDULO 3: Bioinformática
# ===========================
class BioFinal:
    def analizar_adn(self, sec):
        sec = sec.upper()
        return {n: sec.count(n) for n in "ATGC"}

    def evolucion_genetica(self, poblacion=50, generaciones=10):
        pobl = [np.random.rand(10) for _ in range(poblacion)]
        for _ in range(generaciones):
            pobl.sort(key=lambda x: sum(x))
            pobl = pobl[:poblacion//2] + [p+np.random.rand(10)*0.1 for p in pobl[:poblacion//2]]
        return pobl

# ===========================
# MÓDULO 4: Big Data
# ===========================
class BigDataFinal:
    def map_reduce(self, data, map_func, reduce_func):
        mapped = list(map(map_func,data))
        from functools import reduce
        return reduce(reduce_func,mapped)

    def paralelo(self, data, func):
        with multiprocessing.Pool() as pool:
            return pool.map(func,data)

# ===========================
# MÓDULO 5: Matemáticas y Monte Carlo
# ===========================
class MathFinal:
    def resolver_ecuacion(self, ecuacion, var):
        x = sp.symbols(var)
        return sp.solve(sp.sympify(ecuacion),x)

    def monte_carlo_pi(self, n=100000):
        count=0
        for _ in range(n):
            x,y=random.random(),random.random()
            if x*x+y*y<=1: count+=1
        return (count/n)*4

# ===========================
# MÓDULO 6: Criptografía
# ===========================
class CriptoFinal:
    def __init__(self):
        self.pubkey,self.privkey=rsa.newkeys(512)

    def cifrar_rsa(self,msg):
        return rsa.encrypt(msg.encode(),self.pubkey)

    def descifrar_rsa(self,cifrado):
        return rsa.decrypt(cifrado,self.privkey).decode()

    def cifrar_aes(self,key,data):
        key_bytes=hashlib.sha256(key.encode()).digest()
        cipher=AES.new(key_bytes,AES.MODE_EAX)
        ciphertext,tag=cipher.encrypt_and_digest(data.encode())
        return ciphertext,cipher.nonce

    def descifrar_aes(self,key,ciphertext,nonce):
        key_bytes=hashlib.sha256(key.encode()).digest()
        cipher=AES.new(key_bytes,AES.MODE_EAX,nonce=nonce)
        return cipher.decrypt(ciphertext).decode()

    def hash_sha256(self,msg):
        return hashlib.sha256(msg.encode()).hexdigest()

# ===========================
# GUI INTERACTIVA FINAL
# ===========================
class LaboratorioFinalGUI:
    def __init__(self):
        self.root=tk.Tk()
        self.root.title("Laboratorio Científico Integral FINAL")
        self.root.geometry("1000x800")
        self.root.configure(bg="#222222")
        self.tabs=ttk.Notebook(self.root)
        self.tab_dict={}
        for name in ["Física","Cuántica","Bioinformática","BigData","Matemáticas","Criptografía"]:
            tab=ttk.Frame(self.tabs)
            self.tabs.add(tab,text=name)
            self.tab_dict[name]=tab
        self.tabs.pack(expand=1,fill="both")

        # Instancias
        self.fisica=FisicaFinal()
        self.cuantica=CuanticaFinal()
        self.bio=BioFinal()
        self.bd=BigDataFinal()
        self.math=MathFinal()
        self.crypto=CriptoFinal()

        self.crear_widgets()
        self.root.mainloop()

    def crear_widgets(self):
        # Física
        tk.Button(self.tab_dict["Física"],text="Fluido 3D Interactivo",command=self.fisica.animar_fluido).pack(pady=5)
        tk.Button(self.tab_dict["Física"],text="Agujero Negro",command=self.fisica.agujero_negro).pack(pady=5)

        # Cuántica
        tk.Button(self.tab_dict["Cuántica"],text="Hadamard Qubit",command=lambda: messagebox.showinfo("Qubit",str(self.cuantica.hadamard()))).pack(pady=5)
        tk.Button(self.tab_dict["Cuántica"],text="Teleportación",command=lambda: messagebox.showinfo("Teleportación",str(self.cuantica.teleportacion()))).pack(pady=5)
        tk.Button(self.tab_dict["Cuántica"],text="Esfera Bloch Animada",command=self.cuantica.esfera_bloch_anim).pack(pady=5)

        # Bioinformática
        tk.Label(self.tab_dict["Bioinformática"],text="Secuencia ADN:").pack()
        self.adn_entry=tk.Entry(self.tab_dict["Bioinformática"],width=50)
        self.adn_entry.pack()
        tk.Button(self.tab_dict["Bioinformática"],text="Analizar ADN",command=self.analizar_adn).pack(pady=5)
        tk.Button(self.tab_dict["Bioinformática"],text="Simular Evolución Genética",command=self.simular_evolucion).pack(pady=5)

        # Matemáticas
        tk.Button(self.tab_dict["Matemáticas"],text="Monte Carlo π",command=self.monte_carlo).pack(pady=5)

        # Criptografía
        tk.Label(self.tab_dict["Criptografía"],text="Mensaje:").pack()
        self.msg_entry=tk.Entry(self.tab_dict["Criptografía"],width=50)
        self.msg_entry.pack()
        tk.Button(self.tab_dict["Criptografía"],text="RSA",command=self.rsa_demo).pack(pady=5)
        tk.Button(self.tab_dict["Criptografía"],text="AES",command=self.aes_demo).pack(pady=5)
        tk.Button(self.tab_dict["Criptografía"],text="SHA256",command=self.hash_demo).pack(pady=5)

    # Funciones
    def analizar_adn(self):
        seq=self.adn_entry.get()
        res=self.bio.analizar_adn(seq)
        messagebox.showinfo("ADN",f"Nucleótidos: {res}")

    def simular_evolucion(self):
        pobl=self.bio.evolucion_genetica()
        messagebox.showinfo("Evolución",f"Población final (primeros 3 individuos): {pobl[:3]}")

    def monte_carlo(self):
        pi_est=self.math.monte_carlo_pi()
        messagebox.showinfo("Monte Carlo",f"π ≈ {pi_est}")

    def rsa_demo(self):
        msg=self.msg_entry.get()
        cif=self.crypto.cifrar_rsa(msg)
        desc=self.crypto.descifrar_rsa(cif)
        messagebox.showinfo("RSA",f"Cifrado: {cif}\nDescifrado: {desc}")

    def aes_demo(self):
        msg=self.msg_entry.get()
        key="clave_final_pro"
        cif,nonce=self.crypto.cifrar_aes(key,msg)
        desc=self.crypto.descifrar_aes(key,cif,nonce)
        messagebox.showinfo("AES",f"Cifrado: {cif}\nDescifrado: {desc}")

    def hash_demo(self):
        msg=self.msg_entry.get()
        hash_val=self.crypto.hash_sha256(msg)
        messagebox.showinfo("SHA256",f"Hash: {hash_val}")

# ===========================
# EJECUCIÓN
# ===========================
if __name__=="__main__":
    LaboratorioFinalGUI()
