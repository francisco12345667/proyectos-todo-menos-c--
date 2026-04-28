import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation

G = 1.0
dt = 0.05
paused = False

class Body:
    def __init__(self, mass, pos, vel, color):
        self.mass = mass
        self.pos = np.array(pos, dtype=float)
        self.vel = np.array(vel, dtype=float)
        self.color = color
        self.history = []

def compute_force(b1, b2):
    diff = b2.pos - b1.pos
    dist_sq = np.dot(diff, diff)
    dist = np.sqrt(dist_sq) + 1e-5
    force_mag = G * b1.mass * b2.mass / dist_sq
    force_vec = force_mag * diff / dist
    return force_vec

def update(bodies):
    global dt
    forces = [np.zeros(2) for _ in bodies]

    to_remove = set()
    for i, b1 in enumerate(bodies):
        for j, b2 in enumerate(bodies):
            if i >= j:
                continue
            diff = b2.pos - b1.pos
            dist = np.linalg.norm(diff)
            radius_sum = (b1.mass**(1/3)*0.6 + b2.mass**(1/3)*0.6)
            if dist < radius_sum:
                # Fusión
                if b1.mass >= b2.mass:
                    b1.vel = (b1.vel * b1.mass + b2.vel * b2.mass) / (b1.mass + b2.mass)
                    b1.mass += b2.mass
                    to_remove.add(j)
                else:
                    b2.vel = (b2.vel * b2.mass + b1.vel * b1.mass) / (b1.mass + b2.mass)
                    b2.mass += b1.mass
                    to_remove.add(i)
            else:
                f = compute_force(b1, b2)
                forces[i] += f
                forces[j] -= f

    bodies[:] = [b for i,b in enumerate(bodies) if i not in to_remove]

    for i, b in enumerate(bodies):
        acc = forces[i] / b.mass
        b.vel += acc * dt
        b.pos += b.vel * dt
        b.history.append(b.pos.copy())
        if len(b.history) > 200:
            b.history.pop(0)

def on_key(event):
    global paused, dt, bodies
    if event.key == ' ':
        paused = not paused
    elif event.key == 'r':
        bodies = [
            Body(1000, [0, 0], [0, 0], 'yellow'),
            Body(5, [10, 0], [0, 2.5], 'blue'),
            Body(3, [-15, 0], [0, -1.8], 'green'),
            Body(1, [5, -10], [-2, 1.6], 'red')
        ]
    elif event.key == '+':
        dt = min(dt * 1.2, 0.2)
    elif event.key == '-':
        dt = max(dt / 1.2, 0.001)

def animate(frame):
    if not paused:
        update(bodies)
    scatters.set_offsets([b.pos for b in bodies])
    sizes = [100*np.cbrt(b.mass) for b in bodies]
    scatters.set_sizes(sizes)
    colors = [b.color for b in bodies]
    scatters.set_color(colors)

    for i, line in enumerate(trails):
        if i < len(bodies):
            hist = np.array(bodies[i].history)
            line.set_data(hist[:,0], hist[:,1])
        else:
            line.set_data([], [])
    return scatters, *trails

# Setup inicial
bodies = [
    Body(1000, [0, 0], [0, 0], 'yellow'),
    Body(5, [10, 0], [0, 2.5], 'blue'),
    Body(3, [-15, 0], [0, -1.8], 'green'),
    Body(1, [5, -10], [-2, 1.6], 'red')
]

fig, ax = plt.subplots()
ax.set_aspect('equal')
ax.set_xlim(-30, 30)
ax.set_ylim(-30, 30)
ax.set_facecolor('black')
fig.canvas.mpl_connect('key_press_event', on_key)

scatters = ax.scatter([], [], s=[], c=[])
trails = [ax.plot([], [], '-', linewidth=1, alpha=0.7)[0] for _ in range(10)]

plt.title("Simulación gravitacional 2D\nEspacio: Pausa/Reanudar, r: Reiniciar, +/-: Velocidad")
ani = animation.FuncAnimation(fig, animate, interval=30, blit=True)

plt.show()
