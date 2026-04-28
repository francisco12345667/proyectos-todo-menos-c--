
from direct.showbase.ShowBase import ShowBase
from panda3d.core import Point3, AmbientLight, TextureStage, CardMaker
from panda3d.core import LVector3, TransparencyAttrib
from direct.interval.LerpInterval import LerpPosInterval, LerpHprInterval, LerpColorInterval
from direct.gui.DirectGui import DirectLabel, DirectButton, DirectSlider
from direct.task import Task
from direct.interval.IntervalGlobal import Sequence, Wait
import threading, time, random, json, os
from datetime import datetime

# ========================= CONFIG =========================
CONFIG = {
    'quality_defect_rate': 0.08,
    'base_speed': 1.0,
    'log_file': 'factory_3d_final.log',
    'db_file': 'factory_3d_final_db.json',
    'max_cars_parallel': 5,
    'station_positions': [0, 10, 20, 30],
    'conveyor_speed': 1.0
}

# ========================= LOG =========================
def log(msg):
    with open(CONFIG['log_file'], 'a', encoding='utf-8') as f:
        f.write(f'[{datetime.now()}] {msg}\n')

# ========================= BASE DE DATOS =========================
def load_db():
    if not os.path.exists(CONFIG['db_file']):
        with open(CONFIG['db_file'], 'w') as f:
            json.dump({'cars': []}, f)
    with open(CONFIG['db_file'], 'r') as f:
        return json.load(f)

def save_db(db):
    with open(CONFIG['db_file'], 'w') as f:
        json.dump(db, f, indent=4)

# ========================= CLASES MODELOS =========================
class Car3D:
    def __init__(self, cid, model):
        self.id = cid
        self.parts = {'chassis': False, 'engine': False, 'paint': False, 'wheels': False}
        self.defect = False
        self.model = model

class Robot3D:
    def __init__(self, name, model, efficiency=1.0):
        self.name = name
        self.model = model
        self.efficiency = efficiency

    def operate(self, seconds, speed):
        time.sleep((seconds/self.efficiency)/speed)

class Sensor3D:
    @staticmethod
    def detect_defect():
        return random.random() < CONFIG['quality_defect_rate']

class Station3D:
    def __init__(self, name, robot, process_time, part_key, pos_x):
        self.name = name
        self.robot = robot
        self.process_time = process_time
        self.part_key = part_key
        self.pos_x = pos_x

    def process(self, car, speed):
        log(f'Auto {car.id} entrando a estación {self.name}')
        if self.robot.model:
            arm_seq = Sequence(
                self.robot.model.hprInterval(0.5, (45,0,0)),
                Wait(self.process_time/speed),
                self.robot.model.hprInterval(0.5, (0,0,0))
            )
            arm_seq.start()
        self.robot.operate(self.process_time, speed)
        car.parts[self.part_key] = True
        log(f'Auto {car.id} completó {self.name}')

# ========================= PRODUCCIÓN =========================
class ProductionLine3D:
    def __init__(self, ui_callback, render):
        self.running = False
        self.speed = CONFIG['base_speed']
        self.ui = ui_callback
        self.total_ok = 0
        self.total_defect = 0
        self.car_id = 1
        self.db = load_db()
        self.render = render
        self.cars = []

        # Robots y estaciones
        self.robots = {
            'Chasis': Robot3D('RB-Chasis', None, 1.0),
            'Motor': Robot3D('RB-Motor', None, 1.2),
            'Pintura': Robot3D('RB-Paint', None, 0.9),
            'Ruedas': Robot3D('RB-Wheels', None, 1.1)
        }
        self.stations = [
            Station3D('Chasis', self.robots['Chasis'], 2.0, 'chassis', CONFIG['station_positions'][0]),
            Station3D('Motor', self.robots['Motor'], 2.5, 'engine', CONFIG['station_positions'][1]),
            Station3D('Pintura', self.robots['Pintura'], 3.0, 'paint', CONFIG['station_positions'][2]),
            Station3D('Ruedas', self.robots['Ruedas'], 1.5, 'wheels', CONFIG['station_positions'][3])
        ]

        # Banda transportadora animada
        self.conveyor_geom = None
        self.tex_offset = 0

    def start(self):
        self.running = True
        threading.Thread(target=self.run, daemon=True).start()

    def stop(self):
        self.running = False

    def run(self):
        active_cars = []
        while self.running:
            if len(active_cars) < CONFIG['max_cars_parallel']:
                car_model = self.render.loader.loadModel('models/box')
                car_model.reparentTo(self.render.render)
                car_model.setScale(1,2,0.5)
                car_model.setPos(-10, len(active_cars)*3, 0)
                car = Car3D(self.car_id, car_model)
                self.cars.append(car)
                active_cars.append(car)
                self.ui('new_car', car)
                log(f'Auto {car.id} iniciado')

                threading.Thread(target=self.process_car, args=(car, active_cars), daemon=True).start()
                self.car_id += 1
            time.sleep(0.5/self.speed)

    def process_car(self, car, active_cars):
        for station in self.stations:
            if not self.running:
                return
            self.ui('station', station.name)
            move_interval = LerpPosInterval(
                car.model, duration=station.process_time/self.speed,
                pos=Point3(station.pos_x, car.model.getY(), 0), startPos=car.model.getPos()
            )
            move_interval.start()
            station.process(car, self.speed)

        if Sensor3D.detect_defect():
            car.defect = True
            blink = Sequence(
                LerpColorInterval(car.model,0.2,(1,0,0,1)),
                LerpColorInterval(car.model,0.2,(0.5,0,0,1)),
                LerpColorInterval(car.model,0.2,(1,0,0,1))
            )
            blink.loop()
            self.total_defect += 1
            log(f'Auto {car.id} DEFECTUOSO')
        else:
            car.model.setColor(0,1,0,1)
            self.total_ok += 1
            log(f'Auto {car.id} OK')

        self.db['cars'].append({
            'id': car.id,'parts': car.parts,'defect': car.defect,'timestamp': str(datetime.now())
        })
        save_db(self.db)
        self.ui('stats', None)
        active_cars.remove(car)

