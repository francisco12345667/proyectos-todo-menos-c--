import numpy as np
import scipy.sparse as sp_sparse
from scipy.integrate import solve_ivp
import sympy as sp
import matplotlib.pyplot as plt
from matplotlib import animation, cm
from mpl_toolkits.mplot3d import Axes3D
import qutip as qt
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import pygame
import os
import csv
import datetime
import json
import imageio

# Initialize pygame for sounds
pygame.mixer.init()

# Sounds for quantum events
def play_sound(event_type):
    try:
        if event_type == 'collapse':
            sound = pygame.mixer.Sound(np.sin(np.linspace(0, 2*np.pi*440, 1000)).astype(np.float32))
            sound.play()
        elif event_type == 'measurement':
            sound = pygame.mixer.Sound(np.sin(np.linspace(0, 2*np.pi*880, 500)).astype(np.float32))
            sound.play()
        elif event_type == 'interaction':
            sound = pygame.mixer.Sound(np.sin(np.linspace(0, 2*np.pi*660, 750)).astype(np.float32))
            sound.play()
    except Exception as e:
        print(f"Sound error: {e}")

# Main Quantum Laboratory class
class QuantumLab:
    def __init__(self, root):
        self.root = root
        self.root.title("Ultimate Quantum Simulation Laboratory")
        self.root.geometry("1200x800")
        self.data_log = {}  # Store simulation results for export
        self.fig = None  # Store active figure for animations

        # Style configuration
        style = ttk.Style()
        style.configure("TButton", font=("Helvetica", 10))
        style.configure("TLabel", font=("Helvetica", 10))

        # Notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True)

        # Create tabs for all physics modules
        self.create_mechanics_tab()
        self.create_qed_tab()
        self.create_qft_tab()
        self.create_quantum_computing_tab()
        self.create_quantum_optics_tab()
        self.create_relativistic_tab()
        self.create_statistics_tab()
        self.create_advanced_sim_tab()

        # Export and settings panel
        control_frame = tk.Frame(self.root)
        control_frame.pack(fill='x', pady=5)
        tk.Button(control_frame, text="Export Results", command=self.export_results).pack(side='left', padx=5)
        tk.Button(control_frame, text="Save Animation", command=self.save_animation).pack(side='left', padx=5)
        tk.Label(control_frame, text="Animation Speed (ms):").pack(side='left', padx=5)
        self.anim_speed = tk.Entry(control_frame, width=5)
        self.anim_speed.pack(side='left')
        self.anim_speed.insert(0, "50")

    def export_results(self):
        try:
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            # Save data to CSV
            for key, data in self.data_log.items():
                np.savetxt(f"{key}_{timestamp}.csv", data, delimiter=",")
            # Save current plot
            if self.fig:
                self.fig.savefig(f"plot_{timestamp}.png")
            # Save JSON metadata
            with open(f"metadata_{timestamp}.json", 'w') as f:
                json.dump({"timestamp": timestamp, "simulations": list(self.data_log.keys())}, f)
            messagebox.showinfo("Export", "Results exported: CSV, PNG, JSON.")
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export: {e}")

    def save_animation(self):
        try:
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = filedialog.asksaveasfilename(defaultextension=".mp4", filetypes=[("MP4 files", "*.mp4")])
            if file_path and self.fig:
                writer = animation.FFMpegWriter(fps=1000/int(self.anim_speed.get()))
                self.anim.save(file_path, writer=writer)
                messagebox.showinfo("Save Animation", f"Animation saved as {file_path}")
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save animation: {e}")

    # Documentación: Mecánica cuántica simula funciones de onda con animaciones 1D, 2D, 3D y potenciales dinámicos.
    def create_mechanics_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Mecánica Cuántica")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Potencial (ej: x**2, np.sin(x))").pack(side='left')
        self.potential_entry = tk.Entry(frame, width=20)
        self.potential_entry.pack(side='left', padx=5)
        self.potential_entry.insert(0, "x**2")

        tk.Label(frame, text="Dimensión (1,2,3)").pack(side='left', padx=5)
        self.dim_entry = tk.Entry(frame, width=5)
        self.dim_entry.pack(side='left')
        self.dim_entry.insert(0, "1")

        tk.Label(frame, text="Partículas").pack(side='left', padx=5)
        self.particles_entry = tk.Entry(frame, width=5)
        self.particles_entry.pack(side='left')
        self.particles_entry.insert(0, "1")

        tk.Button(tab, text="Simular Evolución", command=self.simulate_wavefunction).pack(pady=5)

    def simulate_wavefunction(self):
        try:
            dim = int(self.dim_entry.get())
            potential_str = self.potential_entry.get()
            n_particles = int(self.particles_entry.get())
            x = np.linspace(-5, 5, 100)
            interval = int(self.anim_speed.get())

            if dim == 1:
                # 1D Schrödinger with multiple particles
                psi0 = np.exp(-x**2 / 2) / np.pi**0.25 * np.ones((n_particles, 100), dtype=complex)
                dx = x[1] - x[0]
                V = eval(potential_str, {'x': x, 'np': np, 'sin': np.sin, 'cos': np.cos})
                L = sp_sparse.diags([1, -2, 1], [-1, 0, 1], shape=(100, 100)) / dx**2
                H = -0.5 * L + sp_sparse.diags(V)
                t = np.linspace(0, 2, 100)
                sol = [solve_ivp(lambda t, y: -1j * H @ y, [0, 2], psi0[i], t_eval=t, method='RK45') for i in range(n_particles)]

                self.fig, ax = plt.subplots()
                lines = [ax.plot(x, np.abs(psi0[i])**2, label=f'Partícula {i+1}')[0] for i in range(n_particles)]
                ax.plot(x, V / np.max(V) * 0.5, 'k--', label='Potencial')
                ax.legend()
                ax.set_ylim(0, 1)

                def animate(i):
                    for j, line in enumerate(lines):
                        line.set_ydata(np.abs(sol[j].y[:, i])**2)
                    play_sound('collapse')
                    return lines

                self.anim = animation.FuncAnimation(self.fig, animate, frames=len(t), interval=interval, blit=True)
                self.data_log['mechanics_1d'] = np.abs(sol[0].y)**2
                plt.show()

            elif dim == 2:
                # 2D wavefunction with animation
                X, Y = np.meshgrid(x, x)
                psi0 = np.exp(-(X**2 + Y**2)/2) / np.pi**0.5
                V = eval(potential_str, {'x': X, 'np': np, 'sin': np.sin, 'cos': np.cos})
                self.fig = plt.figure()
                ax = self.fig.add_subplot(111, projection='3d')
                surf = ax.plot_surface(X, Y, np.abs(psi0)**2, cmap=cm.viridis)

                def animate(i):
                    ax.clear()
                    phase = np.exp(-1j * i * 0.1)
                    psi = psi0 * phase
                    surf = ax.plot_surface(X, Y, np.abs(psi)**2, cmap=cm.viridis)
                    ax.set_zlim(0, 1)
                    ax.set_title(f"Tiempo: {i*0.02:.2f}")
                    play_sound('collapse')
                    return surf,

                self.anim = animation.FuncAnimation(self.fig, animate, frames=100, interval=interval)
                self.data_log['mechanics_2d'] = np.abs(psi0)**2
                plt.show()

            elif dim == 3:
                # 3D isosurface animation
                from mpl_toolkits.mplot3d.art3d import Poly3DCollection
                X, Y, Z = np.meshgrid(x[:50], x[:50], x[:50])
                psi0 = np.exp(-(X**2 + Y**2 + Z**2)/2) / np.pi**0.75
                self.fig = plt.figure()
                ax = self.fig.add_subplot(111, projection='3d')

                def animate(i):
                    ax.clear()
                    psi = psi0 * np.exp(-1j * i * 0.1)
                    prob = np.abs(psi)**2
                    verts, faces, _, _ = measure.marching_cubes(prob, level=0.1)
                    ax.add_collection3d(Poly3DCollection(verts[faces], alpha=0.5, cmap=cm.viridis))
                    ax.set_xlim(-5, 5)
                    ax.set_ylim(-5, 5)
                    ax.set_zlim(-5, 5)
                    play_sound('collapse')
                    return ax,

                self.anim = animation.FuncAnimation(self.fig, animate, frames=50, interval=interval*2)
                self.data_log['mechanics_3d'] = np.abs(psi0)**2
                plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Simulation failed: {e}")

    # Documentación: QED simula interacción luz-materia con animaciones de fotones y diagramas de Feynman.
    def create_qed_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="QED")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Acoplamiento g").pack(side='left')
        self.coupling_entry = tk.Entry(frame, width=10)
        self.coupling_entry.pack(side='left', padx=5)
        self.coupling_entry.insert(0, "0.1")

        tk.Button(tab, text="Simular Emisión/Absorción", command=self.simulate_qed).pack(pady=5)

    def simulate_qed(self):
        try:
            g = float(self.coupling_entry.get())
            interval = int(self.anim_speed.get())
            N = 10
            a = qt.destroy(N)
            sm = qt.sigmam()
            H = a.dag() * a + sm.dag() * sm + g * (a * sm.dag() + a.dag() * sm)
            psi0 = qt.tensor(qt.basis(N, 1), qt.basis(2, 1))
            times = np.linspace(0, 10, 100)
            c_ops = [np.sqrt(0.1) * a, np.sqrt(0.05) * sm]
            result = qt.mesolve(H, psi0, times, c_ops)

            # Photon and atom probability animation
            self.fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 8))
            photon_prob = [qt.expect(qt.tensor(qt.num(N), qt.qeye(2)), state) for state in result.states]
            atom_prob = [qt.expect(qt.tensor(qt.qeye(N), qt.sigmaz()), state) for state in result.states]
            line1, = ax1.plot(times, photon_prob, label='Fotones')
            line2, = ax2.plot(times, atom_prob, label='Átomo (σ_z)')
            ax1.legend()
            ax2.legend()
            ax1.set_ylim(0, max(photon_prob)*1.1)
            ax2.set_ylim(min(atom_prob)*1.1, max(atom_prob)*1.1)

            def animate(i):
                line1.set_xdata(times[:i])
                line1.set_ydata(photon_prob[:i])
                line2.set_xdata(times[:i])
                line2.set_ydata(atom_prob[:i])
                play_sound('interaction')
                return line1, line2

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval, blit=True)
            self.data_log['qed'] = np.array([photon_prob, atom_prob])

            # Feynman diagram animation
            self.fig2, ax2 = plt.subplots()
            def animate_feynman(i):
                ax2.clear()
                ax2.set_xlim(-1, 1)
                ax2.set_ylim(-1, 1)
                t = i / 50
                ax2.arrow(-0.5, 0, 1, 0, head_width=0.05, color='b', label='Electrón')
                ax2.plot([0, t-0.5], [0, t], 'r-', label='Fotón')
                ax2.plot([0], [0], 'go', label='Interacción')
                ax2.text(0, 0.1, f"t={t:.2f}")
                ax2.legend()
                return ax2,

            self.anim2 = animation.FuncAnimation(self.fig2, animate_feynman, frames=50, interval=interval)
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"QED simulation failed: {e}")

    # Documentación: QFT simula campos cuánticos con animaciones de partículas y fluctuaciones.
    def create_qft_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="QFT")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Sitios de campo").pack(side='left')
        self.sites_entry = tk.Entry(frame, width=5)
        self.sites_entry.pack(side='left', padx=5)
        self.sites_entry.insert(0, "5")

        tk.Button(tab, text="Simular Colisión", command=self.simulate_qft).pack(pady=5)

    def simulate_qft(self):
        try:
            N = int(self.sites_entry.get())
            interval = int(self.anim_speed.get())
            a = [qt.destroy(3) for _ in range(N)]
            H = sum(a[i].dag() * a[i] + 0.1 * (a[i].dag() * a[(i+1)%N] + a[i] * a[(i+1)%N].dag()) for i in range(N))
            psi0 = qt.tensor([qt.basis(3, 1) if i == 0 else qt.basis(3, 0) for i in range(N)])
            times = np.linspace(0, 10, 100)
            result = qt.mesolve(H, psi0, times)

            # Animation of particle density
            self.fig, ax = plt.subplots()
            densities = np.array([[qt.expect(a[i].dag() * a[i], state) for i in range(N)] for state in result.states])
            lines = [ax.plot(range(N), density[0], label=f'Sitio {i}')[0] for i in range(N)]
            ax.legend()
            ax.set_ylim(0, np.max(density)*1.1)

            def animate(i):
                for j, line in enumerate(lines):
                    line.set_ydata(density[i])
                play_sound('interaction')
                return lines

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval, blit=True)
            self.data_log['qft'] = density

            # Fluctuation animation
            self.fig2, ax2 = plt.subplots()
            fluct = np.std(density, axis=1)
            line, = ax2.plot(times, fluct, label='Fluctuaciones')
            ax2.legend()
            ax2.set_ylim(0, max(fluct)*1.1)

            def animate_fluct(i):
                line.set_xdata(times[:i])
                line.set_ydata(fluct[:i])
                return line,

            self.anim2 = animation.FuncAnimation(self.fig2, animate_fluct, frames=len(times), interval=interval)
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"QFT simulation failed: {e}")

    # Documentación: Computación cuántica simula qubits, algoritmos y decoherencia con animaciones.
    def create_quantum_computing_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Computación Cuántica")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Qubits").pack(side='left')
        self.qubits_entry = tk.Entry(frame, width=5)
        self.qubits_entry.pack(side='left', padx=5)
        self.qubits_entry.insert(0, "2")

        tk.Label(frame, text="Algoritmo (Deutsch, Grover, Teleport)").pack(side='left', padx=5)
        self.algo_entry = tk.Entry(frame, width=15)
        self.algo_entry.pack(side='left')
        self.algo_entry.insert(0, "Deutsch")

        tk.Label(frame, text="Decoherencia").pack(side='left', padx=5)
        self.deco_entry = tk.Entry(frame, width=5)
        self.deco_entry.pack(side='left')
        self.deco_entry.insert(0, "0.1")

        tk.Button(tab, text="Simular Algoritmo", command=self.simulate_quantum_computing).pack(pady=5)

    def simulate_quantum_computing(self):
        try:
            n = int(self.qubits_entry.get())
            algo = self.algo_entry.get().lower()
            gamma = float(self.deco_entry.get())
            interval = int(self.anim_speed.get())

            if algo == "deutsch":
                # Deutsch algorithm with Bloch sphere animation
                psi0 = qt.tensor(qt.basis(2, 0), qt.basis(2, 1))
                H = qt.hadamard_transform(2) * qt.Qobj([[1, 0], [0, -1]]) * qt.hadamard_transform(2)
                times = np.linspace(0, 1, 50)
                c_ops = [np.sqrt(gamma) * qt.tensor(qt.sigmax(), qt.qeye(2))]
                result = qt.mesolve(H, psi0, times, c_ops)

                self.fig = plt.figure()
                b = qt.Bloch(fig=self.fig)
                states = [state.ptrace(0) for state in result.states]
                b.add_states(states)
                b.render()

                def animate(i):
                    b.clear()
                    b.add_states(states[:i+1])
                    b.render()
                    play_sound('measurement')
                    return b.fig.gca(),

                self.anim = animation.FuncAnimation(self.fig, animate, frames=len(states), interval=interval)
                self.data_log['deutsch'] = np.array([qt.expect(qt.sigmax(), s) for s in states])
                plt.show()

            elif algo == "grover":
                # Grover with probability animation
                U = qt.Qobj([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, -1]])
                psi0 = qt.basis(4, 0)
                times = np.linspace(0, 3, 100)
                c_ops = [np.sqrt(gamma) * qt.qeye(4)]
                result = qt.mesolve(U, psi0, times, c_ops)

                self.fig, ax = plt.subplots()
                probs = np.array([np.abs(state.full().flatten())**2 for state in result.states])
                lines = [ax.plot(times, probs[:, i], label=f'Estado {i}')[0] for i in range(4)]
                ax.legend()
                ax.set_ylim(0, 1)

                def animate(i):
                    for j, line in enumerate(lines):
                        line.set_xdata(times[:i])
                        line.set_ydata(probs[:i, j])
                    play_sound('measurement')
                    return lines

                self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval, blit=True)
                self.data_log['grover'] = probs
                plt.show()

            elif algo == "teleport":
                # Quantum teleportation with density matrix animation
                psi = qt.bell_state()
                chan = qt.to_super(qt.hadamard_transform())
                times = np.linspace(0, 1, 50)
                states = [chan(qt.ket2dm(psi * np.exp(-1j * t))) for t in times]

                self.fig, ax = plt.subplots()
                im = ax.imshow(np.abs(states[0].full()), cmap='viridis')
                plt.colorbar(im, ax=ax)
                ax.set_title("Matriz de Densidad")

                def animate(i):
                    im.set_data(np.abs(states[i].full()))
                    ax.set_title(f"Matriz de Densidad t={times[i]:.2f}")
                    play_sound('measurement')
                    return im,

                self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval)
                self.data_log['teleport'] = np.array([s.full() for s in states])
                plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Quantum computing simulation failed: {e}")

    # Documentación: Óptica cuántica simula interferencia y entrelazamiento con animaciones.
    def create_quantum_optics_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Óptica Cuántica")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Momento k0").pack(side='left')
        self.k0_entry = tk.Entry(frame, width=5)
        self.k0_entry.pack(side='left', padx=5)
        self.k0_entry.insert(0, "5")

        tk.Button(tab, text="Simular Interferencia", command=self.simulate_optics).pack(pady=5)

    def simulate_optics(self):
        try:
            k0 = float(self.k0_entry.get())
            interval = int(self.anim_speed.get())
            x = np.linspace(-10, 10, 200)
            psi0 = np.exp(-(x**2)/2) * np.exp(1j * k0 * x) / np.pi**0.25
            dx = x[1] - x[0]
            L = sp_sparse.diags([1, -2, 1], [-1, 0, 1], shape=(200, 200)) / dx**2
            H = -0.5 * L + sp_sparse.diags(np.sin(x)**2)  # Slit-like potential
            times = np.linspace(0, 2, 100)
            sol = solve_ivp(lambda t, y: -1j * H @ y, [0, 2], psi0, t_eval=times, method='RK45')

            # 2D interference pattern
            X, Y = np.meshgrid(x, np.linspace(-5, 5, 100))
            psi_2d = np.outer(sol.y[:, 0], np.exp(-(Y**2)/2))

            self.fig = plt.figure(figsize=(10, 5))
            ax1 = self.fig.add_subplot(121)
            ax2 = self.fig.add_subplot(122, projection='3d')
            line, = ax1.plot(x, np.abs(sol.y[:, 0])**2, label='|ψ|²')
            surf = ax2.plot_surface(X, Y, np.abs(psi_2d)**2, cmap=cm.viridis)
            ax1.legend()

            def animate(i):
                ax1.clear()
                ax2.clear()
                line, = ax1.plot(x, np.abs(sol.y[:, i])**2, label='|ψ|²')
                psi_2d_i = np.outer(sol.y[:, i], np.exp(-(Y**2)/2))
                surf = ax2.plot_surface(X, Y, np.abs(psi_2d_i)**2, cmap=cm.viridis)
                ax1.legend()
                ax1.set_ylim(0, 1)
                ax2.set_zlim(0, 1)
                play_sound('collapse')
                return line, surf

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval)
            self.data_log['optics'] = np.abs(sol.y)**2
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Optics simulation failed: {e}")

    # Documentación: Relativista simula ecuaciones de Dirac y Klein-Gordon con animaciones.
    def create_relativistic_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Relativista")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Masa m").pack(side='left')
        self.mass_entry = tk.Entry(frame, width=5)
        self.mass_entry.pack(side='left', padx=5)
        self.mass_entry.insert(0, "1")

        tk.Button(tab, text="Simular Dirac", command=self.simulate_dirac).pack(pady=5)
        tk.Button(tab, text="Simular Klein-Gordon", command=self.simulate_klein_gordon).pack(pady=5)

    def simulate_dirac(self):
        try:
            m = float(self.mass_entry.get())
            interval = int(self.anim_speed.get())
            p = 1
            times = np.linspace(0, 10, 100)
            psi0 = np.array([1, 0], dtype=complex)
            H = np.array([[m, p], [p, -m]])

            def dirac_eq(t, y):
                return -1j * (H @ y)

            sol = solve_ivp(dirac_eq, [0, 10], psi0, t_eval=times, method='RK45')

            self.fig, ax = plt.subplots()
            prob1 = np.abs(sol.y[0, :])**2
            prob2 = np.abs(sol.y[1, :])**2
            line1, = ax.plot(times, prob1, label='Componente 1')
            line2, = ax.plot(times, prob2, label='Componente 2')
            ax.legend()
            ax.set_ylim(0, max(max(prob1), max(prob2))*1.1)

            def animate(i):
                line1.set_xdata(times[:i])
                line1.set_ydata(prob1[:i])
                line2.set_xdata(times[:i])
                line2.set_ydata(prob2[:i])
                play_sound('measurement')
                return line1, line2

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval, blit=True)
            self.data_log['dirac'] = np.array([prob1, prob2])
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Dirac simulation failed: {e}")

    def simulate_klein_gordon(self):
        try:
            m = float(self.mass_entry.get())
            interval = int(self.anim_speed.get())
            x = np.linspace(-5, 5, 100)
            psi0 = np.exp(-x**2 / 2) / np.pi**0.25
            dx = x[1] - x[0]
            L = sp_sparse.diags([1, -2, 1], [-1, 0, 1], shape=(100, 100)) / dx**2
            H = L + sp_sparse.diags([m**2] * 100)
            times = np.linspace(0, 2, 100)
            sol = solve_ivp(lambda t, y: -1j * H @ y, [0, 2], psi0, t_eval=times, method='RK45')

            self.fig, ax = plt.subplots()
            line, = ax.plot(x, np.abs(sol.y[:, 0])**2, label='|ψ|²')
            ax.legend()
            ax.set_ylim(0, 1)

            def animate(i):
                line.set_ydata(np.abs(sol.y[:, i])**2)
                play_sound('collapse')
                return line,

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval, blit=True)
            self.data_log['klein_gordon'] = np.abs(sol.y)**2
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Klein-Gordon simulation failed: {e}")

    # Documentación: Estadística cuántica simula distribuciones Bose-Einstein y Fermi-Dirac.
    def create_statistics_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Estadística")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Temperatura (β)").pack(side='left')
        self.beta_entry = tk.Entry(frame, width=5)
        self.beta_entry.pack(side='left', padx=5)
        self.beta_entry.insert(0, "1")

        tk.Button(tab, text="Simular Bose-Einstein", command=self.simulate_bose_einstein).pack(pady=5)
        tk.Button(tab, text="Simular Fermi-Dirac", command=self.simulate_fermi_dirac).pack(pady=5)

    def simulate_bose_einstein(self):
        try:
            beta = np.linspace(0.1, 2, 50)
            interval = int(self.anim_speed.get())
            e = np.linspace(0, 10, 100)
            mu = 0
            self.fig, ax = plt.subplots()
            n_be = 1 / (np.exp(beta[0] * (e - mu)) - 1)
            line, = ax.plot(e, n_be, label='Bose-Einstein')
            ax.legend()
            ax.set_ylim(0, max(n_be)*1.1)

            def animate(i):
                n_be = 1 / (np.exp(beta[i] * (e - mu)) - 1)
                line.set_ydata(n_be)
                ax.set_title(f"Bose-Einstein β={beta[i]:.2f}")
                play_sound('collapse')
                return line,

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(beta), interval=interval, blit=True)
            self.data_log['bose_einstein'] = n_be
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Bose-Einstein simulation failed: {e}")

    def simulate_fermi_dirac(self):
        try:
            beta = np.linspace(0.1, 2, 50)
            interval = int(self.anim_speed.get())
            e = np.linspace(0, 10, 100)
            mu = 0
            self.fig, ax = plt.subplots()
            n_fd = 1 / (np.exp(beta[0] * (e - mu)) + 1)
            line, = ax.plot(e, n_fd, label='Fermi-Dirac')
            ax.legend()
            ax.set_ylim(0, 1)

            def animate(i):
                n_fd = 1 / (np.exp(beta[i] * (e - mu)) + 1)
                line.set_ydata(n_fd)
                ax.set_title(f"Fermi-Dirac β={beta[i]:.2f}")
                play_sound('collapse')
                return line,

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(beta), interval=interval, blit=True)
            self.data_log['fermi_dirac'] = n_fd
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Fermi-Dirac simulation failed: {e}")

    # Documentación: Simulación avanzada con entornos dinámicos, decoherencia y visualización.
    def create_advanced_sim_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Avanzado")

        frame = tk.Frame(tab)
        frame.pack(fill='x', padx=10, pady=5)
        tk.Label(frame, text="Tasa de Decoherencia").pack(side='left')
        self.deco_rate_entry = tk.Entry(frame, width=5)
        self.deco_rate_entry.pack(side='left', padx=5)
        self.deco_rate_entry.insert(0, "0.1")

        tk.Button(tab, text="Simular Entorno Dinámico", command=self.simulate_advanced).pack(pady=5)

    def simulate_advanced(self):
        try:
            gamma = float(self.deco_rate_entry.get())
            interval = int(self.anim_speed.get())
            H = qt.sigmaz() + 0.5 * qt.sigmax()
            c_ops = [np.sqrt(gamma) * qt.sigmax(), np.sqrt(gamma) * qt.sigmaz()]
            psi0 = qt.basis(2, 0)
            times = np.linspace(0, 10, 100)
            result = qt.mesolve(H, psi0, times, c_ops)

            # 3D Bloch sphere and expectation values animation
            self.fig = plt.figure(figsize=(10, 5))
            ax1 = self.fig.add_subplot(121, projection='3d')
            ax2 = self.fig.add_subplot(122)
            b = qt.Bloch(fig=self.fig, axes=ax1)
            b.add_states(result.states)
            ops = [qt.sigmax(), qt.sigmay(), qt.sigmaz()]
            expects = [qt.expect(op, result.states) for op in ops]
            lines = [ax2.plot(times, exp, label=f'<σ_{l}>')[0] for exp, l in zip(expects, ['x', 'y', 'z'])]
            ax2.legend()
            ax2.set_ylim(-1, 1)

            def animate(i):
                ax1.clear()
                b = qt.Bloch(fig=self.fig, axes=ax1)
                b.add_states(result.states[:i+1])
                b.render()
                for line, exp in zip(lines, expects):
                    line.set_xdata(times[:i])
                    line.set_ydata(exp[:i])
                play_sound('collapse')
                return lines + [ax1]

            self.anim = animation.FuncAnimation(self.fig, animate, frames=len(times), interval=interval)
            self.data_log['advanced'] = np.array(expects)
            plt.show()

        except Exception as e:
            messagebox.showerror("Error", f"Advanced simulation failed: {e}")

if __name__ == "__main__":
    try:
        root = tk.Tk()
        app = QuantumLab(root)
        root.mainloop()
    except Exception as e:
        print(f"Application error: {e}")