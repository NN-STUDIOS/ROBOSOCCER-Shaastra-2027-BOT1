import network
import socket
import time
from machine import Pin, PWM

led = Pin("LED", Pin.OUT)
led.off()

# BTS-A (Left: GP2, GP3) | BTS-B (Right: GP4, GP5)
l_rpwm = PWM(Pin(2)); l_rpwm.freq(1000)
l_lpwm = PWM(Pin(3)); l_lpwm.freq(1000)
r_rpwm = PWM(Pin(4)); r_rpwm.freq(1000)
r_lpwm = PWM(Pin(5)); r_lpwm.freq(1000)

MAX_PWM = 64200   # ~98% full power equally for Forward & Reverse
RAMP_STEP = 50    # Punchy 20ms ramp (0 to 100% in 40ms - instant sprint, zero voltage dip)

target_l = 0
target_r = 0
curr_l = 0
curr_r = 0

def apply_motors(l_pct, r_pct):
    lv = int(MAX_PWM * min(100, abs(l_pct)) / 100)
    rv = int(MAX_PWM * min(100, abs(r_pct)) / 100)

    if l_pct > 0:
        l_rpwm.duty_u16(lv); l_lpwm.duty_u16(0)
    elif l_pct < 0:
        l_rpwm.duty_u16(0); l_lpwm.duty_u16(lv)
    else:
        l_rpwm.duty_u16(0); l_lpwm.duty_u16(0)

    if r_pct > 0:
        r_rpwm.duty_u16(rv); r_lpwm.duty_u16(0)
    elif r_pct < 0:
        r_rpwm.duty_u16(0); r_lpwm.duty_u16(rv)
    else:
        r_rpwm.duty_u16(0); r_lpwm.duty_u16(0)

apply_motors(0, 0)

# Wi-Fi Access Point on Channel 11 (minimizes arena interference)
ap = network.WLAN(network.AP_IF)
try:
    ap.config(essid="IITM_RoboBot_B", password="12345678", channel=11)
except Exception:
    ap.config(essid="IITM_RoboBot_B", password="12345678")

ap.active(True)
while not ap.active():
    time.sleep(0.1)

led.on()

# Non-blocking UDP socket on port 5005
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 5005))
sock.setblocking(False)

last_rx = time.ticks_ms()

while True:
    # 1. Drain all queued UDP packets so the bot ALWAYS acts on the newest command
    try:
        while True:
            data, _ = sock.recvfrom(32)
            parts = data.decode("utf-8", "ignore").strip().split(",")
            if len(parts) == 2:
                target_l = max(-100, min(100, int(parts[0])))
                target_r = max(-100, min(100, int(parts[1])))
                last_rx = time.ticks_ms()
    except OSError:
        pass
    except Exception:
        target_l = 0
        target_r = 0

    # 2. 300ms failsafe: stops immediately if joystick power drops or disconnects
    if (target_l != 0 or target_r != 0) and time.ticks_diff(time.ticks_ms(), last_rx) > 300:
        target_l = 0
        target_r = 0

    # 3. Fast, symmetrical ramping for instant sprint & reversal
    if curr_l != target_l or curr_r != target_r:
        if curr_l < target_l:
            curr_l = min(target_l, curr_l + RAMP_STEP)
        elif curr_l > target_l:
            curr_l = max(target_l, curr_l - RAMP_STEP)

        if curr_r < target_r:
            curr_r = min(target_r, curr_r + RAMP_STEP)
        elif curr_r > target_r:
            curr_r = max(target_r, curr_r - RAMP_STEP)

        apply_motors(curr_l, curr_r)

    time.sleep_ms(10)
