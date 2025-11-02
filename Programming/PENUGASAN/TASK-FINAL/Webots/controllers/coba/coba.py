# from controller import Robot, Keyboard
# import math

# # --- INIT ROBOT ---
# robot = Robot()
# timestep = int(robot.getBasicTimeStep())
# keyboard = Keyboard()
# keyboard.enable(timestep)

# # --- MOTOR NAMES SESUAI DARWIN-OP ---
# motor_names = [
#     "Head", "Neck",
#     "ShoulderL", "ShoulderR",
#     "ArmUpperL", "ArmUpperR",
#     "ArmLowerL", "ArmLowerR",
#     "PelvYL", "PelvYR",        # Hip yaw (belok)
#     "PelvL", "PelvR",          # Hip roll (miring)
#     "LegUpperL", "LegUpperR",  # Hip pitch
#     "LegLowerL", "LegLowerR",  # Knee
#     "AnkleL", "AnkleR",        # Ankle pitch
#     "FootL", "FootR"           # Ankle roll
# ]

# motors = [robot.getDevice(name) for name in motor_names]
# for m in motors:
#     m.setVelocity(2.0)
#     m.setPosition(0.0)

# # --- STATE ---
# mode = "idle"
# step = 0

# def stand_pose():
#     """Pose berdiri stabil"""
#     positions = {
#         "PelvL": 0.0, "PelvR": 0.0,
#         "LegUpperL": -0.2, "LegUpperR": -0.2,
#         "LegLowerL": 0.4, "LegLowerR": 0.4,
#         "AnkleL": -0.2, "AnkleR": -0.2,
#         "FootL": 0.0, "FootR": 0.0
#     }
#     for k, v in positions.items():
#         motors[motor_names.index(k)].setPosition(v)

# def walk_in_place(t):
#     """Gerakan kaki naik-turun sinusoidal"""
#     amp = 0.4
#     motors[motor_names.index("LegUpperL")].setPosition(amp * math.sin(t))
#     motors[motor_names.index("LegUpperR")].setPosition(-amp * math.sin(t))
#     motors[motor_names.index("LegLowerL")].setPosition(-amp * math.sin(t))
#     motors[motor_names.index("LegLowerR")].setPosition(amp * math.sin(t))

# def walk_forward(t):
#     """Gerak maju sederhana"""
#     amp = 0.4
#     phase = math.pi / 2
#     motors[motor_names.index("LegUpperL")].setPosition(amp * math.sin(t))
#     motors[motor_names.index("LegUpperR")].setPosition(amp * math.sin(t + phase))
#     motors[motor_names.index("LegLowerL")].setPosition(-amp * math.sin(t))
#     motors[motor_names.index("LegLowerR")].setPosition(-amp * math.sin(t + phase))

# print("Controls: J=Stand, T=Walk in place, M=Forward, ESC=Stop")

# # --- MAIN LOOP ---
# while robot.step(timestep) != -1:
#     key = keyboard.getKey()

#     if key == ord('J'):
#         mode = "stand"
#         print("Pose berdiri")
#     elif key == ord('T'):
#         mode = "walk_place"
#         print("Jalan di tempat")
#     elif key == ord('M'):
#         mode = "walk_forward"
#         print("Maju")
#     elif key == 27:  # ESC
#         mode = "idle"
#         print("Stop")

#     t = step / 10.0
#     if mode == "stand":
#         stand_pose()
#     elif mode == "walk_place":
#         walk_in_place(t)
#     elif mode == "walk_forward":
#         walk_forward(t)
#     elif mode == "idle":
#         # posisi diam
#         pass

#     step += 1


from controller import Robot, Keyboard
import math
from enum import Enum
import json
import os

# === INISIALISASI ===
robot = Robot()
timestep = int(robot.getBasicTimeStep())
keyboard = Keyboard()
keyboard.enable(timestep)

# === KONFIGURASI GAIT ===
# WALK_STEP_INDEX = 0
# WALK_SEQUENCE_GROUPS = [
#     'berdiri-kaki_kanan-maju',
#     'berdiri-kaki_kiri-maju'
# ]

# === MODE & AKSI ===
class Mode(Enum):
    Single = 1
    Pair = 2

class Action(Enum):
    Increment = 1
    Decrement = 2

# === KEY MAPPING ===
KEY_MAP = {
    'W': ord('W'), 'S': ord('S'),
    'A': ord('A'), 'D': ord('D'),
    'Q': ord('Q'), 'E': ord('E'),
    'C': ord('C'), 'Z': ord('Z'),
    'J': ord('J'), 'G': ord('G')
}

# Debounce & interval
debounce = {k: False for k in KEY_MAP}
last_press = {k: 0.0 for k in KEY_MAP}
PRESS_INTERVAL = 0.15  # detik

INCREMENT = 0.05  # Dikecilin biar halus
selection = 0
current_mode = Mode.Single

