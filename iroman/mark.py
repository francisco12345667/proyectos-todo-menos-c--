"""
ironman_hud_ultra_final_improved.py
VERSIÓN MEJORADA — HUD Iron Man PRO (todo en 1 archivo)
Mejoras principales realizadas:
- Controles de dron más responsivos (teclas WASD + QE para altura). Soporte de pulsación continua mediante timestamps.
- Control por ratón: clic izquierdo para fijar objetivo manual y clic derecho para cancelar.
- Modo manual/autónomo: tecla SPACE alterna modo Manual/Autónomo. 'p' patrulla, 'f' seguir mano, 'r' regresar.
- Mejor manejo de teclas y throttling de CPU más robusto.
- Optimizaciones menores en partículas, dibujo y estructura.
- Mejor separación de lógica y rendering; mensajes del logger no bloqueantes.
- Limpieza general y comentarios en español.

Nota: conserva dependencias originales (OpenCV, MediaPipe). Para un control de teclado más avanzado usar pygame (opcional).
"""

import cv2
import mediapipe as mp
import numpy as np
import math, time, json, os, threading, queue, csv
from collections import deque, defaultdict

# -------------------- CONFIGURACIÓN --------------------
VIDEO_SOURCE = 0
BASE_CAM_W, BASE_CAM_H = 1280, 720
CANVAS_SCALE = 1.0   # reducir para mejorar rendimiento (0.75, 0.5)
TARGET_FPS = 30.0

HAND_CONF = 0.7
FACE_CONF = 0.7

MAX_PARTICLES = 900
PARTICLE_EMIT_RATE = 30

LOG_CSV = "ironman_events.csv"
STAT_JSON = "hud_stats.json"

MQTT_ENABLED = False
SERIAL_ENABLED = False

# Drone limits & physics
DRONE_SPEED_BASE = 0.06       # velocidad base (incrementada ligeramente)
DRONE_SPRING = 8.0
DRONE_DAMPING = 2.5

KEY_TIMEOUT = 0.18  # tiempo (s) tras el cual una tecla deja de considerarse "presionada" si no hay repetición

# -------------------- UTILIDADES --------------------
def now_s(): return time.strftime("%Y-%m-%d %H:%M:%S")
def clamp(x,a,b): return max(a,min(b,x))

# -------------------- TRANSPORT (MQTT / SERIAL) opcional --------------------
try:
    import paho.mqtt.client as mqtt
    MQTT_OK = True
except Exception:
    MQTT_OK = False

try:
    import serial
    SERIAL_OK = True
except Exception:
    SERIAL_OK = False

class NonBlockingTransport:
    def __init__(self, mqtt_enabled=MQTT_ENABLED, serial_enabled=SERIAL_ENABLED):
        self.queue = queue.Queue(maxsize=400)
        self.mqtt_enabled = mqtt_enabled and MQTT_OK
        self.serial_enabled = serial_enabled and SERIAL_OK
        self.mqtt_client = None
        self.serial_conn = None
        self.running = False
    def start(self, mqtt_broker="localhost", mqtt_port=1883, serial_port="/dev/ttyUSB0", baud=115200):
        self.running = True
        if self.mqtt_enabled:
            self.mqtt_client = mqtt.Client();
            try:
                self.mqtt_client.connect(mqtt_broker, mqtt_port, 60)
                self.mqtt_client.loop_start()
            except Exception as e:
                print("MQTT start failed:", e); self.mqtt_client=None
        if self.serial_enabled:
            try:
                self.serial_conn = serial.Serial(serial_port, baud, timeout=0.1)
            except Exception as e:
                print("Serial start failed:", e); self.serial_conn=None
        self.worker = threading.Thread(target=self._loop, daemon=True); self.worker.start()
    def _loop(self):
        while self.running:
            try:
                topic, payload = self.queue.get(timeout=0.1)
            except queue.Empty:
                continue
            if self.mqtt_client:
                try: self.mqtt_client.publish(topic, payload)
                except: pass
            if self.serial_conn:
                try: self.serial_conn.write((str(payload)+"\n").encode())
                except: pass
    def publish(self, topic, payload):
        try: self.queue.put_nowait((topic, payload))
        except queue.Full: pass
    def stop(self):
        self.running=False
        if self.mqtt_client:
            try: self.mqtt_client.loop_stop(); self.mqtt_client.disconnect()
            except: pass
        if self.serial_conn:
            try: self.serial_conn.close()
            except: pass

