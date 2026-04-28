import numpy as np
import matplotlib.pyplot as plt
from matplotlib import animation
from mpl_toolkits.mplot3d import Axes3D
from qiskit import QuantumCircuit, Aer, execute
from qiskit.quantum_info import Statevector
import tkinter as tk
from tkinter import simpledialog, messagebox, filedialog
import threading
import winsound

# =========================
# SIMULADOR CUÁNTICO
# =========================
class QubitSimulator:
    def __init__(self, num_qubits=3):
        self.num_qubits = num_qubits
        self.state_sequence = [np.array([1,0])]  # Inicial |0>
        self.current_state = Statevector.from_label('0'*num_qubits)

    def apply_gate(self, gate, qubit=0):
        qc = QuantumCircuit(1)
        gate = gate.lower()
        if gate=='h': qc.h(0)
        elif gate=='x': qc.x(0)
        elif gate=='y': qc.y(0)
        elif gate=='z': qc.z(0)
        else: raise ValueError("Puerta desconocida")
        backend = Aer.get_backend('statevector_simulator')
        result = execute(qc, backend, initial_statevector=[1,0]).result()
        state = result.get_statevector()
        self.state_sequence.append(state)
        self.current_state = Statevector(state)

    def measure_qubit(self, qubit=0):
        backend = Aer.get_backend('qasm_simulator')
        qc = QuantumCircuit(1,1)
        qc.initialize(self.state_sequence[-1], 0)
        qc.measure(0,0)
        result = execute(qc, backend, shots=1).result()
        counts = result.get_counts()
        measured = list(counts.keys())[0]
        new_state = np.array([1,0]) if measured=='0' else np.array([0,1])
        self.state_sequence.append(new_state)
        self.current_state = Statevector(new_state)
        return measured

    def teleportation(self):
        qc = QuantumCircuit(3,3)
        qc.h(1)
        qc.cx(1,2)
        qc.cx(0,1)
        qc.h(0)
        qc.measure([0,1],[0,1])
        qc.cx(1,2)
        qc.cz(0,2)
        backend = Aer.get_backend('statevector_simulator')
        result = execute(qc, backend).result()
        state = result.get_statevector()
        self.state_sequence.append(state)
        self.current_state = Statevector(state)

    def deutsch_algorithm(self, f):
        qc = QuantumCircuit(2,1)
        qc.x(1); qc.h(0); qc.h(1)
        if f(0)^f(1):
            qc.cx(0,1)
        qc.h(0); qc.measure(0,0)
        backend = Aer.get_backend('qasm_simulator')
        result = execute(qc, backend, shots=1).result()
        counts = result.get_counts()
        self.state_sequence.append(np.array([1,0]) if '0' in counts else np.array([0,1]))
        self.current_state = Statevector(self.state_sequence[-1])

    def grover_algorithm(self, n=2, target=1):
        qc = QuantumCircuit(n,n)
        qc.h(range(n))
        qc.x(target)
        qc.h(n-1)
        qc.mct(list(range(n-1)), n-1)
        qc.h(n-1)
        qc.x(target)
        qc.h(range(n)); qc.x(range(n)); qc.h(n-1)
        qc.mct(list(range(n-1)), n-1)
        qc.h(n-1); qc.x(range(n)); qc.h(range(n))
        qc.measure(range(n), range(n))
        backend = Aer.get_backend('qasm_simulator')
        result = execute(qc, backend, shots=1).result()
        counts = result.get_counts()
        state = np.zeros(2**n)
        state[int(list(counts.keys())[0],2)] = 1
        self.state_sequence.append(state)
        self.current_state = Statevector(state)

    def export_results(self, filename):
        with open(filename,"w") as f:
            for i,state in enumerate(self.state_sequence):
                f.write(f"Paso {i}: {state}\n")
        messagebox.showinfo("Exportación", f"Resultados exportados a {filename}")

