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
WALK_STEP_INDEX = 0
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
# === APPLY POSE ===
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
        print(f"[ERROR] Pose '{pose_name}' not found in group '{group_name}'.")
        return

    target = pose["posisi"]
    if len(target) != len(motor_names):
        print(f"[WARN] Pose length mismatch: {len(target)} vs {len(motor_names)}")
        return

    print(f"[INFO] Applying pose '{pose_name}' from group '{group_name}'...")

    start = [pos_sensors.get(n, None).getValue() if pos_sensors.get(n) else 0.0 for n in motor_names]
    for step in range(steps):
        t = (step + 1) / steps
        for i, name in enumerate(motor_names):
            if name in motors:
                pos = start[i] + (target[i] - start[i]) * t
                motors[name].setPosition(pos)
        robot.step(timestep)


# === EKSEKUSI SATU LANGKAH JALAN ===
# === URUTAN GROUP UNTUK LANGKAH JALAN ===
WALK_SEQUENCE_GROUPS = [
    "maju-kaki_kanan-maju",
    "maju-kaki_kiri-maju"
]
WALK_STEP_INDEX = 0

# === EKSEKUSI SATU LANGKAH ===
def execute_walk_step(file_path):
    global WALK_STEP_INDEX, pose_index, walk_state, walk_done_steps, walk_target_steps, is_walking

    # Mulai langkah baru kalau belum ada state aktif
    if walk_state is None:
        walk_state = WALK_SEQUENCE_GROUPS[WALK_STEP_INDEX % 2]
        pose_index = 0
        print(f"\n[STEP {WALK_STEP_INDEX}] Starting group: {walk_state}")

    # Tentukan urutan pose
    if "kanan" in walk_state:
        sub_poses = ["miring-kiri", "kaki_kanan-angkat", "kaki_kanan-maju", "kaki_kanan-jatuh"]
    else:
        sub_poses = ["miring-kanan", "kaki_kiri-angkat", "kaki_kiri-maju", "kaki_kiri-jatuh"]

    # Jalankan satu pose per kali dipanggil
    current_pose = sub_poses[pose_index]
    apply_pose(file_path, walk_state, current_pose, steps=35)

    pose_index += 1
    if pose_index >= len(sub_poses):
        pose_index = 0
        walk_state = None
        WALK_STEP_INDEX += 1
        walk_done_steps += 1
        print(f"[INFO] Langkah selesai ({walk_done_steps}/{walk_target_steps})")

        # Berhenti kalau sudah capai target
        if walk_done_steps >= walk_target_steps:
            is_walking = False
            print("[INFO] Sudah selesai 2 langkah, berhenti otomatis.")



# === INISIALISASI ===
setup_motors()

is_walking = False
walk_state = None
pose_index = 0
walk_done_steps = 0
walk_target_steps = 0