# -------------------- LOGGER --------------------
class Logger:
    def __init__(self, csvfile=LOG_CSV, jsonfile=STAT_JSON):
        self.csvfile = csvfile
        self.jsonfile = jsonfile
        self.stats = defaultdict(int)
        if not os.path.exists(self.csvfile):
            with open(self.csvfile,"w",newline="") as f:
                w = csv.writer(f); w.writerow(["ts","event","data"])
    def log(self, event, data=""):
        ts = now_s()
        try:
            with open(self.csvfile,"a",newline="") as f:
                w = csv.writer(f); w.writerow([ts,event,json.dumps(data)])
        except Exception:
            pass
        self.stats[event]+=1
    def save_stats(self):
        try:
            with open(self.jsonfile,"w") as f:
                json.dump({"ts":now_s(),"stats":self.stats}, f, indent=2)
        except Exception:
            pass

# -------------------- PARTICLE SYSTEM (numpy-backed) --------------------
class ParticleSystem:
    def __init__(self, capacity=MAX_PARTICLES):
        self.cap = capacity
        self.reset()
    def reset(self):
        self.alive = np.zeros(self.cap, dtype=bool)
        self.pos = np.zeros((self.cap,2), dtype=np.float32)
        self.vel = np.zeros((self.cap,2), dtype=np.float32)
        self.life = np.zeros(self.cap, dtype=np.float32)
        self.color = np.zeros((self.cap,3), dtype=np.uint8)
    def emit(self, origin, n=20, spread=0.2, speed=3.0, color=(200,100,255), life=1.0):
        idx = np.where(~self.alive)[0]
        if idx.size==0: return
        take = min(n, idx.size)
        chosen = idx[:take]
        self.alive[chosen]=True
        # jitter around origin
        self.pos[chosen,0] = origin[0] + (np.random.rand(take)-0.5)*spread*300
        self.pos[chosen,1] = origin[1] + (np.random.rand(take)-0.5)*spread*200
        angles = np.random.rand(take)*2*np.pi
        speeds = speed*(0.5+np.random.rand(take)*1.0)
        self.vel[chosen,0] = np.cos(angles)*speeds
        self.vel[chosen,1] = np.sin(angles)*speeds - np.random.rand(take)*0.5
        self.life[chosen] = life
        self.color[chosen,:]=color
    def update(self, dt):
        if dt<=0: return
        ids = np.where(self.alive)[0]
        if ids.size==0: return
        # scaled by 60 to keep similar visual speed independent of dt
        self.pos[ids] += self.vel[ids]*dt*60.0
        self.vel[ids,1] += 9.8*dt*0.05
        self.life[ids] -= dt
        dead = ids[self.life[ids] <= 0.0]
        if dead.size>0:
            self.alive[dead]=False
    def render(self, frame):
        ids = np.where(self.alive)[0]
        for i in ids:
            x,y = int(self.pos[i,0]), int(self.pos[i,1])
            if 0<=x<frame.shape[1] and 0<=y<frame.shape[0]:
                lr = clamp(self.life[i],0.0,1.0)
                c = tuple(int(v*lr) for v in self.color[i])
                cv2.circle(frame,(x,y), max(1,int(3*lr)), c, -1)

