#include <ESP8266WiFi.h>
#include <WiFiUdp.h>

const char* ssid = "IITM_RoboBot_B";
const char* pass = "12345678";
IPAddress botIP(192, 168, 4, 1);
const unsigned int botPort = 5005;

WiFiUDP udp;

const int PIN_STEER = A0; // VRx (Analog Left / Center / Right)
const int PIN_FWD   = D1; // VRy (Forward sprint)
const int PIN_REV   = D2; // SW  (Push stick down for equal full-speed Reverse)

int centerX = 512;
bool invertY = false;
unsigned long lastSend = 0;

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, HIGH); // LED OFF initially

  pinMode(PIN_FWD, INPUT);
  pinMode(PIN_REV, INPUT_PULLUP);

  // Auto-calibrate resting X center & detect resting Y state at boot
  delay(250);
  long sumX = 0;
  int highCount = 0;
  for (int i = 0; i < 30; i++) {
    sumX += analogRead(PIN_STEER);
    if (digitalRead(PIN_FWD) == HIGH) highCount++;
    delay(5);
  }
  centerX = sumX / 30;
  // If VRy rests HIGH on your specific joystick module, invert it automatically
  invertY = (highCount > 15);

  WiFi.mode(WIFI_STA);
  WiFi.setSleepMode(WIFI_NONE_SLEEP); // Zero Wi-Fi power-save latency
  WiFi.setOutputPower(20.5);          // Maximum RF signal strength across arena
  WiFi.begin(ssid, pass);

  while (WiFi.status() != WL_CONNECTED) {
    digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
    delay(150);
  }
  digitalWrite(LED_BUILTIN, LOW); // Solid blue LED = Paired & ready
  udp.begin(5005);
}

void loop() {
  // 40 Hz update rate (every 25ms) - fast response without flooding UDP buffer
  if (millis() - lastSend < 25) return;
  lastSend = millis();

  // 1. Read & normalize steering (-100 Left to +100 Right)
  int rawX = analogRead(PIN_STEER);
  int diffX = rawX - centerX;
  int steer = 0;

  if (abs(diffX) > 65) { // Tight deadzone: zero resting drift, instant turn response
    if (diffX > 0) {
      steer = map(diffX, 65, max(100, 1023 - centerX), 25, 100);
    } else {
      steer = map(diffX, -max(100, centerX), -65, -100, -25);
    }
    steer = constrain(steer, -100, 100);
  }

  // 2. Read throttle: equal 100% power for both Forward and Reverse
  bool fwdPressed = invertY ? (digitalRead(PIN_FWD) == LOW) : (digitalRead(PIN_FWD) == HIGH);
  bool revPressed = (digitalRead(PIN_REV) == LOW);

  int throttle = 0;
  if (revPressed) {
    throttle = -100; // Full 100% Reverse power
  } else if (fwdPressed) {
    throttle = 100;  // Full 100% Forward power
  }

  // 3. High-agility arcade differential drive mixing
  int left = 0;
  int right = 0;

  if (throttle != 0 && steer == 0) {
    // Pure straight-line sprint (Forward or Reverse at equal 100% speed)
    left = throttle;
    right = throttle;
  } else if (throttle == 0 && steer != 0) {
    // Stationary zero-radius spin (fast 85% pivot to snap toward the ball)
    left = (int)(steer * 0.85);
    right = (int)(-steer * 0.85);
  } else if (throttle != 0 && steer != 0) {
    // High-speed carving turn: outer wheel stays at 100%, inner wheel scales down or counter-rotates
    int absSteer = abs(steer);
    int innerWheel = map(absSteer, 25, 100, (int)(throttle * 0.45), (int)(-throttle * 0.35));
    if (steer > 0) {
      left = throttle;
      right = innerWheel;
    } else {
      left = innerWheel;
      right = throttle;
    }
  }

  left = constrain(left, -100, 100);
  right = constrain(right, -100, 100);

  char packet[16];
  snprintf(packet, sizeof(packet), "%d,%d", left, right);

  udp.beginPacket(botIP, botPort);
  udp.write((uint8_t*)packet, strlen(packet));
  udp.endPacket();
}