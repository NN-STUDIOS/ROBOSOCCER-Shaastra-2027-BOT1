import network
import uasyncio as asyncio
import time
from machine import Pin, PWM

led = Pin("LED", Pin.OUT)
led.off()

# BTS-A (Left: GP2, GP3) | BTS-B (Right: GP4, GP5)
l_rpwm = PWM(Pin(2)); l_rpwm.freq(1000)
l_lpwm = PWM(Pin(3)); l_lpwm.freq(1000)
r_rpwm = PWM(Pin(4)); r_rpwm.freq(1000)
r_lpwm = PWM(Pin(5)); r_lpwm.freq(1000)

MAX_PWM = 52000   # ~80% power (raise up to 62000 for 12V SLA match battery)
RAMP_STEP = 25    # Smooth acceleration step per 20ms (reaches full speed in ~80ms)

target_l = 0
target_r = 0
curr_l = 0
curr_r = 0
last_cmd_time = time.ticks_ms()
last_seq = 0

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

# Start Wi-Fi Access Point (Channel 11 to avoid interfering with teammate's bot)
ap = network.WLAN(network.AP_IF)
try:
    ap.config(essid="IITM_RoboBot_B", password="12345678", channel=11)
except Exception:
    ap.config(essid="IITM_RoboBot_B", password="12345678")

ap.active(True)
while not ap.active():
    time.sleep(0.1)

led.on()

# Ultra-compact dual-thumb controller (<1.8 KB for instant browser loading)
HTML = b"""<!DOCTYPE html><html><head>
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<style>
*{box-sizing:border-box;touch-action:none;user-select:none}
body{margin:0;background:#0f172a;color:#fff;font-family:sans-serif;display:flex;height:100vh;align-items:center;justify-content:space-between;padding:18px}
.col{display:flex;flex-direction:column;gap:14px}
.row{display:flex;gap:14px}
button{width:112px;height:112px;font-size:19px;font-weight:700;border-radius:16px;border:none;background:#2563eb;color:#fff}
button.on{background:#16a34a;transform:scale(.95)}
.mid{text-align:center;font-size:13px;color:#94a3b8}
</style></head><body>
<div class="col"><button id="F">FWD</button><button id="B">REV</button></div>
<div class="mid"><b>SHAASTRA 2v2</b><br>Dual-Thumb Drive</div>
<div class="col"><div class="row"><button id="L">LEFT</button><button id="R">RIGHT</button></div></div>
<script>
const s={F:0,B:0,L:0,R:0};let last="",seq=0;
function tx(force){
  let t=(s.F?100:0)-(s.B?100:0),r=(s.R?100:0)-(s.L?100:0),L=0,R=0;
  if(t&&!r){L=t;R=t}
  else if(!t&&r){L=Math.round(r*.65);R=Math.round(-r*.65)}
  else if(t&&r){if(r>0){L=t;R=Math.round(t*.38)}else{L=Math.round(t*.38);R=t}}
  let p=`l=${L}&r=${R}`;
  if(force||p!==last){last=p;seq++;fetch(`/m?s=${seq}&${p}`).catch(()=>{})}
}
["F","B","L","R"].forEach(k=>{
  let b=document.getElementById(k);
  let d=e=>{e.preventDefault();s[k]=1;b.classList.add("on");tx(0)};
  let u=e=>{e.preventDefault();s[k]=0;b.classList.remove("on");tx(0)};
  b.addEventListener("touchstart",d);b.addEventListener("touchend",u);b.addEventListener("touchcancel",u);
  b.addEventListener("mousedown",d);b.addEventListener("mouseup",u);
});
setInterval(()=>tx(1),140);
</script></body></html>"""

async def handle_client(reader, writer):
    global target_l, target_r, last_cmd_time, last_seq
    try:
        req_line = await asyncio.wait_for(reader.readline(), 1.0)
        if not req_line:
            await writer.aclose()
            return

        # Drain remaining HTTP headers cleanly
        while True:
            h = await asyncio.wait_for(reader.readline(), 0.5)
            if not h or h == b"\r\n":
                break

        req = req_line.decode("utf-8", "ignore")

        if "GET /m?" in req:
            q = req.split(" ")[1].split("?")[1]
            kv = dict(x.split("=") for x in q.split("&"))
            sn = int(kv["s"])
            if sn > last_seq:
                last_seq = sn
                target_l = int(kv["l"])
                target_r = int(kv["r"])
                last_cmd_time = time.ticks_ms()
            writer.write(b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n")
            await writer.drain()

        elif "GET / " in req:
            last_seq = 0
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: " + str(len(HTML)).encode() + b"\r\nConnection: close\r\n\r\n")
            await writer.drain()
            writer.write(HTML)
            await writer.drain()

        else:
            writer.write(b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n")
            await writer.drain()

    except Exception:
        pass
    finally:
        try:
            await writer.aclose()
        except Exception:
            pass

async def motor_loop():
    global target_l, target_r, curr_l, curr_r
    while True:
        # 350ms failsafe: stops motors immediately if Wi-Fi drops or browser closes
        if (target_l != 0 or target_r != 0) and time.ticks_diff(time.ticks_ms(), last_cmd_time) > 350:
            target_l = 0
            target_r = 0

        if curr_l != target_l or curr_r != target_r:
            if curr_l < target_l: curr_l = min(target_l, curr_l + RAMP_STEP)
            elif curr_l > target_l: curr_l = max(target_l, curr_l - RAMP_STEP)

            if curr_r < target_r: curr_r = min(target_r, curr_r + RAMP_STEP)
            elif curr_r > target_r: curr_r = max(target_r, curr_r - RAMP_STEP)

            apply_motors(curr_l, curr_r)

        await asyncio.sleep_ms(20)

async def main():
    asyncio.create_task(motor_loop())
    server = await asyncio.start_server(handle_client, "0.0.0.0", 80)
    while True:
        await asyncio.sleep(1)

try:
    asyncio.run(main())
finally:
    apply_motors(0, 0)