# -------------------- PERCEPTION (MediaPipe wrapper) --------------------
class Perception:
    def __init__(self):
        self.mp_h = mp.solutions.hands
        self.mp_f = mp.solutions.face_mesh
        self.draw = mp.solutions.drawing_utils
        self.hands = self.mp_h.Hands(max_num_hands=2, min_detection_confidence=HAND_CONF, min_tracking_confidence=HAND_CONF)
        self.face = self.mp_f.FaceMesh(max_num_faces=1, refine_landmarks=True, min_detection_confidence=FACE_CONF)
        self.g_hist = deque(maxlen=15)
        self.last_blink = time.time(); self.blinks = 0
    def process(self, rgb):
        hands_out=[]; face_out=None
        hr = self.hands.process(rgb)
        if hr.multi_hand_landmarks:
            for hl in hr.multi_hand_landmarks:
                g, pos3, orient = self.analyze_hand(hl)
                hands_out.append({"gesture":g,"pos3":pos3,"orient":orient,"landmarks":hl})
        fr = self.face.process(rgb)
        if fr.multi_face_landmarks:
            fl = fr.multi_face_landmarks[0]
            face_out = self.analyze_face(fl)
        return hands_out, face_out
    def analyze_hand(self, hl):
        tips=[4,8,12,16,20]
        folded=0
        for i in range(1,5):
            if hl.landmark[tips[i]].y > hl.landmark[tips[i]-2].y: folded+=1
        xs = np.array([lm.x for lm in hl.landmark]); ys = np.array([lm.y for lm in hl.landmark]); zs = np.array([lm.z for lm in hl.landmark])
        cx = float(xs.mean())*BASE_CAM_W; cy = float(ys.mean())*BASE_CAM_H; cz = float(zs.mean())*200.0
        wrist = hl.landmark[0]; mcp9 = hl.landmark[9]
        orient = np.array([mcp9.x - wrist.x, mcp9.y - wrist.y, mcp9.z - wrist.z])
        if folded==4: g="PUÑO"
        elif folded==0: g="PALMA"
        elif folded==3 and hl.landmark[8].y < hl.landmark[6].y: g="INDICE"
        elif folded==2: g="DOS"
        else: g="DESCONOCIDO"
        self.g_hist.append(g)
        return g, (cx,cy,cz), orient
    def analyze_face(self, fl):
        # blink detect approx
        l_top = fl.landmark[159]; l_bottom = fl.landmark[145]
        r_top = fl.landmark[386]; r_bottom = fl.landmark[374]
        left_h = abs(l_top.y - l_bottom.y); right_h = abs(r_top.y - r_bottom.y)
        blink_thresh = 0.012
        blinked = (left_h < blink_thresh) and (right_h < blink_thresh)
        if blinked and (time.time() - self.last_blink > 0.35): self.blinks+=1; self.last_blink=time.time()
        mouth_top = fl.landmark[13]; mouth_bottom = fl.landmark[14]
        mouth_h = mouth_bottom.y - mouth_top.y
        brow_avg = np.mean([fl.landmark[i].y for i in range(52,64)])
        mouth_avg = np.mean([fl.landmark[i].y for i in range(78,88)])
        emotion = "SONRISA" if (mouth_avg - brow_avg) > 0.08 else "NEUTRO"
        left_iris = np.mean([fl.landmark[i].x for i in [474,475,476,477]])
        right_iris = np.mean([fl.landmark[i].x for i in [469,470,471,472]])
        retina_sig = f"{left_iris:.3f}-{right_iris:.3f}"
        return {"blinked":blinked, "blinks":self.blinks, "emotion":emotion, "retina":retina_sig}

