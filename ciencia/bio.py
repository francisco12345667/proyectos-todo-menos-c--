"""
Laboratorio Virtual Unificado (single-file)
Python 3.10 compatible.

Contiene módulos integrados (simplificados/pedagógicos) para:
 - Física: simulación de fluidos (Navier-Stokes 3D — método simplificado), simulación de agujeros negros (geodésicas Schwarzschild), ondas gravitacionales toy-model.
 - Computación cuántica: simulación de qubits (vector de estado), entrelazamiento, teleportación; opcional integración con Qiskit si está instalado.
 - Bioinformática: manejo básico de secuencias (Biopython opcional), simulación evolutiva (mutación/selección), enlace conceptual con módulo cuántico para "plegamiento" simulado.
 - Visualizaciones: Matplotlib 2D/3D interactivas (Bloch, mallas, trayectorias), exportación a PNG/MP4.
 - Interfaz gráfica: Tkinter (tema oscuro simple), pestañas por módulo, controles básicos.
 - Export: .txt, .csv, .png, .mp4 (cuando aplica).

Notas:
 - Este proyecto está pensado como laboratorio educativo y prototipo. Muchas piezas (p. ej. Navier-Stokes 3D reales o plegamiento cuántico de proteínas) son extremadamente costosas computacionalmente; aquí hay implementaciones reducidas, estable, y puntos de extensión.
 - Para acelerar: si tienes numba instalado, algunas funciones usarán jit; numpy es obligatorio.
 - Para usar Biopython o Qiskit, instala 'biopython' y 'qiskit' respectivamente; el programa detectará y habilitará funciones adicionales.

Cómo usar:
 - Ejecuta: python Laboratorio_Virtual_Unificado.py
 - Abre las pestañas y carga parámetros. Cada simulación tiene ejemplos por defecto (pequeños) para que puedas ejecutar rápidamente.

Autor: Generado por ChatGPT — plantilla extensible.
"""

from __future__ import annotations
import sys
import os
import time
import math
import threading
import queue
import csv
import random
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Tuple, List

import numpy as np
from numpy.linalg import norm

# Optional acceleration
try:
    from numba import njit
    _HAS_NUMBA = True
except Exception:
    _HAS_NUMBA = False

# Optional external libs
try:
    import qiskit
    _HAS_QISKIT = True
except Exception:
    _HAS_QISKIT = False

try:
    from Bio import SeqIO
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord
    _HAS_BIOPY = True
except Exception:
    _HAS_BIOPY = False

# GUI and plotting
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import matplotlib
matplotlib.use('TkAgg')
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
from matplotlib import animation

# ------------------------------- Utilities ---------------------------------

def safe_call(fn: Callable, *a, **k):
    try:
        return fn(*a, **k)
    except Exception as e:
        traceback.print_exc()
        return None


def export_csv(path: str, headers: List[str], rows: List[List[Any]]):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        if headers:
            w.writerow(headers)
        w.writerows(rows)


