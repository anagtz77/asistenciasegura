// firmware/esp32/prueba_hardware/prueba_hardware.ino  —  Equipo E1
// Primera carga en el ESP32: prueba el armado SIN WiFi ni servidor.
//   1. Prende el LED verde, el LED rojo y suena el buzzer.
//   2. Muestra en el monitor serie la versión del RC522 (prueba los cables SPI).
//   3. Imprime el UID de cada tarjeta que se acerque. Anótenlos: E3 los da de alta.
//
// Biblioteca: MFRC522 (de GithubCommunity). Placa: "ESP32 Dev Module".
// Monitor serie a 115200 baudios.

#include <SPI.h>
#include <MFRC522.h>

const int PIN_SS = 5, PIN_RST = 22;
const int LED_VERDE = 25, LED_ROJO = 26, BUZZER = 27;

MFRC522 lector(PIN_SS, PIN_RST);

void setup() {
  Serial.begin(115200);
  delay(500);
  pinMode(LED_VERDE, OUTPUT); pinMode(LED_ROJO, OUTPUT); pinMode(BUZZER, OUTPUT);

  Serial.println();
  Serial.println("=== Prueba del carril (sin WiFi) ===");
  Serial.println("1) LED verde, LED rojo y buzzer");
  digitalWrite(LED_VERDE, HIGH); delay(500); digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_ROJO, HIGH);  delay(500); digitalWrite(LED_ROJO, LOW);
  digitalWrite(BUZZER, HIGH);    delay(200); digitalWrite(BUZZER, LOW);

  Serial.println("2) Lector RC522:");
  SPI.begin();                   // SCK 18, MISO 19, MOSI 23 (pines por omisión del ESP32)
  lector.PCD_Init();
  delay(50);
  lector.PCD_DumpVersionToSerial();   // 0x91 o 0x92 = original; 0x88, 0xB2 = clon (también sirve)

  byte version = lector.PCD_ReadRegister(MFRC522::VersionReg);
  if (version == 0x00 || version == 0xFF) {
    Serial.println("   NO responde: revisen SDA->5, SCK->18, MOSI->23, MISO->19, RST->22 y 3.3V.");
    digitalWrite(LED_ROJO, HIGH);      // rojo fijo = el lector no contesta
  } else {
    Serial.println("   OK, el lector responde.");
    Serial.println("3) Acerquen una tarjeta...");
  }
}

void loop() {
  if (!lector.PICC_IsNewCardPresent() || !lector.PICC_ReadCardSerial()) { delay(50); return; }

  String uid = "";
  for (byte i = 0; i < lector.uid.size; i++) {
    if (lector.uid.uidByte[i] < 0x10) uid += "0";
    uid += String(lector.uid.uidByte[i], HEX);
  }
  uid.toUpperCase();
  lector.PICC_HaltA();

  Serial.print("   UID: ");
  Serial.println(uid);
  digitalWrite(LED_VERDE, HIGH); digitalWrite(BUZZER, HIGH); delay(120);
  digitalWrite(BUZZER, LOW); delay(400); digitalWrite(LED_VERDE, LOW);
  delay(1000);                   // la misma tarjeta pegada no se imprime 20 veces
}