# =========================
# SIMULADOR AGUJERO NEGRO
# =========================
class BlackHoleSimulator:
    def __init__(self, num_particles=20, num_steps=800):
        self.M = 1.0
        self.G = 1.0
        self.c = 1.0
        self.dt = 0.01
        self.num_particles = num_particles
        self.num_steps = num_steps
        self.init_particles()
        self.prepare_traj()
        threading.Thread(target=self.play_sound).start()

    def init_particles(self):
        self.particles = []
        for i in range(self.num_particles):
            r = np.random.uniform(3,10)
            theta = np.random.uniform(0,2*np.pi)
            phi = np.random.uniform(-0.2,0.2)
            x = r*np.cos(theta)*np.cos(phi)
            y = r*np.sin(theta)*np.cos(phi)
            z = r*np.sin(phi)
            v = np.sqrt(self.G*self.M/r)
            vx = -v*np.sin(theta)
            vy = v*np.cos(theta)
            vz = 0
            self.particles.append({'pos':np.array([x,y,z]), 'vel':np.array([vx,vy,vz])})

    def prepare_traj(self):
        self.trajectories = [ [p['pos'].copy()] for p in self.particles]
        for step in range(self.num_steps):
            for i,p in enumerate(self.particles):
                a = self.acceleration(p['pos'])
                p['vel'] += a*self.dt
                p['vel'] = self.light_bending(p['pos'],p['vel'])
                p['pos'] += p['vel']*self.dt
                self.trajectories[i].append(p['pos'].copy())

    def acceleration(self,pos):
        r = np.linalg.norm(pos)
        if r<0.5: r=0.5
        return -self.G*self.M*pos/(r**3)

    def light_bending(self,pos,vel):
        r = np.linalg.norm(pos)
        bend_factor = 0.25*self.M/(r**2)
        return vel + bend_factor*np.cross(pos,vel)*self.dt

    def play_sound(self):
        freqs = np.linspace(500,50,15)
        for f in freqs:
            winsound.Beep(int(f), int(3000/len(freqs)))

    def animate(self):
        fig = plt.figure(figsize=(12,8))
        ax = fig.add_subplot(111, projection='3d')
        ax.set_xlim(-15,15); ax.set_ylim(-15,15); ax.set_zlim(-10,10)
        ax.set_facecolor('black')
        ax.grid(False); ax.set_xticks([]); ax.set_yticks([]); ax.set_zticks([])
        ax.set_title('Agujero Negro 3D', color='white')
        num_stars = 400
        stars = np.random.uniform(-20,20,(num_stars,3))
        star_colors = np.random.uniform(0.5,1,(num_stars,3))

        # Horizonte
        u,v = np.mgrid[0:2*np.pi:60j, 0:np.pi:30j]
        x_h = 2*np.cos(u)*np.sin(v)
        y_h = 2*np.sin(u)*np.sin(v)
        z_h = 2*np.cos(v)
        # Disco
        r_disk = np.linspace(2.2,12,60)
        theta_disk = np.linspace(0,2*np.pi,60)
        R,T = np.meshgrid(r_disk, theta_disk)
        X_disk = R*np.cos(T)
        Y_disk = R*np.sin(T)
        Z_disk = 0.2*np.sin(R*10)
        # Líneas partículas
        lines = [ax.plot([],[],[], lw=1.5)[0] for _ in range(self.num_particles)]

        def init():
            for line in lines:
                line.set_data([],[])
                line.set_3d_properties([])
            return lines

        def update(num):
            ax.cla()
            ax.set_xlim(-15,15); ax.set_ylim(-15,15); ax.set_zlim(-10,10)
            ax.set_facecolor('black')
            ax.set_xticks([]); ax.set_yticks([]); ax.set_zticks([])
            ax.set_title('Agujero Negro 3D', color='white')
            stars_distorted = stars.copy()
            for i in range(num_stars):
                r = np.linalg.norm(stars[i])
                if r<15:
                    stars_distorted[i] = stars[i]/(r/15)
            ax.scatter(stars_distorted[:,0], stars_distorted[:,1], stars_distorted[:,2], c=star_colors, s=1)
            ax.plot_surface(x_h, y_h, z_h, color='black', alpha=0.9)
            ax.plot_surface(X_disk,Y_disk,Z_disk*np.sin(num/15), color='orange', alpha=0.5)
            for i,line in enumerate(lines):
                data = np.array(self.trajectories[i][:num])
                line.set_data(data[:,0], data[:,1])
                line.set_3d_properties(data[:,2])
                line.set_color(plt.cm.viridis(i/self.num_particles))
            ax.view_init(elev=30, azim=(num/5)%360)
            return lines

        ani = animation.FuncAnimation(fig, update, frames=self.num_steps, init_func=init, interval=20, blit=False)
        plt.show()

# =========================
# INTERFAZ Tkinter
# =========================
sim_qubit = QubitSimulator()
sim_blackhole = BlackHoleSimulator()

def run_qubit():
    messagebox.showinfo("Qubits", "Sección cuántica seleccionada. Abre consola o agrega botones para controlar puertas y algoritmos.")

def run_blackhole():
    sim_blackhole.animate()

root = tk.Tk()
root.title("Laboratorio Cuántico y Espacial")
root.geometry("400x200")
tk.Label(root,text="Seleccione simulación:", font=("Arial",14)).pack(pady=10)
tk.Button(root,text="Simulador Cuántico", command=run_qubit).pack(pady=5)
tk.Button(root,text="Simulador Agujero Negro 3D", command=run_blackhole).pack(pady=5)
tk.Label(root,text="¡Todo combinado y listo para experimentar!", font=("Arial",10)).pack(pady=10)
root.mainloop()