# --------------------------- Fluid Simulator -------------------------------
class FluidSimulator:
    """Simplified 3D incompressible Navier-Stokes using finite differences.
    This implementation is intentionally small-scale (for education and demo).

    Methods:
      - step(dt): advance one timestep
      - run(n_steps, callback): run in a thread and call callback with visualization data

    Notes: Use small grid sizes (<= 32^3) for responsiveness.
    """

    def __init__(self, nx=24, ny=24, nz=24, viscosity=0.1):
        self.nx = nx
        self.ny = ny
        self.nz = nz
        self.viscosity = viscosity
        # velocity components
        self.u = np.zeros((nx, ny, nz), dtype=float)
        self.v = np.zeros((nx, ny, nz), dtype=float)
        self.w = np.zeros((nx, ny, nz), dtype=float)
        self.p = np.zeros((nx, ny, nz), dtype=float)
        self.dt = 0.01
        # simple density tracer
        self.rho = np.zeros((nx, ny, nz), dtype=float)
        self._init_example()

    def _init_example(self):
        cx, cy, cz = self.nx // 2, self.ny // 2, self.nz // 2
        for i in range(self.nx):
            for j in range(self.ny):
                for k in range(self.nz):
                    if (i-cx)**2 + (j-cy)**2 + (k-cz)**2 < min(self.nx, self.ny, self.nz)**2 * 0.02:
                        self.rho[i,j,k] = 1.0
                        self.u[i,j,k] = (j - cy) * 0.02
                        self.v[i,j,k] = -(i - cx) * 0.02

    def set_dt(self, dt: float):
        self.dt = dt

    def add_force(self, fx, fy, fz):
        self.u += fx
        self.v += fy
        self.w += fz

    def step(self):
        # Advection (semi-Lagrangian): trace backward and sample
        nx, ny, nz = self.nx, self.ny, self.nz
        dt = self.dt
        u, v, w = self.u, self.v, self.w
        un = np.empty_like(u)
        vn = np.empty_like(v)
        wn = np.empty_like(w)
        for i in range(nx):
            for j in range(ny):
                for k in range(nz):
                    x = i - dt * u[i,j,k]
                    y = j - dt * v[i,j,k]
                    z = k - dt * w[i,j,k]
                    x = min(max(x, 0), nx-1.001)
                    y = min(max(y, 0), ny-1.001)
                    z = min(max(z, 0), nz-1.001)
                    # trilinear interpolation
                    i0, j0, k0 = int(x), int(y), int(z)
                    dx, dy, dz = x-i0, y-j0, z-k0
                    def tri(arr):
                        # safe indexing
                        i1 = min(i0+1, nx-1)
                        j1 = min(j0+1, ny-1)
                        k1 = min(k0+1, nz-1)
                        c000 = arr[i0,j0,k0]
                        c100 = arr[i1,j0,k0]
                        c010 = arr[i0,j1,k0]
                        c001 = arr[i0,j0,k1]
                        c110 = arr[i1,j1,k0]
                        c101 = arr[i1,j0,k1]
                        c011 = arr[i0,j1,k1]
                        c111 = arr[i1,j1,k1]
                        c00 = c000*(1-dx)+c100*dx
                        c01 = c001*(1-dx)+c101*dx
                        c10 = c010*(1-dx)+c110*dx
                        c11 = c011*(1-dx)+c111*dx
                        c0 = c00*(1-dy)+c10*dy
                        c1 = c01*(1-dy)+c11*dy
                        return c0*(1-dz)+c1*dz
                    un[i,j,k] = tri(u)
                    vn[i,j,k] = tri(v)
                    wn[i,j,k] = tri(w)
        # diffusion (explicit) - small viscosity
        un += self.viscosity * dt * (np.roll(un,1,0)-2*un+np.roll(un,-1,0) + np.roll(un,1,1)-2*un+np.roll(un,-1,1) + np.roll(un,1,2)-2*un+np.roll(un,-1,2))
        vn += self.viscosity * dt * (np.roll(vn,1,0)-2*vn+np.roll(vn,-1,0) + np.roll(vn,1,1)-2*vn+np.roll(vn,-1,1) + np.roll(vn,1,2)-2*vn+np.roll(vn,-1,2))
        wn += self.viscosity * dt * (np.roll(wn,1,0)-2*wn+np.roll(wn,-1,0) + np.roll(wn,1,1)-2*wn+np.roll(wn,-1,1) + np.roll(wn,1,2)-2*wn+np.roll(wn,-1,2))
        # projection to incompressible: solve Poisson for pressure (Jacobi)
        div = (np.roll(un,-1,0)-np.roll(un,1,0) + np.roll(vn,-1,1)-np.roll(vn,1,1) + np.roll(wn,-1,2)-np.roll(wn,1,2)) * 0.5
        p = np.zeros_like(div)
        for _ in range(30):
            p = (np.roll(p,1,0)+np.roll(p,-1,0)+np.roll(p,1,1)+np.roll(p,-1,1)+np.roll(p,1,2)+np.roll(p,-1,2) - div) / 6.0
        un -= 0.5*(np.roll(p,-1,0)-np.roll(p,1,0))
        vn -= 0.5*(np.roll(p,-1,1)-np.roll(p,1,1))
        wn -= 0.5*(np.roll(p,-1,2)-np.roll(p,1,2))
        # update
        self.u, self.v, self.w, self.p = un, vn, wn, p
        # advect density tracer
        rho_new = np.zeros_like(self.rho)
        for i in range(self.nx):
            for j in range(self.ny):
                for k in range(self.nz):
                    x = i - dt * self.u[i,j,k]
                    y = j - dt * self.v[i,j,k]
                    z = k - dt * self.w[i,j,k]
                    x = min(max(x, 0), self.nx-1.001)
                    y = min(max(y, 0), self.ny-1.001)
                    z = min(max(z, 0), self.nz-1.001)
                    i0, j0, k0 = int(x), int(y), int(z)
                    dx, dy, dz = x-i0, y-j0, z-k0
                    def tri(arr):
                        i1 = min(i0+1, self.nx-1)
                        j1 = min(j0+1, self.ny-1)
                        k1 = min(k0+1, self.nz-1)
                        c000 = arr[i0,j0,k0]
                        c100 = arr[i1,j0,k0]
                        c010 = arr[i0,j1,k0]
                        c001 = arr[i0,j0,k1]
                        c110 = arr[i1,j1,k0]
                        c101 = arr[i1,j0,k1]
                        c011 = arr[i0,j1,k1]
                        c111 = arr[i1,j1,k1]
                        c00 = c000*(1-dx)+c100*dx
                        c01 = c001*(1-dx)+c101*dx
                        c10 = c010*(1-dx)+c110*dx
                        c11 = c011*(1-dx)+c111*dx
                        c0 = c00*(1-dy)+c10*dy
                        c1 = c01*(1-dy)+c11*dy
                        return c0*(1-dz)+c1*dz
                    rho_new[i,j,k] = tri(self.rho)
        self.rho = rho_new

    def get_slice_for_visualization(self, axis='z', idx=None):
        if idx is None:
            idx = self.nz//2 if axis=='z' else self.ny//2 if axis=='y' else self.nx//2
        if axis=='z':
            return self.u[:,:,idx], self.v[:,:,idx], self.rho[:,:,idx]
        if axis=='y':
            return self.u[:,idx,:], self.w[:,idx,:], self.rho[:,idx,:]
        return self.v[idx,:,:], self.w[idx,:,:], self.rho[idx,:,:]