# === MAIN LOOP ===
while robot.step(timestep) != -1:
    keys = get_pressed_keys()
    now = robot.getTime()

    print_joints()

    # --- MODE TOGGLE (C) ---
    if KEY_MAP['C'] in keys and not debounce['C']:
        debounce['C'] = True
        current_mode = Mode.Pair if current_mode == Mode.Single else Mode.Single
        if current_mode == Mode.Pair and selection < 2:
            selection = 2
    elif KEY_MAP['C'] not in keys:
        debounce['C'] = False

    # --- ZERO (Z) ---
    if KEY_MAP['Z'] in keys and not debounce['Z']:
        debounce['Z'] = True
        if current_mode == Mode.Single:
            motors[motor_names[selection]].setPosition(0.0)
        else:
            motors[motor_names[selection]].setPosition(0.0)
            motors[motor_names[selection + 1]].setPosition(0.0)
    elif KEY_MAP['Z'] not in keys:
        debounce['Z'] = False

    # --- SELEKSI (W/S) ---
    if KEY_MAP['W'] in keys and not debounce['W'] and now - last_press['W'] > PRESS_INTERVAL:
        last_press['W'] = now
        step = 1 if current_mode == Mode.Single else 2
        selection = (selection - step) % len(motor_names)
        if current_mode == Mode.Pair and selection < 2:
            selection = 2
    if KEY_MAP['S'] in keys and not debounce['S'] and now - last_press['S'] > PRESS_INTERVAL:
        last_press['S'] = now
        step = 1 if current_mode == Mode.Single else 2
        selection = (selection + step) % len(motor_names)
        if current_mode == Mode.Pair and selection >= len(motor_names) - 1:
            selection = len(motor_names) - 2

    # --- INCREMENT (Q/E) ---
    if KEY_MAP['Q'] in keys and now - last_press['Q'] > PRESS_INTERVAL:
        last_press['Q'] = now
        INCREMENT = max(0.001, INCREMENT - 0.01)
    if KEY_MAP['E'] in keys and now - last_press['E'] > PRESS_INTERVAL:
        last_press['E'] = now
        INCREMENT = min(0.5, INCREMENT + 0.01)

    # --- ADJUST (A/D) ---
    if KEY_MAP['A'] in keys and now - last_press['A'] > 0.05:
        last_press['A'] = now
        adjust_motor(current_mode, Action.Decrement)
    if KEY_MAP['D'] in keys and now - last_press['D'] > 0.05:
        last_press['D'] = now
        adjust_motor(current_mode, Action.Increment)

    # --- POSE: BERDIRI (J) ---
    if KEY_MAP['J'] in keys and not debounce['J']:
        debounce['J'] = True
        apply_pose("../../poses/berdiri.json", "berdiri", "berdiri", steps=20)
    elif KEY_MAP['J'] not in keys:
        debounce['J'] = False

    # --- JALAN (G) ---
    # === TOGGLE JALAN (G) ===
    if KEY_MAP['G'] in keys and not debounce['G']:
        debounce['G'] = True
        if not is_walking:
            is_walking = True
            walk_done_steps = 0
            walk_target_steps = 4   # <-- cuma 2 langkah
            print("[INFO] Mulai jalan 2 langkah...")
        else:
            is_walking = False
            print("[INFO] Dihentikan manual.")
    elif KEY_MAP['G'] not in keys:
        debounce['G'] = False

# === AUTO WALK LOOP ===
    if is_walking:
        execute_walk_step("../../poses/jalan-maju.json")


    # --- AUTO WALK LOOP ---
    if is_walking:
        execute_walk_step("../../poses/jalan-maju.json")
        for _ in range(20):
            robot.step(timestep)




# from controller import Robot
# import math
# from enum import Enum
# import json
# import os
# import sys
# import time

# # === IMPORT SERIAL ===
# try:
#     import serial
# except ImportError:
#     os.system(f"{sys.executable} -m pip install pyserial")
#     import serial

# # === INISIALISASI SERIAL ===
# SERIAL_PORT = "COM3"  # ganti sesuai port
# BAUD_RATE = 115200
# try:
#     ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.05)
#     time.sleep(2)
#     print(f"[OK] Serial connected at {SERIAL_PORT} ({BAUD_RATE} bps)")
# except Exception as e:
#     print(f"[ERROR] Gagal buka serial: {e}")
#     ser = None

# # === WEBOTS INIT ===
# robot = Robot()
# timestep = int(robot.getBasicTimeStep())

# # === ENUM MODE & AKSI ===
# class Mode(Enum):
#     Single = 1
#     Pair = 2

# class Action(Enum):
#     Increment = 1
#     Decrement = 2

# # === VARIABEL DASAR ===
# INCREMENT = 0.05
# selection = 0
# current_mode = Mode.Single

# motor_names = [
#     "Head", "Neck",
#     "ShoulderL", "ShoulderR",
#     "ArmUpperL", "ArmUpperR",
#     "ArmLowerL", "ArmLowerR",
#     "PelvYL", "PelvYR",
#     "PelvL", "PelvR",
#     "LegUpperL", "LegUpperR",
#     "LegLowerL", "LegLowerR",
#     "AnkleL", "AnkleR",
#     "FootL", "FootR"
# ]