# ========================= INTERFAZ / SCADA =========================
class Factory3D(ShowBase):
    def __init__(self):
        super().__init__()
        self.disableMouse()
        self.setBackgroundColor(0.1,0.1,0.1)

        ambient = AmbientLight('ambient')
        ambient.setColor((0.7,0.7,0.7,1))
        self.render.setLight(self.render.attachNewNode(ambient))

        self.camera.setPos(0,-40,25)
        self.camera.lookAt(0,0,0)

        # Dashboard
        self.status_label = DirectLabel(text='Idle', scale=0.07, pos=(-1.2,0,0.9))
        self.ok_label = DirectLabel(text='OK: 0', scale=0.07, pos=(-1.2,0,0.8))
        self.def_label = DirectLabel(text='DEF: 0', scale=0.07, pos=(-1.2,0,0.7))
        DirectButton(text='▶ Iniciar Planta', scale=0.07, pos=(-1.2,0,0.6), command=self.start_line)
        DirectButton(text='⏸ Detener Planta', scale=0.07, pos=(-1.2,0,0.5), command=self.stop_line)
        self.speed_slider = DirectSlider(range=(0.5,3.0), value=1.0, scale=0.3, pos=(-0.5,0,0.4), command=self.set_speed)

        self.line = ProductionLine3D(self.update_ui, self)

        # Banda transportadora animada como cubo
        cm = CardMaker('conveyor_card')
        cm.setFrame(-7.5,7.5,-1,1)
        conveyor_geom = self.render.attachNewNode(cm.generate())
        conveyor_geom.reparentTo(self.render)
        conveyor_geom.setPos(15,0,0)
        conveyor_geom.setScale(1,1,0.2)
        conveyor_geom.setColor(0.3,0.3,0.3,1)
        self.line.conveyor_geom = conveyor_geom
        self.line.tex_offset = 0

        # Tareas Panda3D
        self.taskMgr.add(self.follow_car_task, 'FollowCarTask')
        self.taskMgr.add(self.animate_conveyor_task, 'ConveyorTask')

    def set_speed(self):
        self.line.speed = self.speed_slider['value']

    def start_line(self):
        if not self.line.running:
            self.line.start()

    def stop_line(self):
        self.line.stop()

    def update_ui(self, event, data):
        if event=='new_car': self.status_label['text'] = f'Nuevo auto #{data.id}'
        elif event=='station': self.status_label['text'] = f'Estación: {data}'
        elif event=='stats':
            self.ok_label['text'] = f'OK: {self.line.total_ok}'
            self.def_label['text'] = f'DEF: {self.line.total_defect}'

    def follow_car_task(self, task):
        active_cars = [c for c in self.line.cars if not c.parts['wheels']]
        if active_cars:
            car = active_cars[0]
            pos = car.model.getPos()
            self.camera.setPos(pos.getX(), pos.getY()-25, 20)
            self.camera.lookAt(car.model)
        return Task.cont

    def animate_conveyor_task(self, task):
        if self.line.conveyor_geom:
            self.line.tex_offset -= 0.05 * self.line.speed
            self.line.conveyor_geom.setTexOffset(TextureStage.getDefault(), 0, self.line.tex_offset)
        return Task.cont

# ========================= MAIN =========================
if __name__=='__main__':
    log('PLANTA INDUSTRIAL 3D – VERSIÓN FINAL CON BANDA ANIMADA INICIADA')
    app = Factory3D()
    app.run()