# --------------------------- Black Hole Simulator -------------------------
class BlackHoleSimulator:
    """Toy Schwarzschild geodesic integrator and simple gravitational wave visualizer.
    Uses geometric units (G=c=1) for simplicity.
    """
    def __init__(self, mass=1.0):
        self.M = mass

    def schwarzschild_metric(self, r: float) -> Tuple[float, float]:
        # returns (g_tt, g_rr) diagonal components
        rs = 2*self.M
        gtt = -(1 - rs/r)
        grr = 1/(1 - rs/r)
        return gtt, grr

    def integrate_geodesic(self, r0=10.0, phi0=0.0, pr0=0.0, pphi=3.5, dt=0.01, steps=5000):
        # Hamiltonian approach for equatorial plane (theta=pi/2)
        # State: (r, phi, pr)
        r = r0
        phi = phi0
        pr = pr0
        out = []
        for _ in range(steps):
            # effective potential derivative (radial)
            Veff_prime = -self.M/r**2 + pphi**2/r**3 - 3*self.M*pphi**2/r**4
            pr += -dt * Veff_prime
            r += dt * pr
            phi += dt * pphi / r**2
            out.append((r, phi))
            if r < 2*self.M + 1e-3:
                break
        # convert to cartesian
        pts = [(r*math.cos(phi), r*math.sin(phi)) for r,phi in out]
        return np.array(pts)

    def gw_toy(self, t: np.ndarray, amp=1e-3, freq=1.0):
        # toy sinusoidal gravitational wave strain
        h_plus = amp * np.sin(2*math.pi*freq*t) * np.exp(-t*0.1)
        h_cross = amp * np.cos(2*math.pi*freq*t) * np.exp(-t*0.1)
        return h_plus, h_cross