# motors = {}
# pos_sensors = {}

# # === BACA INPUT DARI SERIAL ===
# def get_serial_input():
#     if ser and ser.in_waiting > 0:
#         try:
#             data = ser.read().decode("utf-8").strip().upper()
#             if data:
#                 return data
#         except Exception:
#             return None
#     return None

# # === PRINT JOINT ===
# def print_joints():
#     print(f"\nINCREMENT: {INCREMENT:.3f} | Mode: {current_mode.name} | Sel: {selection}")
#     for i, name in enumerate(motor_names):
#         if name not in pos_sensors:
#             continue
#         val = round(pos_sensors[name].getValue(), 3)
#         marker = ""
#         if i == selection and current_mode == Mode.Single:
#             marker = " <== SELECTED"
#         elif current_mode == Mode.Pair and i in [selection, selection + 1]:
#             marker = " <== SELECTED"
#         print(f"[{i:2d}] {name}: {val}{marker}")
#     print("Serial Commands: W/S select, A/D move, Q/E increment, C mode, Z zero, J stand, G walk forward, S walk backward")

# # === SETUP MOTOR ===
# def setup_motors():
#     print("Setting up motors...")
#     for name in motor_names:
#         motor = robot.getDevice(name)
#         if not motor:
#             print(f"[WARN] Motor not found: {name}")
#             continue
#         motors[name] = motor
#         motor.setVelocity(2.0)

#         sensor = robot.getDevice(name + "S")
#         if sensor:
#             sensor.enable(timestep)
#             pos_sensors[name] = sensor
#             motor.setPosition(sensor.getValue())
#         else:
#             motor.setPosition(0.0)
#     print(f"[OK] {len(motors)} motors initialized.")

# # === ADJUST MOTOR ===
# def adjust_motor(mode, action):
#     if mode == Mode.Single:
#         name = motor_names[selection]
#         curr = pos_sensors[name].getValue()
#         motors[name].setPosition(curr + INCREMENT if action == Action.Increment else curr - INCREMENT)
#     else:
#         n1, n2 = motor_names[selection], motor_names[selection + 1]
#         v1, v2 = pos_sensors[n1].getValue(), pos_sensors[n2].getValue()
#         delta = INCREMENT if action == Action.Increment else -INCREMENT
#         motors[n1].setPosition(v1 + delta)
#         motors[n2].setPosition(v2 - delta)

# # === APPLY POSE ===
# def apply_pose(file_path, group_name, pose_name, steps=50):
#     if not os.path.exists(file_path):
#         print(f"[ERROR] File not found: {file_path}")
#         return

#     with open(file_path, "r") as f:
#         data = json.load(f)

#     group = next((g for g in data.get("pose_group", []) if g["nama"] == group_name), None)
#     if not group:
#         print(f"[ERROR] Group '{group_name}' not found.")
#         return

#     pose = next((p for p in group.get("pose", []) if p["nama"] == pose_name), None)
#     if not pose:
#         print(f"[ERROR] Pose '{pose_name}' not found in group '{group_name}'.")
#         return

#     target = pose["posisi"]
#     start = [pos_sensors[n].getValue() for n in motor_names]
#     for step in range(steps):
#         t = (step + 1) / steps
#         for i, name in enumerate(motor_names):
#             if name in motors:
#                 pos = start[i] + (target[i] - start[i]) * t
#                 motors[name].setPosition(pos)
#         robot.step(timestep)

# # === WALK STEP ===
# WALK_SEQUENCE_GROUPS = ["kanan", "kiri"]  # cukup identifikasi untuk kanan/kiri
# WALK_STEP_INDEX = 0
# is_walking = False
# walk_state = None
# pose_index = 0
# walk_done_steps = 0
# walk_target_steps = 0
# walk_direction = "forward"

# def execute_walk_step(file_path):
#     global WALK_STEP_INDEX, pose_index, walk_state, walk_done_steps, walk_target_steps, is_walking

