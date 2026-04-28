import numpy as np
import matplotlib.pyplot as plt
from matplotlib import animation
from mpl_toolkits.mplot3d import Axes3D
import threading
import winsound

# =========================
# Parámetros del agujero negro
# =========================
M = 1.0           # Masa del agujero negro
G = 1.0
c = 1.0
dt = 0.01
num_particles = 20
num_steps = 1000

# =========================
# Inicializar partículas y fotones
# =========================
particles = []
for i in range(num_particles):
    r = np.random.uniform(3,8)
    theta = np.random.uniform(0,2*np.pi)
    phi = np.random.uniform(-0.2,0.2)
    x = r*np.cos(theta)*np.cos(phi)
    y = r*np.sin(theta)*np.cos(phi)
    z = r*np.sin(phi)
    v = np.sqrt(G*M/r)
    vx = -v*np.sin(theta)
    vy = v*np.cos(theta)
    vz = 0
    particles.append({'pos':np.array([x,y,z]), 'vel':np.array([vx,vy,vz])})

trajectories = [ [p['pos'].copy()] for p in particles ]

# =========================
# Funciones físicas
# =========================
def acceleration(pos):
    r = np.linalg.norm(pos)
    if r < 0.5: r = 0.5
    return -G*M*pos/(r**3)

def light_bending(pos, vel):
    r = np.linalg.norm(pos)
    bend_factor = 0.2*M/(r**2)
    vel_new = vel + bend_factor*np.cross(pos, vel)*dt
    return vel_new

# =========================
# Simulación
# =========================
for step in range(num_steps):
    for i, p in enumerate(particles):
        a = acceleration(p['pos'])
        p['vel'] += a*dt
        p['vel'] = light_bending(p['pos'], p['vel'])
        p['pos'] += p['vel']*dt
        trajectories[i].append(p['pos'].copy())

# =========================
# Sonido ambiental
# =========================
def play_blackhole_sound(duration=2000):
    freqs = np.linspace(400,50,10)
    for f in freqs:
        winsound.Beep(int(f), int(duration/10))

threading.Thread(target=play_blackhole_sound).start()

# =========================
# Configurar figura 3D
# =========================
fig = plt.figure(figsize=(10,7))
ax = fig.add_subplot(111, projection='3d')
ax.set_xlim(-15,15)
ax.set_ylim(-15,15)
ax.set_zlim(-7,7)
ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z')
ax.set_title('Simulador Profesional de Agujero Negro 3D')

# =========================
# Fondo estelar
# =========================
num_stars = 300
stars = np.random.uniform(-20,20,(num_stars,3))
ax.scatter(stars[:,0], stars[:,1], stars[:,2], color='white', s=1)

# =========================
# Horizonte de eventos
# =========================
u,v = np.mgrid[0:2*np.pi:50j, 0:np.pi:25j]
x_h = 2*np.cos(u)*np.sin(v)
y_h = 2*np.sin(u)*np.sin(v)
z_h = 2*np.cos(v)
ax.plot_surface(x_h, y_h, z_h, color='black', alpha=0.9)

# =========================
# Disco de acreción animado
# =========================
r_disk = np.linspace(2.2,10,50)
theta_disk = np.linspace(0,2*np.pi,50)
R,T = np.meshgrid(r_disk, theta_disk)
X_disk = R*np.cos(T)
Y_disk = R*np.sin(T)
Z_disk = 0.1*np.sin(R*10)
ax.plot_surface(X_disk,Y_disk,Z_disk, color='orange', alpha=0.4)

# =========================
# Líneas de partículas/fotones
# =========================
lines = [ax.plot([],[],[], lw=1)[0] for _ in range(num_particles)]

def init():
    for line in lines:
        line.set_data([], [])
        line.set_3d_properties([])
    return lines

def update(num):
    # Distorsión del fondo estelar (lente gravitacional simple)
    stars_distorted = stars.copy()
    for i in range(num_stars):
        r = np.linalg.norm(stars[i])
        if r < 15:
            stars_distorted[i] = stars[i]/(r/15)
    ax.cla()
    ax.set_xlim(-15,15); ax.set_ylim(-15,15); ax.set_zlim(-7,7)
    ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z')
    ax.set_title('Simulador Profesional de Agujero Negro 3D')
    ax.scatter(stars_distorted[:,0], stars_distorted[:,1], stars_distorted[:,2], color='white', s=1)
    ax.plot_surface(x_h, y_h, z_h, color='black', alpha=0.9)
    ax.plot_surface(X_disk,Y_disk,Z_disk*np.sin(num/10), color='orange', alpha=0.4) # animar disco
    for i, line in enumerate(lines):
        data = np.array(trajectories[i][:num])
        line.set_data(data[:,0], data[:,1])
        line.set_3d_properties(data[:,2])
        line.set_color(plt.cm.viridis(i/num_particles))
    ax.view_init(elev=30, azim=(num/10)%360)  # rotación cámara
    return lines

ani = animation.FuncAnimation(fig, update, frames=num_steps, init_func=init, interval=20, blit=False)
plt.show()
