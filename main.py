import network
import socket
import time
from machine import Pin, PWM

# Onboard LED indicates when the bot's Wi-Fi hotspot is active
led = Pin("LED", Pin.OUT)
led.off()

# Motor PWM setup (1 kHz)
# BTS-A (Left Side): GP2 = Forward (RPWM), GP3 = Reverse (LPWM)
# BTS-B (Right Side): GP4 = Forward (RPWM), GP5 = Reverse (LPWM)
l_rpwm = PWM(Pin(2)); l_rpwm.freq(1000)
l_lpwm = PWM(Pin(3)); l_lpwm.freq(1000)
r_rpwm = PWM(Pin(4)); r_rpwm.freq(1000)
r_lpwm = PWM(Pin(5)); r_lpwm.freq(1000)

# Speed setting (0 to 65535)
# 45000 (~68%) is safe for indoor testing & prevents 3S BMS over-current trips.
# Increase up to 60000 (~92%) when running on your 12V SLA match battery.
SPEED = 45000

def drive(l_fwd, l_rev, r_fwd, r_rev):
    l_rpwm.duty_u16(l_fwd)
    l_lpwm.duty_u16(l_rev)
    r_rpwm.duty_u16(r_fwd)
    r_lpwm.duty_u16(r_rev)

def stop():     drive(0, 0, 0, 0)
def forward():  drive(SPEED, 0, SPEED, 0)
def backward(): drive(0, SPEED, 0, SPEED)
def left():     drive(0, SPEED, SPEED, 0)
def right():    drive(SPEED, 0, 0, SPEED)

# Ensure motors are completely stopped at boot
stop()

# Start Wi-Fi Access Point (Bot 2 on Channel 11 to avoid interfering with Bot 1)
ap = network.WLAN(network.AP_IF)
try:
    ap.config(essid="IITM_RoboBot_B", password="12345678", channel=11)
except Exception:
    ap.config(essid="IITM_RoboBot_B", password="12345678")

ap.active(True)
while not ap.active():
    time.sleep(0.1)

led.on()  # Solid green LED = Ready to connect
print("Bot Ready! Connect to Wi-Fi 'IITM_RoboBot_B' and open http://" + ap.ifconfig()[0])

# Mobile-friendly touch controller webpage
html = """<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
  <style>
    body { background:#111; color:#fff; text-align:center; font-family:sans-serif; user-select:none; margin-top:30px; }
    .grid { display:grid; grid-template-columns:repeat(3, 95px); gap:12px; justify-content:center; margin-top:25px; }
    button { height:85px; font-size:20px; font-weight:bold; border-radius:14px; border:none; background:#2563eb; color:#fff; touch-action:manipulation; }
    button:active { background:#1d4ed8; transform:scale(0.96); }
    .stop { background:#dc2626; }
  </style>
</head>
<body>
  <h2>IITM Shaastra RoboSoccer</h2>
  <div class="grid">
    <div></div>
    <button ontouchstart="c('F')" ontouchend="c('S')" onmousedown="c('F')" onmouseup="c('S')">FWD</button>
    <div></div>
    <button ontouchstart="c('L')" ontouchend="c('S')" onmousedown="c('L')" onmouseup="c('S')">LEFT</button>
    <button class="stop" onclick="c('S')">STOP</button>
    <button ontouchstart="c('R')" ontouchend="c('S')" onmousedown="c('R')" onmouseup="c('S')">RIGHT</button>
    <div></div>
    <button ontouchstart="c('B')" ontouchend="c('S')" onmousedown="c('B')" onmouseup="c('S')">BACK</button>
    <div></div>
  </div>
  <script>
    function c(cmd) { fetch('/' + cmd).catch(() => {}); }
  </script>
</body>
</html>"""

# Start non-blocking HTTP server with auto-stop failsafe
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(('', 80))
s.listen(2)
s.settimeout(0.5)

last_cmd_time = time.ticks_ms()
moving = False

while True:
    try:
        conn, _ = s.accept()
        conn.settimeout(0.5)
        req = conn.recv(512).decode('utf-8', 'ignore')

        if "GET /F " in req:
            forward(); moving = True; last_cmd_time = time.ticks_ms()
        elif "GET /B " in req:
            backward(); moving = True; last_cmd_time = time.ticks_ms()
        elif "GET /L " in req:
            left(); moving = True; last_cmd_time = time.ticks_ms()
        elif "GET /R " in req:
            right(); moving = True; last_cmd_time = time.ticks_ms()
        elif "GET /S " in req:
            stop(); moving = False

        if "GET / " in req:
            conn.send("HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n")
            conn.send(html)
        else:
            conn.send("HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        conn.close()

    except OSError:
        # Failsafe: automatically cut motor power if Wi-Fi signal drops for > 1.5s while moving
        if moving and time.ticks_diff(time.ticks_ms(), last_cmd_time) > 1500:
            stop()
            moving = False
    except Exception:
        stop()
        moving = False