#     if walk_state is None:
#         walk_state = WALK_SEQUENCE_GROUPS[WALK_STEP_INDEX % 2]
#         pose_index = 0
#         print(f"\n[STEP {WALK_STEP_INDEX}] Starting {walk_state} step")

#     if walk_state == "kanan":
#         if walk_direction == "forward":
#             sub_poses = ["miring-kiri", "kaki_kanan-angkat", "kaki_kanan-maju", "kaki_kanan-jatuh"]
#         else:
#             sub_poses = ["miring-kiri", "kaki_kanan-angkat", "kaki_kanan-mundur", "kaki_kanan-jatuh"]
#         group_name = f"{'berdiri' if walk_direction=='forward' else 'mundur'}-kaki_kanan-{walk_direction}"
#     else:
#         if walk_direction == "forward":
#             sub_poses = ["miring-kanan", "kaki_kiri-angkat", "kaki_kiri-maju", "kaki_kiri-jatuh"]
#         else:
#             sub_poses = ["miring-kanan", "kaki_kiri-angkat", "kaki_kiri-mundur", "kaki_kiri-jatuh"]
#         group_name = f"{'berdiri' if walk_direction=='forward' else 'mundur'}-kaki_kiri-{walk_direction}"

#     current_pose = sub_poses[pose_index]
#     apply_pose(file_path, group_name, current_pose, steps=35)

#     pose_index += 1
#     if pose_index >= len(sub_poses):
#         pose_index = 0
#         walk_state = None
#         WALK_STEP_INDEX += 1
#         walk_done_steps += 1
#         print(f"[INFO] Step done ({walk_done_steps}/{walk_target_steps})")
#         if walk_done_steps >= walk_target_steps:
#             is_walking = False
#             print(f"[INFO] Done walking {walk_target_steps} steps {walk_direction}.")

# # === INISIALISASI ===
# setup_motors()

# # === MAIN LOOP ===
# while robot.step(timestep) != -1:
#     cmd = get_serial_input()
#     if not cmd:
#         continue

#     cmd = cmd.upper()
#     print_joints()

#     if cmd == 'C':
#         current_mode = Mode.Pair if current_mode == Mode.Single else Mode.Single
#         print(f"[MODE] Now {current_mode.name}")

#     elif cmd == 'Z':
#         if current_mode == Mode.Single:
#             motors[motor_names[selection]].setPosition(0.0)
#         else:
#             motors[motor_names[selection]].setPosition(0.0)
#             motors[motor_names[selection + 1]].setPosition(0.0)

#     elif cmd == 'W':
#         step = 1 if current_mode == Mode.Single else 2
#         selection = (selection - step) % len(motor_names)

#     elif cmd == 'A':
#         adjust_motor(current_mode, Action.Decrement)
#     elif cmd == 'D':
#         adjust_motor(current_mode, Action.Increment)
#     elif cmd == 'Q':
#         INCREMENT = max(0.001, INCREMENT - 0.01)
#     elif cmd == 'E':
#         INCREMENT = min(0.5, INCREMENT + 0.01)

#     elif cmd == 'J':
#         apply_pose("../../poses/berdiri.json", "berdiri", "berdiri", steps=20)

#     elif cmd == 'G':
#         if not is_walking:
#             is_walking = True
#             walk_done_steps = 0
#             walk_target_steps = 4
#             walk_direction = "forward"
#             print("[INFO] Start walking forward 2 steps...")
#         else:
#             is_walking = False
#             print("[INFO] Stop walking.")

#     elif cmd == 'S':
#         if not is_walking:
#             is_walking = True
#             walk_done_steps = 0
#             walk_target_steps = 4
#             walk_direction = "backward"
#             print("[INFO] Start walking backward 2 steps...")
#         else:
#             is_walking = False
#             print("[INFO] Stop walking.")

#     if is_walking:
#         if walk_direction == "forward":
#             execute_walk_step("../../poses/jalan-maju.json")
#         else:
#             execute_walk_step("../../poses/pose-jalan-mundur.json")
