# ROBOSOCCER-Shaastra-2027-BOT1

Low-latency MicroPython and ESP8266 C++ UDP control system for our **IIT Madras Shaastra 2027** 2v2 RoboSoccer bot. Built for high-speed ball dribbling, zero-radius pivot turns, and instant directional reversals using a custom wireless handheld analog joystick.

---

## System Architecture

- **Bot Controller:** Raspberry Pi Pico WH running a non-blocking MicroPython UDP server (`port 5005`) over a dedicated Channel 11 Wi-Fi Access Point (`IITM_RoboBot_B`).
- **Handheld Transmitter:** ESP8266 NodeMCU (`ESP-12E`) reading a KY-023 5-pin analog joystick with `WIFI_NONE_SLEEP` enabled for ultra-low latency (`40 Hz` packet rate).
- **Drive & Failsafe:** Symmetrical 98% max PWM output (`MAX_PWM = 64200`) across forward and reverse, differential arcade mixing for sharp turns, and an automatic `300 ms` connection-loss cutoff.

---

## Hardware Bill of Materials (BOM)

### Robot Chassis & Power
- Raspberry Pi Pico WH
- BTS7960 43A High-Power Motor Drivers (×2)
- 12V DC 500 RPM Gear Motors (×4)
- LM2596 DC-DC Buck Converter (stepped down to 5.0V)
- 12V Sealed Lead-Acid (SLA) Battery
- Switch
- Metal Chassis & Wheels
- Jumper Wires

### Handheld Joystick Controller
- ESP8266 NodeMCU (ESP-12E Module)
- KY-023 5-Pin Analog Joystick Module
- Micro-USB Data Cable (for laptop / 5V USB power / power bank)
- Female-to-Female Jumper Wires

---

## Pinout Reference

### Raspberry Pi Pico WH $\rightarrow$ Dual BTS7960 Motor Drivers
| Pico WH Pin | BTS7960 Pin | Function |
| :--- | :--- | :--- |
| `GP2` | BTS-A `RPWM` | Left side forward PWM |
| `GP3` | BTS-A `LPWM` | Left side reverse PWM |
| `GP4` | BTS-B `RPWM` | Right side forward PWM |
| `GP5` | BTS-B `LPWM` | Right side reverse PWM |
| `3V3(OUT)` | `R_EN` & `L_EN` (Both) | Driver hardware enable |
| `VSYS` / `GND` | LM2596 `5V` / `GND` | Regulated 5.0V logic power & common ground |

### KY-023 Joystick $\rightarrow$ ESP8266 NodeMCU
| Joystick Pin | NodeMCU Pin | Function |
| :--- | :--- | :--- |
| `GND` | `GND` | Common ground |
| `+5V` | `3V3` | Safe 3.3V analog reference |
| `VRx` | `A0` | Proportional Left / Right steering |
| `VRy` | `D1` | Full-speed Forward drive |
| `SW` | `D2` | Full-speed Reverse drive |

---

## Setup & Operation

1. **Flash the Robot (`Pico WH`):** Open `main.py` in Thonny and save it directly to the Raspberry Pi Pico WH flash storage.
2. **Flash the Controller (`ESP8266`):** Open the transmitter sketch in Arduino IDE, select **NodeMCU 1.0 (ESP-12E Module)**, and upload via USB.
3. **Match Startup:**
   - Power on the robot's 12V battery switch first (wait for the Pico WH onboard LED to turn solid green).
   - Power on the ESP8266 controller without touching the thumbstick for 0.5 seconds during auto-calibration (wait for the blue LED to turn solid blue).