# === DAFTAR MOTOR (SESUAI MODEL DARwIn-OP2 di Webots) ===
motor_names = [
    "Head", "Neck",
    "ShoulderL", "ShoulderR",
    "ArmUpperL", "ArmUpperR",
    "ArmLowerL", "ArmLowerR",
    "PelvYL", "PelvYR",        # Hip yaw (belok)
    "PelvL", "PelvR",          # Hip roll (miring)
    "LegUpperL", "LegUpperR",  # Hip pitch
    "LegLowerL", "LegLowerR",  # Knee
    "AnkleL", "AnkleR",        # Ankle pitch
    "FootL", "FootR"           # Ankle roll
]

# === DATA CONTAINER ===
motors = {}
pos_sensors = {}

# === FUNGSI INPUT ===
def get_pressed_keys():
    keys = set()
    key = keyboard.getKey()
    while key != -1:
        keys.add(key)
        key = keyboard.getKey()
    return keys

# === PRINT JOINT LIST ===
def print_joints():
    print(f"\nINCREMENT: {INCREMENT:.3f} | Mode: {current_mode.name} | Sel: {selection}")
    for i, name in enumerate(motor_names):
        if name not in pos_sensors:
            continue
        val = round(pos_sensors[name].getValue(), 3)
        marker = ""
        if i == selection and current_mode == Mode.Single:
            marker = " <== SELECTED"
        elif current_mode == Mode.Pair and i in [selection, selection + 1]:
            marker = " <== SELECTED"
        print(f"[{i:2d}] {name}: {val}{marker}")
    print(f"Press G to WALK, J to STAND")

# === SETUP MOTOR & SENSOR ===
def setup_motors():
    print("Setting up motors and sensors...")
    for name in motor_names:
        motor = robot.getDevice(name)
        if not motor:
            print(f"[WARN] Motor not found: {name}")
            continue
        motors[name] = motor
        motor.setVelocity(2.0)

        sensor = robot.getDevice(name + "S")
        if sensor:
            sensor.enable(timestep)
            pos_sensors[name] = sensor
            motor.setPosition(sensor.getValue())
        else:
            motor.setPosition(0.0)
    print(f"[OK] {len(motors)} motors initialized.")

# === ADJUST MOTOR (Single/Pair) ===
def adjust_motor(mode, action):
    if mode == Mode.Single:
        name = motor_names[selection]
        curr = pos_sensors[name].getValue()
        motors[name].setPosition(curr + INCREMENT if action == Action.Increment else curr - INCREMENT)
    else:  # Pair mode
        n1, n2 = motor_names[selection], motor_names[selection + 1]
        v1, v2 = pos_sensors[n1].getValue(), pos_sensors[n2].getValue()
        delta = INCREMENT if action == Action.Increment else -INCREMENT
        motors[n1].setPosition(v1 + delta)
        motors[n2].setPosition(v2 - delta)

# === LOAD & APPLY POSE DARI JSON ===
def apply_pose(file_path, group_name, pose_name, steps=60):
    if not os.path.exists(file_path):
        print(f"[ERROR] File not found: {file_path}")
        return

    with open(file_path, 'r') as f:
        data = json.load(f)

    group = next((g for g in data.get("pose_group", []) if g["nama"] == group_name), None)
    if not group:
        print(f"[ERROR] Group '{group_name}' not found.")
        return

    pose = next((p for p in group.get("pose", []) if p["nama"] == pose_name), None)
    if not pose:
        print(f"[ERROR] Pose '{pose_name}' not found.")
        return

    target = pose["posisi"]
    if len(target) != len(motor_names):
        print(f"[WARN] Pose length mismatch: {len(target)} vs {len(motor_names)}")
        return

    print(f"[INFO] Applying {pose_name}...")

    start = [pos_sensors.get(n, None).getValue() if pos_sensors.get(n) else 0.0 for n in motor_names]
    for step in range(steps):
        t = (step + 1) / steps
        for i, name in enumerate(motor_names):
            if name in motors:
                pos = start[i] + (target[i] - start[i]) * t
                motors[name].setPosition(pos)
        robot.step(timestep)


# def walk_forward(t):
#     """Gait maju stabil berbasis sinus sederhana"""
#     # amplitude dan frekuensi langkah
#     amp_hip = 0.3     # sudut pinggul (angkat kaki)
#     amp_knee = 0.6    # sudut lutut (tekuk)
#     amp_ankle = 0.3   # sudut pergelangan kaki (imbangi)
#     freq = 1.8        # frekuensi langkah (semakin tinggi = makin cepat)

#     # beda fase antara kaki kiri dan kanan (π artinya saling bergantian)
#     phase = math.pi

#     # kaki kiri
#     motors[motor_names.index("LegUpperL")].setPosition(-0.2 + amp_hip * math.sin(freq * t))
#     motors[motor_names.index("LegLowerL")].setPosition(0.4 + amp_knee * math.sin(freq * t))
#     motors[motor_names.index("AnkleL")].setPosition(-0.2 - amp_ankle * math.sin(freq * t))