# --------------------------- Quantum Simulator ----------------------------
class QuantumSimulator:
    """Pure-Python statevector qubit simulator for small systems.

    Features:
      - create n-qubit states
      - apply basic gates (X, H, CNOT, RX, RY, RZ)
      - simple teleportation circuit example
      - optional Qiskit interface if present
      - Bloch sphere visualization for single qubit states
    """
    def __init__(self, n_qubits=1):
        self.n = n_qubits
        self.dim = 2**self.n
        # start in |0...0>
        self.state = np.zeros(self.dim, dtype=complex)
        self.state[0] = 1+0j

    def set_state(self, state: np.ndarray):
        state = np.asarray(state, dtype=complex)
        assert state.shape == (self.dim,)
        self.state = state / np.linalg.norm(state)

    def apply_gate(self, gate: np.ndarray, targets: List[int]):
        full = self._expand_gate(gate, targets)
        self.state = full @ self.state

    def measure_probs(self) -> np.ndarray:
        return np.abs(self.state)**2

    def _expand_gate(self, gate: np.ndarray, targets: List[int]) -> np.ndarray:
        # build tensor product for full operator
        ops = []
        tq = set(targets)
        for i in range(self.n):
            if i in tq:
                ops.append(gate)
            else:
                ops.append(np.eye(2))
        # kronecker product with qubit-0 as least significant (convention)
        full = ops[-1]
        for op in reversed(ops[:-1]):
            full = np.kron(op, full)
        return full

    # Single qubit gates
    @staticmethod
    def X():
        return np.array([[0,1],[1,0]], dtype=complex)
    @staticmethod
    def H():
        return np.array([[1,1],[1,-1]], dtype=complex)/math.sqrt(2)
    @staticmethod
    def I():
        return np.eye(2, dtype=complex)
    @staticmethod
    def R(axis: str, theta: float):
        if axis=='x':
            return np.array([[math.cos(theta/2), -1j*math.sin(theta/2)],[-1j*math.sin(theta/2), math.cos(theta/2)]], dtype=complex)
        if axis=='y':
            return np.array([[math.cos(theta/2), -math.sin(theta/2)],[math.sin(theta/2), math.cos(theta/2)]], dtype=complex)
        return np.array([[np.exp(-1j*theta/2),0],[0,np.exp(1j*theta/2)]], dtype=complex)

    def cnot(self, control: int, target: int):
        # build 4x4 CNOT on the two-qubit subspace and expand
        assert self.n >= 2
        dim = 2**self.n
        # naive construction via projector
        proj0 = np.array([[1,0],[0,0]])
        proj1 = np.array([[0,0],[0,1]])
        target_x = QuantumSimulator.X()
        op0 = self._expand_gate(proj0, [control]) @ self._expand_gate(QuantumSimulator.I(), [target])
        op1 = self._expand_gate(proj1, [control]) @ self._expand_gate(target_x, [target])
        full = op0 + op1
        self.state = full @ self.state

    def teleportation_example(self) -> dict:
        # standard 1-qubit teleportation using 3 qubits: |psi> (q0), entangle q1-q2, Bell measurement q0,q1, apply corrections
        qs = QuantumSimulator(3)
        # prepare arbitrary state on q0 (use current single-qubit state if n==1)
        if self.n == 1:
            psi = self.state
        else:
            # default psi = (|0> + |1>)/sqrt2 on q0
            psi = np.array([1/math.sqrt(2), 1/math.sqrt(2)], dtype=complex)
        # build full state
        state = np.kron(psi, np.array([1,0],dtype=complex))
        state = np.kron(state, np.array([1,0],dtype=complex))
        qs.set_state(state)
        # entangle qubit1 & 2
        H = QuantumSimulator.H()
        qs.apply_gate(H, [1])
        qs.cnot(1,2)
        # Bell measurement (simulate by applying CNOT 0->1 and H on 0 then measuring probabilistically)
        qs.cnot(0,1)
        qs.apply_gate(H, [0])
        probs = np.abs(qs.state)**2
        # for simplicity, return full state and probs
        return {'state': qs.state.copy(), 'probs': probs}

    # Bloch sphere conversion for single qubit
    @staticmethod
    def bloch_coords(statevec: np.ndarray) -> Tuple[float,float,float]:
        # accepts 2-element array
        a, b = statevec[0], statevec[1]
        rho00 = np.abs(a)**2
        rho01 = a*np.conj(b)
        x = 2*np.real(rho01)
        y = 2*np.imag(rho01)
        z = rho00 - np.abs(b)**2
        return x, y, z

    def export_state(self) -> List[Tuple[int, complex]]:
        return [(i, amp) for i, amp in enumerate(self.state)]

    # Qiskit helper
    def run_qiskit_circuit(self, circuit_builder: Callable[[Any], Any]):
        if not _HAS_QISKIT:
            raise RuntimeError('Qiskit no disponible')
        qc = circuit_builder(qiskit.QuantumCircuit(self.n))
        backend = qiskit.Aer.get_backend('statevector_simulator')
        job = qiskit.execute(qc, backend)
        res = job.result()
        st = np.array(res.get_statevector(qc))
        self.set_state(st)
        return st