# -------------------- HUD & DRONE CONTROLLER --------------------
class HUD:
    def __init__(self, transport=None, logger=None):
        self.transport = transport
        self.logger = logger
        self.particles = ParticleSystem()
        self.iot = {"LUZ":False,"VENT":False,"PUERTA":False}
        self.modules = {"ESCUDO":False,"RAYO":False,"INFO":True}
        # drone state
        self.dpos = np.array([0.0,0.0,0.0], dtype=np.float32)
        self.dvel = np.array([0.0,0.0,0.0], dtype=np.float32)
        self.dtarget = np.array([0.0,0.0,0.0], dtype=np.float32)
        self.dsmooth = np.array([0.0,0.0,0.0], dtype=np.float32)
        self.autonomous_mode = None  # None, "patrol", "follow", "return"
        self.manual_mode = True
        self.patrol_theta = 0.0
        # stats
        self.stats = defaultdict(int)
        # calibration
        self.owner_retina = None; self.authenticated = False
        self.calibrated = False; self.calib_start = time.time()
        # visual tuning
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.last_toggle = 0.0
        # input state
        self.keys = {k:False for k in ['w','a','s','d','q','e']}
        self.key_ts = {k:0.0 for k in self.keys}
        # mouse manual target
        self.manual_target = None
        self.manual_target_on = False
    def apply_controls(self, gesture):
        # compute keyboard-based continuous control depending on timestamps
        speed = DRONE_SPEED_BASE
        # keys influence dtarget continuously while timestamp recent
        for k,v in list(self.keys.items()):
            if v and (time.time() - self.key_ts.get(k,0.0) < KEY_TIMEOUT + 0.02):
                if k=='w': self.dtarget[1]-=speed
                if k=='s': self.dtarget[1]+=speed
                if k=='a': self.dtarget[0]-=speed
                if k=='d': self.dtarget[0]+=speed
                if k=='q': self.dtarget[2]-=speed
                if k=='e': self.dtarget[2]+=speed
        # gestures coarse
        if gesture=="PALMA": self.dtarget[1] -= speed*0.9
        elif gesture=="PUÑO": self.dtarget[1] += speed*0.9
        elif gesture=="INDICE": self.dtarget[0] += speed*0.9
        elif gesture=="DOS": self.dtarget[0] -= speed*0.9
        # manual target by mouse overrides coarse positioning (smooth interpolation)
        if self.manual_target_on and self.manual_target is not None:
            # map pixel to -1..1 range
            mx,my,mz = self.manual_target
            tx = (mx - BASE_CAM_W/2)/(BASE_CAM_W/2)
            ty = (my - BASE_CAM_H/2)/(BASE_CAM_H/2)
            tz = clamp(mz/200.0, -1,1) if mz is not None else 0.0
            # steer target toward manual target (direct set gives snap; we interpolate instead)
            desired = np.array([clamp(tx, -1,1), clamp(-ty, -1,1), tz], dtype=np.float32)
            # blend with existing dtarget
            self.dtarget = self.dtarget*0.3 + desired*0.7
    def physics_step(self, dt):
        # spring-damper (improved stability)
        k = DRONE_SPRING; damping = DRONE_DAMPING
        force = (self.dtarget - self.dpos) * k
        self.dvel += force * dt
        self.dvel *= (1.0 - clamp(damping*dt, 0.0, 0.95))
        self.dpos += self.dvel * dt * 30.0
        self.dpos = np.clip(self.dpos, -1.0, 1.0)
        self.dsmooth += (self.dpos - self.dsmooth) * clamp(dt*8.0, 0.01, 1.0)
    def toggle_module(self, name):
        if time.time() - self.last_toggle < 0.25: return
        self.modules[name] = not self.modules[name]; self.last_toggle=time.time()
        self.logger and self.logger.log(f"module_{name}", {"state":self.modules[name]})
    def set_autonomous(self, mode):
        self.autonomous_mode = mode
        self.manual_mode = False
        self.logger and self.logger.log("autonomous_mode", mode)
    def set_manual(self):
        self.autonomous_mode = None
        self.manual_mode = True
        self.logger and self.logger.log("manual_mode", True)
    def autopilot_step(self, dt, hand_pos=None):
        if self.autonomous_mode=="patrol":
            self.patrol_theta += dt*0.8
            self.dtarget[0] = 0.6*math.cos(self.patrol_theta)
            self.dtarget[1] = 0.6*math.sin(self.patrol_theta)
            self.dtarget[2] = 0.2*math.sin(self.patrol_theta*0.5)
        elif self.autonomous_mode=="follow" and hand_pos is not None:
            hx,hy,hz = hand_pos
            tx = (hx - BASE_CAM_W/2)/(BASE_CAM_W/2)
            ty = (hy - BASE_CAM_H/2)/(BASE_CAM_H/2)
            self.dtarget[0] = clamp(tx*0.85, -1,1)
            self.dtarget[1] = clamp(-ty*0.85, -1,1)
            self.dtarget[2] = clamp((hz/200.0), -1,1)
        elif self.autonomous_mode=="return":
            self.dtarget = np.array([0.0,0.0,0.0], dtype=np.float32)
    # rendering helpers
    def project(self, point3, focal=800):
        x,y,z = point3
        denom = (z+focal) if (z+focal)!=0 else 1e-3
        px = int(x*focal/denom + (BASE_CAM_W*CANVAS_SCALE)/2)
        py = int(-y*focal/denom + (BASE_CAM_H*CANVAS_SCALE)/2)
        return px, py
    def draw_minimap(self, frame):
        h,w = frame.shape[:2]
        cx,cy,r = w-150, h-150, 80
        cv2.circle(frame,(cx,cy), r, (30,200,30), 2)
        dx = int(cx + self.dsmooth[0]*r)
        dy = int(cy + self.dsmooth[1]*r)
        cv2.circle(frame,(dx,dy),10,(0,0,255),-1)
        cv2.putText(frame, f"DRON Z:{self.dsmooth[2]:.2f}", (cx-r, cy+r+20), self.font, 0.6, (200,200,255),1)
    def draw_drone(self, frame):
        cx = int((BASE_CAM_W*CANVAS_SCALE)/2 + self.dsmooth[0]*(BASE_CAM_W*CANVAS_SCALE)/2)
        cy = int((BASE_CAM_H*CANVAS_SCALE)/2 - self.dsmooth[1]*(BASE_CAM_H*CANVAS_SCALE)/2)
        size = int(18 + self.dsmooth[2]*8)
        # shadow
        sh = (cx, cy + int(18+10*self.dsmooth[2]))
        cv2.ellipse(frame, sh, (int(size*1.5), int(size*0.6)), 0, 0, 360, (10,10,10), -1)
        pts = np.array([(cx-size,cy),(cx,cy-int(size*0.6)),(cx+size,cy),(cx,cy+int(size*0.6))], np.int32)
        cv2.fillPoly(frame, [pts], (90,90,210))
        cv2.circle(frame,(cx-size,cy),4,(200,200,200),-1)
        cv2.circle(frame,(cx+size,cy),4,(200,200,200),-1)
        # animated rotor rings
        t = time.time()
        for r in [size+8, size+12]:
            angles = np.linspace(0,2*math.pi,8)
            for a in angles:
                rx = int(cx + math.cos(a + t*8)*r*0.5)
                ry = int(cy + math.sin(a + t*8)*r*0.25)
                cv2.circle(frame,(rx,ry),2,(180,180,180),-1)
    def draw_hud(self, frame, gesture, face_info, hand_pos, fps):
        h,w = frame.shape[:2]
        # vignette
        overlay = frame.copy(); cv2.rectangle(overlay,(0,0),(w,h),(5,5,12),-1); cv2.addWeighted(overlay,0.05,frame,0.95,0,frame)
        # top-left stats
        cv2.putText(frame, f"FPS:{fps:.1f}", (20,26), self.font, 0.7, (180,255,180),2)
        mode_txt = "MANUAL" if self.manual_mode else (self.autonomous_mode or "AUTO")
        cv2.putText(frame, f"MODO:{mode_txt}", (20,56), self.font, 0.6, (200,220,255),2)
        cv2.putText(frame, f"GESTO:{gesture}", (20,86), self.font, 0.7, (160,220,255),2)
        if face_info:
            cv2.putText(frame, f"EMO:{face_info['emotion']}", (20,116), self.font, 0.6, (200,200,255),2)
            cv2.putText(frame, f"BLINKS:{face_info['blinks']}", (20,144), self.font, 0.6, (255,200,200),2)
        # battery/pulse bars
        bat = int(50 + (math.sin(time.time()*0.7)+1)/2*45)
        pul = int(60 + np.random.randn()*3)
        cv2.rectangle(frame,(20,h-82),(220,h-62),(40,40,40),-1); cv2.putText(frame,f"BATT {bat}%",(26,h-66),self.font,0.6,(220,220,220),1)
        cv2.rectangle(frame,(20,h-58),(220,h-38),(40,40,40),-1); cv2.putText(frame,f"PULSO {pul} bpm",(26,h-42),self.font,0.6,(220,220,220),1)
        # right modules
        basex = w-320
        for i,(m,s) in enumerate(self.modules.items()):
            x1,y1 = basex, 30+i*56; x2,y2 = basex+260, y1+44
            col = (20,220,80) if s else (40,40,60)
            cv2.rectangle(frame,(x1,y1),(x2,y2),col,-1)
            cv2.putText(frame,m,(x1+14,y1+30),self.font,0.8,(0,0,0),2)
        # IoT left
        for i,(k,v) in enumerate(self.iot.items()):
            cv2.putText(frame, f"{k}:{'ON' if v else 'OFF'}", (20, 180+i*28), self.font, 0.7, (0,255,0) if v else (180,180,180),2)
        # hand marker
        if hand_pos is not None:
            hx,hy,hz = int(hand_pos[0]), int(hand_pos[1]), hand_pos[2]
            cv2.circle(frame,(hx,hy),8,(255,200,60),-1)
            cv2.putText(frame, hand_pos and "PALMA" or "",(hx+12,hy-8),self.font,0.6,(200,200,255),1)
        # manual mouse target indicator
        if self.manual_target_on and self.manual_target is not None:
            mx,my,mz = self.manual_target
            cv2.circle(frame,(int(mx),int(my)),12,(0,255,255),2)
            cv2.putText(frame, "TARGET", (int(mx)+14,int(my)-8), self.font, 0.6, (220,220,220),1)
        # minimap
        self.draw_minimap(frame)
        # drone
        self.draw_drone(frame)