#     # kaki kanan (fase berlawanan)
#     motors[motor_names.index("LegUpperR")].setPosition(-0.2 + amp_hip * math.sin(freq * t + phase))
#     motors[motor_names.index("LegLowerR")].setPosition(0.4 + amp_knee * math.sin(freq * t + phase))
#     motors[motor_names.index("AnkleR")].setPosition(-0.2 - amp_ankle * math.sin(freq * t + phase))

#     # pinggul (pelvis) sedikit goyang kiri-kanan untuk keseimbangan
#     motors[motor_names.index("PelvL")].setPosition(0.05 * math.sin(freq * t + math.pi / 2))
#     motors[motor_names.index("PelvR")].setPosition(-0.05 * math.sin(freq * t + math.pi / 2))

#     # roll kaki (foot roll) buat stabilisasi tambahan
#     motors[motor_names.index("FootL")].setPosition(0.03 * math.sin(freq * t))
#     motors[motor_names.index("FootR")].setPosition(-0.03 * math.sin(freq * t))


# # === EKSEKUSI SATU LANGKAH JALAN ===
# def execute_walk_step(file_path):
#     global WALK_STEP_INDEX
#     group = WALK_SEQUENCE_GROUPS[WALK_STEP_INDEX % 2]
#     print(f"\n[SOCCER STEP {WALK_STEP_INDEX}] {group}")

#     sub_poses = ["kaki_kanan-angkat", "kaki_kanan-maju", "kaki_kanan-turun"] if "kanan" in group else \
#                 ["kaki_kiri-angkat", "kaki_kiri-maju", "kaki_kiri-turun"]

#     for pose in sub_poses:
#         apply_pose(file_path, group, pose, steps=70)
#         for _ in range(10):  # jeda halus
#             robot.step(timestep)
#     WALK_STEP_INDEX += 1

# === INISIALISASI ===
setup_motors()

walk_step = 0
# === MAIN LOOP ===
def walk_forward(t):
    """Gerak maju sinusoidal sederhana"""
    amp_hip = 0.25     # sudut pinggul
    amp_knee = 0.45    # sudut lutut
    amp_ankle = 0.25   # pergelangan kaki
    freq = 1.8
    phase = math.pi

    # kaki kiri
    motors[motor_names.index("LegUpperL")].setPosition(-0.2 + amp_hip * math.sin(freq * t))
    motors[motor_names.index("LegLowerL")].setPosition(0.4 + amp_knee * math.sin(freq * t))
    motors[motor_names.index("AnkleL")].setPosition(-0.2 - amp_ankle * math.sin(freq * t))

    # kaki kanan
    motors[motor_names.index("LegUpperR")].setPosition(-0.2 + amp_hip * math.sin(freq * t + phase))
    motors[motor_names.index("LegLowerR")].setPosition(0.4 + amp_knee * math.sin(freq * t + phase))
    motors[motor_names.index("AnkleR")].setPosition(-0.2 - amp_ankle * math.sin(freq * t + phase))

    # pinggul dan roll kaki (keseimbangan)
    motors[motor_names.index("PelvL")].setPosition(0.05 * math.sin(freq * t + math.pi / 2))
    motors[motor_names.index("PelvR")].setPosition(-0.05 * math.sin(freq * t + math.pi / 2))
    motors[motor_names.index("FootL")].setPosition(0.03 * math.sin(freq * t))
    motors[motor_names.index("FootR")].setPosition(-0.03 * math.sin(freq * t))


# === INISIALISASI ===
setup_motors()
walk_step = 0
mode = "idle"  # Tambahkan state biar jelas

# === MAIN LOOP ===
while robot.step(timestep) != -1:
    keys = get_pressed_keys()
    now = robot.getTime()
    t = walk_step / 10.0  # nilai waktu sinusoidal

    # tampilkan posisi motor
    print_joints()

    # tombol J = berdiri
    if KEY_MAP['J'] in keys and not debounce['J']:
        debounce['J'] = True
        apply_pose("../../poses/berdiri.json", "berdiri", "berdiri", steps=100)
        mode = "idle"
    elif KEY_MAP['J'] not in keys:
        debounce['J'] = False

    # tombol G = jalan
    if KEY_MAP['G'] in keys:
        mode = "walk"
    else:
        if mode == "walk":
            mode = "idle"  # lepas G → berhenti

    # === Eksekusi Mode ===
    if mode == "walk":
        walk_forward(t)
        walk_step += 1  # selalu naik supaya sinus hidup
    elif mode == "idle":
        # posisi diam stabil
        motors[motor_names.index("LegUpperL")].setPosition(-0.2)
        motors[motor_names.index("LegUpperR")].setPosition(-0.2)
        motors[motor_names.index("LegLowerL")].setPosition(0.4)
        motors[motor_names.index("LegLowerR")].setPosition(0.4)
        motors[motor_names.index("AnkleL")].setPosition(-0.2)
        motors[motor_names.index("AnkleR")].setPosition(-0.2)