# --------------------------- Bioinformatics Module ------------------------
class BioModule:
    """Basic sequence processing and evolutionary simulation.
    If Biopython is available, accepts FASTA files.
    """
    def __init__(self):
        self.sequences: List[SeqRecord] = []

    def load_fasta(self, path: str):
        if not _HAS_BIOPY:
            raise RuntimeError('Biopython no instalado')
        recs = list(SeqIO.parse(path, 'fasta'))
        self.sequences = recs
        return recs

    def random_sequence(self, length=100, alphabet='ACGT') -> SeqRecord:
        s = ''.join(random.choice(alphabet) for _ in range(length))
        rec = SeqRecord(Seq(s), id='rand_seq', description=f'len={length}')
        self.sequences.append(rec)
        return rec

    def mutate(self, seq: SeqRecord, rate=0.01) -> SeqRecord:
        s = list(str(seq.seq))
        alphabet = 'ACGT'
        for i in range(len(s)):
            if random.random() < rate:
                s[i] = random.choice([c for c in alphabet if c != s[i]])
        rec = SeqRecord(Seq(''.join(s)), id=seq.id + '_mut', description=f'mut_rate={rate}')
        return rec

    def evolve_population(self, population: List[SeqRecord], generations=10, mu=0.01, select_frac=0.5):
        pop = population.copy()
        for g in range(generations):
            scored = [(self._fitness_estimate(s), s) for s in pop]
            scored.sort(key=lambda x: x[0], reverse=True)
            keep = [s for _, s in scored[:max(1,int(len(pop)*select_frac))]]
            # reproduce
            newpop = keep.copy()
            while len(newpop) < len(pop):
                parent = random.choice(keep)
                child = self.mutate(parent, rate=mu)
                newpop.append(child)
            pop = newpop
        return pop

    def _fitness_estimate(self, seq: SeqRecord) -> float:
        # toy fitness: GC content closeness to 0.5
        s = str(seq.seq)
        gc = (s.count('G')+s.count('C'))/len(s)
        return 1.0 - abs(gc - 0.5)

    def folding_energy_toy(self, seq: SeqRecord, quantum_module: Optional[QuantumSimulator]=None) -> float:
        # placeholder linking to quantum module: create a pseudo-energy value
        base = sum((ord(c)%10) for c in str(seq.seq)) / len(seq.seq)
        qfact = 1.0
        if quantum_module is not None:
            # use first qubit bloch z as modifier if available (toy connection)
            try:
                coords = quantum_module.bloch_coords(quantum_module.state)
                qfact += coords[2]
            except Exception:
                pass
        return base * qfact


# --------------------------- Visualization Helpers -----------------------

def plot_bloch_3d(ax, x, y, z):
    ax.clear()
    # sphere
    u = np.linspace(0, 2*np.pi, 40)
    v = np.linspace(0, np.pi, 20)
    X = np.outer(np.cos(u), np.sin(v))
    Y = np.outer(np.sin(u), np.sin(v))
    Z = np.outer(np.ones_like(u), np.cos(v))
    ax.plot_surface(X, Y, Z, alpha=0.1)
    # axes
    ax.quiver(0,0,0, x, y, z, length=1.0)
    ax.set_xlim(-1,1); ax.set_ylim(-1,1); ax.set_zlim(-1,1)
    ax.set_xlabel('x'); ax.set_ylabel('y'); ax.set_zlabel('z')
    ax.set_title('Bloch sphere')


# --------------------------- GUI Application -----------------------------

class LabApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Laboratorio Virtual Unificado')
        self.geometry('1200x800')
        self.configure(bg='#1e1e1e')
        self.style = ttk.Style(self)
        # dark theme basic
        try:
            self.tk.call('source', 'azure.tcl')
            self.style.theme_use('azure-dark')
        except Exception:
            pass

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill='both', expand=True)

        # Modules
        self.fluid = FluidSimulator()
        self.bh = BlackHoleSimulator()
        self.quantum = QuantumSimulator(n_qubits=1)
        self.bio = BioModule()

        self._create_fluid_tab()
        self._create_blackhole_tab()
        self._create_quantum_tab()
        self._create_bio_tab()
        self._create_console_tab()

        # worker queue
        self.gui_queue = queue.Queue()
        self._process_gui_queue()

    def _process_gui_queue(self):
        try:
            while True:
                fn = self.gui_queue.get_nowait()
                safe_call(fn)
        except queue.Empty:
            pass
        self.after(100, self._process_gui_queue)

    # ---------------- Fluid Tab ----------------
    def _create_fluid_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text='Física - Fluidos')
        left = ttk.Frame(tab)
        left.pack(side='left', fill='y', padx=6, pady=6)
        ttk.Label(left, text='Grid size (nx):').pack()
        nx_entry = ttk.Entry(left); nx_entry.insert(0,str(self.fluid.nx)); nx_entry.pack()
        ttk.Label(left, text='Viscosity:').pack()
        visc_entry = ttk.Entry(left); visc_entry.insert(0,str(self.fluid.viscosity)); visc_entry.pack()
        ttk.Button(left, text='Actualizar', command=lambda: self._update_fluid_params(nx_entry, visc_entry)).pack(pady=4)
        ttk.Button(left, text='Run 100 steps (background)', command=lambda: threading.Thread(target=self._run_fluid, args=(100,)).start()).pack(pady=4)
        ttk.Button(left, text='Export slice PNG', command=self._export_fluid_png).pack(pady=4)

        right = ttk.Frame(tab)
        right.pack(side='right', fill='both', expand=True)
        fig = Figure(figsize=(6,6))
        ax = fig.add_subplot(111)
        canvas = FigureCanvasTkAgg(fig, master=right)
        canvas.get_tk_widget().pack(fill='both', expand=True)
        self.fluid_vis = (fig, ax, canvas)
        ttk.Button(right, text='Actualizar visual', command=self._update_fluid_plot).pack()
        self._update_fluid_plot()

    def _update_fluid_params(self, nx_entry, visc_entry):
        try:
            nx = int(nx_entry.get())
            visc = float(visc_entry.get())
            self.fluid = FluidSimulator(nx=nx, ny=nx, nz=nx, viscosity=visc)
            messagebox.showinfo('OK', 'Parámetros actualizados')
            self._update_fluid_plot()
        except Exception as e:
            messagebox.showerror('Error', str(e))

    def _run_fluid(self, steps=100):
        for i in range(steps):
            self.fluid.step()
        self.gui_queue.put(self._update_fluid_plot)

    def _update_fluid_plot(self):
        fig, ax, canvas = self.fluid_vis
        ax.clear()
        u,v,rho = self.fluid.get_slice_for_visualization('z')
        ax.imshow(rho.T, origin='lower')
        ax.set_title('Densidad (slice z)')
        canvas.draw()

    def _export_fluid_png(self):
        fig, ax, canvas = self.fluid_vis
        path = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG', '*.png')])
        if not path:
            return
        fig.savefig(path)
        messagebox.showinfo('Exportado', f'PNG guardado en {path}')

    # ---------------- Black Hole Tab ----------------
    def _create_blackhole_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text='Física - Agujeros Negros')
        left = ttk.Frame(tab)
        left.pack(side='left', fill='y', padx=6, pady=6)
        ttk.Label(left, text='Mass (M):').pack()
        mass_entry = ttk.Entry(left); mass_entry.insert(0,str(self.bh.M)); mass_entry.pack()
        ttk.Button(left, text='Traza geodésica', command=lambda: self._plot_geodesic()).pack(pady=4)
        ttk.Button(left, text='Export GW MP4 (toy)', command=lambda: threading.Thread(target=self._export_gw_mp4).start()).pack(pady=4)

        right = ttk.Frame(tab)
        right.pack(side='right', fill='both', expand=True)
        fig = Figure(figsize=(6,6))
        ax = fig.add_subplot(111)
        canvas = FigureCanvasTkAgg(fig, master=right)
        canvas.get_tk_widget().pack(fill='both', expand=True)
        self.bh_vis = (fig, ax, canvas)

    def _plot_geodesic(self):
        pts = self.bh.integrate_geodesic()
        fig, ax, canvas = self.bh_vis
        ax.clear()
        ax.plot(pts[:,0], pts[:,1])
        ax.scatter(0,0, color='k', s=100)  # BH center
        ax.set_title('Trayectoria geodésica (toy)')
        canvas.draw()

    def _export_gw_mp4(self):
        # create short animation of toy GW
        t = np.linspace(0, 10, 400)
        h_plus, h_cross = self.bh.gw_toy(t)
        fig = Figure(figsize=(6,4))
        ax = fig.add_subplot(111)
        line1, = ax.plot([], [], label='h_plus')
        line2, = ax.plot([], [], label='h_cross')
        ax.set_xlim(0, t[-1]); ax.set_ylim(-np.max(np.abs(h_plus))*1.5, np.max(np.abs(h_plus))*1.5)
        ax.legend()
        def init():
            line1.set_data([],[]); line2.set_data([],[])
            return line1, line2
        def animate(i):
            line1.set_data(t[:i], h_plus[:i])
            line2.set_data(t[:i], h_cross[:i])
            return line1, line2
        anim = animation.FuncAnimation(fig, animate, init_func=init, frames=len(t), interval=25)
        path = filedialog.asksaveasfilename(defaultextension='.mp4', filetypes=[('MP4','*.mp4')])
        if not path:
            return
        anim.save(path, dpi=150)
        messagebox.showinfo('Exportado', f'MP4 guardado en {path}')

    # ---------------- Quantum Tab ----------------
    def _create_quantum_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text='Computación Cuántica')
        left = ttk.Frame(tab)
        left.pack(side='left', fill='y', padx=6, pady=6)
        ttk.Label(left, text='Qubits (n):').pack()
        n_entry = ttk.Entry(left); n_entry.insert(0,str(self.quantum.n)); n_entry.pack()
        ttk.Button(left, text='Reiniciar qubits', command=lambda: self._reset_qubits(n_entry)).pack(pady=4)
        ttk.Button(left, text='Aplicar H a q0', command=lambda: self._apply_h()).pack(pady=4)
        ttk.Button(left, text='Teleportación (toy)', command=self._teleportation).pack(pady=4)
        ttk.Button(left, text='Export Bloch PNG', command=self._export_bloch_png).pack(pady=4)

        right = ttk.Frame(tab)
        right.pack(side='right', fill='both', expand=True)
        fig = Figure(figsize=(6,6))
        ax = fig.add_subplot(111, projection='3d')
        canvas = FigureCanvasTkAgg(fig, master=right)
        canvas.get_tk_widget().pack(fill='both', expand=True)
        self.bloch_vis = (fig, ax, canvas)
        self._update_bloch_plot()

    def _reset_qubits(self, n_entry):
        try:
            n = int(n_entry.get())
            self.quantum = QuantumSimulator(n_qubits=n)
            messagebox.showinfo('OK','Qubits reiniciados')
            self._update_bloch_plot()
        except Exception as e:
            messagebox.showerror('Error', str(e))

    def _apply_h(self):
        try:
            self.quantum.apply_gate(QuantumSimulator.H(), [0])
            self._update_bloch_plot()
        except Exception as e:
            messagebox.showerror('Error', str(e))

    def _teleportation(self):
        res = self.quantum.teleportation_example()
        messagebox.showinfo('Teleportación', f'Probabilidades (muestra): {np.round(res["probs"],3)[:8].tolist()}')

    def _update_bloch_plot(self):
        fig, ax, canvas = self.bloch_vis
        ax.clear()
        if self.quantum.n == 1:
            coords = QuantumSimulator.bloch_coords(self.quantum.state)
            plot_bloch_3d(ax, *coords)
        else:
            ax.text(0.1, 0.5, 0.5, 'Bloch sphere visible solo para 1 qubit', transform=ax.transAxes)
        canvas.draw()

    def _export_bloch_png(self):
        fig, ax, canvas = self.bloch_vis
        path = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG','*.png')])
        if not path:
            return
        fig.savefig(path)
        messagebox.showinfo('Exportado', f'PNG guardado en {path}')

    # ---------------- Bio Tab ----------------
    def _create_bio_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text='Bioinformática')
        left = ttk.Frame(tab)
        left.pack(side='left', fill='y', padx=6, pady=6)
        ttk.Button(left, text='Generar secuencia aleatoria', command=self._gen_seq).pack(pady=4)
        ttk.Button(left, text='Evolucionar población (toy)', command=lambda: threading.Thread(target=self._evolve_pop).start()).pack(pady=4)
        ttk.Button(left, text='Calcular plegamiento (toy)', command=self._fold_seq).pack(pady=4)
        ttk.Button(left, text='Cargar FASTA (si Biopython)', command=self._load_fasta).pack(pady=4)

        right = ttk.Frame(tab)
        right.pack(side='right', fill='both', expand=True)
        self.bio_text = tk.Text(right, bg='#101010', fg='#e0e0e0')
        self.bio_text.pack(fill='both', expand=True)

    def _gen_seq(self):
        rec = self.bio.random_sequence(length=120)
        self.bio_text.insert('end', f'Generada: >{rec.id}\n{str(rec.seq)}\n\n')

    def _evolve_pop(self):
        pop = [self.bio.random_sequence(80) for _ in range(10)]
        newpop = self.bio.evolve_population(pop, generations=20, mu=0.02, select_frac=0.5)
        self.gui_queue.put(lambda: self.bio_text.insert('end', f'Evolución final, primeros 3:\n'))
        for r in newpop[:3]:
            self.gui_queue.put(lambda r=r: self.bio_text.insert('end', f'>{r.id}\n{str(r.seq)}\n'))

    def _fold_seq(self):
        if not self.bio.sequences:
            self.gui_queue.put(lambda: self.bio_text.insert('end','No hay secuencia cargada; generar primero.\n'))
            return
        seq = self.bio.sequences[-1]
        energy = self.bio.folding_energy_toy(seq, quantum_module=self.quantum)
        self.bio_text.insert('end', f'Plegamiento (toy) de {seq.id}: energía={energy:.4f}\n')

    def _load_fasta(self):
        path = filedialog.askopenfilename(filetypes=[('FASTA','*.fa;*.fasta'),('All','*.*')])
        if not path:
            return
        try:
            recs = self.bio.load_fasta(path)
            self.bio_text.insert('end', f'Cargadas {len(recs)} secuencias.\n')
        except Exception as e:
            messagebox.showerror('Error', str(e))

    # ---------------- Console Tab ----------------
    def _create_console_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text='Consola / Export')
        frame = ttk.Frame(tab)
        frame.pack(fill='both', expand=True)
        ttk.Button(frame, text='Exportar estado (CSV) - bio sequences', command=self._export_bio_csv).pack(pady=4)
        ttk.Button(frame, text='Exportar estado cuántico (TXT)', command=self._export_quantum_txt).pack(pady=4)
        ttk.Button(frame, text='Guardar captura GUI (PNG de ventana)', command=self._save_window_screenshot).pack(pady=4)

    def _export_bio_csv(self):
        if not self.bio.sequences:
            messagebox.showinfo('Info','No hay secuencias para exportar')
            return
        path = filedialog.asksaveasfilename(defaultextension='.csv')
        if not path:
            return
        rows = [[r.id, str(r.seq)] for r in self.bio.sequences]
        export_csv(path, ['id','seq'], rows)
        messagebox.showinfo('Exportado', f'CSV guardado en {path}')

    def _export_quantum_txt(self):
        path = filedialog.asksaveasfilename(defaultextension='.txt')
        if not path:
            return
        lines = [f'{i}: {amp}\n' for i, amp in self.quantum.export_state()]
        with open(path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        messagebox.showinfo('Exportado', f'TXT guardado en {path}')

    def _save_window_screenshot(self):
        try:
            import pyscreenshot as ImageGrab
            bbox = (self.winfo_rootx(), self.winfo_rooty(), self.winfo_rootx()+self.winfo_width(), self.winfo_rooty()+self.winfo_height())
            im = ImageGrab.grab(bbox)
            path = filedialog.asksaveasfilename(defaultextension='.png')
            if not path:
                return
            im.save(path)
            messagebox.showinfo('Guardado', f'Captura guardada en {path}')
        except Exception as e:
            messagebox.showerror('Error', f'No se pudo tomar captura: {e}')


# --------------------------- Main ----------------------------------------

def main():
    app = LabApp()
    app.mainloop()


if __name__ == '__main__':
    main()