# -------------------- APLICACIÓN PRINCIPAL --------------------

def main():
    global BASE_CAM_W, BASE_CAM_H
    BASE_CAM_W = int(BASE_CAM_W * CANVAS_SCALE); BASE_CAM_H = int(BASE_CAM_H * CANVAS_SCALE)

    cap = cv2.VideoCapture(VIDEO_SOURCE, cv2.CAP_DSHOW if os.name=="nt" else 0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, BASE_CAM_W); cap.set(cv2.CAP_PROP_FRAME_HEIGHT, BASE_CAM_H)

    perception = Perception()
    transport = NonBlockingTransport(MQTT_ENABLED, SERIAL_ENABLED)
    if (MQTT_ENABLED or SERIAL_ENABLED): transport.start()
    logger = Logger()
    hud = HUD(transport, logger)

    # mouse callback para fijar objetivo manual
    def mouse_cb(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            hud.manual_target = (x, y, 0.0)
            hud.manual_target_on = True
            hud.logger and hud.logger.log('mouse_target_set', {'x':x,'y':y})
        elif event == cv2.EVENT_RBUTTONDOWN:
            hud.manual_target_on = False
            hud.manual_target = None
            hud.logger and hud.logger.log('mouse_target_cleared', {})
    win = "IRONMAN HUD ULTRA IMPROVED"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, mouse_cb)

    last_time = time.time(); fps = TARGET_FPS; frame_times = deque(maxlen=60)
    print("INICIANDO IRONMAN HUD - MEJORADO. ESC para salir. 1:ESCUDO 2:RAYO 3:INFO  p:patrol f:follow r:return  SPACE toggle Manual/Auto")

    # key state map: we'll update timestamps when a key event happens
    key_map = {ord('w'):'w', ord('a'):'a', ord('s'):'s', ord('d'):'d', ord('q'):'q', ord('e'):'e'}

    try:
        while True:
            t0 = time.time()
            ret, frame = cap.read()
            if not ret:
                print("No camera frame"); break
            frame = cv2.flip(frame,1)
            if CANVAS_SCALE != 1.0:
                frame = cv2.resize(frame, (BASE_CAM_W, BASE_CAM_H))
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            hands_info, face_info = perception.process(rgb)
            # primary hand selection
            gesture = "NINGUNO"; hand_pos=None
            if hands_info:
                primary = sorted(hands_info, key=lambda h: h["pos3"][2])[0]
                gesture = primary["gesture"]; hand_pos = primary["pos3"]

            # keyboard handling (non-blocking)
            key = cv2.waitKey(1) & 0xFF
            if key != 255:
                # escape
                if key == 27: break
                # toggles
                if key == ord('1'): hud.toggle_module("ESCUDO")
                if key == ord('2'): hud.toggle_module("RAYO")
                if key == ord('3'): hud.toggle_module("INFO")
                if key == ord('l'):
                    hud.iot["LUZ"] = not hud.iot["LUZ"]; transport and transport.publish("ironman/iot/luz", str(hud.iot["LUZ"])); logger.log("iot_luz", hud.iot["LUZ"])
                if key == ord('v'):
                    hud.iot["VENT"] = not hud.iot["VENT"]; transport and transport.publish("ironman/iot/vent", str(hud.iot["VENT"])); logger.log("iot_vent", hud.iot["VENT"])
                if key == ord('p'): hud.set_autonomous("patrol")
                if key == ord('f'): hud.set_autonomous("follow")
                if key == ord('r'): hud.set_autonomous("return")
                if key == ord(' '):
                    # toggle manual <-> autonomous off
                    if hud.manual_mode:
                        hud.set_manual() if hud.autonomous_mode is None else hud.set_autonomous(hud.autonomous_mode)
                        # if it was manual, switch to autonomous standby (no autopilot)
                        hud.manual_mode = False
                    else:
                        hud.set_manual()
                # update key timestamps for continuous movement
                if key in key_map:
                    k = key_map[key]
                    hud.keys[k] = True
                    hud.key_ts[k] = time.time()
            # clear keys that timed out
            nowt = time.time()
            for k in list(hud.keys.keys()):
                if hud.keys[k] and (nowt - hud.key_ts.get(k,0.0) > KEY_TIMEOUT):
                    hud.keys[k] = False

            # mode handling
            if hud.manual_mode:
                hud.apply_controls(gesture)
            else:
                # autonomous autopilot
                hud.autopilot_step(1.0/max(1.0,TARGET_FPS), hand_pos)

            # physics
            now = time.time(); dt = clamp(now - last_time, 1e-6, 1/15); last_time = now
            hud.physics_step(dt)

            # particle emissions based on modules
            if hud.modules["RAYO"] and hand_pos is not None:
                hud.particles.emit((hand_pos[0], hand_pos[1]), n=PARTICLE_EMIT_RATE, spread=0.18, speed=6.0, color=(80,160,255), life=0.8)
            if hud.modules["ESCUDO"] and hand_pos is not None:
                hud.particles.emit((hand_pos[0], hand_pos[1]), n=6, spread=0.06, speed=1.2, color=(30,255,150), life=1.2)
            hud.particles.update(dt)

            # HUD draw
            fps = 1.0 / max(1e-6, time.time() - t0)
            hud.draw_hud(frame, gesture, face_info, hand_pos, fps)
            # render particles and effects
            hud.particles.render(frame)

            # cinematic rays & shield overlays
            if hand_pos is not None:
                hx,hy,hz = int(hand_pos[0]), int(hand_pos[1]), hand_pos[2]
                if hud.modules["RAYO"]:
                    tt = time.time()
                    for i in range(5):
                        ang = (i-2)*0.2 + math.sin(tt*3+i)*0.08
                        ex = int(hx + math.cos(ang)*260); ey = int(hy + math.sin(ang)*260)
                        cv2.line(frame, (hx,hy), (ex,ey), (50,120,255), 2)
                        overlay = frame.copy(); cv2.line(overlay,(hx,hy),(ex,ey),(110,180,255),8); cv2.addWeighted(overlay,0.06,frame,0.94,0,frame)
                if hud.modules["ESCUDO"]:
                    t = time.time(); radius = int(60 + 12*math.sin(t*3))
                    for i in range(5):
                        overlay = frame.copy()
                        cv2.circle(overlay,(hx,hy), radius + i*6, (30,240-30*i,80+20*i), 2)
                        cv2.addWeighted(overlay, 0.04 + i*0.02, frame, 1-(0.04+i*0.02), 0, frame)
                    for a in range(0,360,20):
                        rad = math.radians(a + (time.time()*50)%360)
                        ex = int(hx + math.cos(rad)*radius); ey = int(hy + math.sin(rad)*radius)
                        cv2.line(frame,(hx,hy),(ex,ey),(80,250,160),1)

            # final drone draw (twice is fine, but we keep one)
            hud.draw_drone(frame)

            # show frame
            cv2.imshow(win, frame)

            # fps throttle
            elapsed = time.time() - t0
            to_sleep = max(0.0, (1.0/TARGET_FPS) - elapsed)
            if to_sleep > 0: time.sleep(min(to_sleep, 0.05))

            # periodic saves (every 30s) - guard to avoid repeated calls in same second
            if int(time.time()) % 30 == 0 and int(time.time()-dt) % 30 != 0:
                logger.save_stats()

    except KeyboardInterrupt:
        print("Interrumpido por teclado.")
    finally:
        logger.save_stats()
        transport.stop() if transport else None
        cap.release(); cv2.destroyAllWindows()
        print("Cerrando. Estadísticas guardadas en", STAT_JSON, LOG_CSV)

if __name__ == "__main__":
    main()
