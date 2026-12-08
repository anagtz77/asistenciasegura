#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <SPI.h>
#include <MFRC522.h>
#include <ArduinoJson.h>
#include "secretos.h"

// Pines del ESP32
#define SS_PIN 5
#define RST_PIN 22
#define LED_VERDE 25
#define LED_ROJO 26
#define BUZZER 27

// Lector RFID
MFRC522 lector(SS_PIN, RST_PIN);

// Tiempos
const unsigned long LATIDO_MS = 30000;
const unsigned long ANTIRREBOTE_MS = 3000;

unsigned long ultimoLatidoMs = 0;
unsigned long ultimoUidMs = 0;

String ultimoUid = "";

// --------------------------------------------------
// Señales del carril
// --------------------------------------------------

void senalVerdeCorta() {
  digitalWrite(LED_VERDE, HIGH);
  tone(BUZZER, 2000, 150);
  delay(200);
  digitalWrite(LED_VERDE, LOW);
}

void senalVerdeRepetida() {
  for (int i = 0; i < 2; i++) {
    digitalWrite(LED_VERDE, HIGH);
    delay(150);
    digitalWrite(LED_VERDE, LOW);
    delay(150);
  }
}

void senalRojaLarga() {
  digitalWrite(LED_ROJO, HIGH);
  tone(BUZZER, 500, 800);
  delay(850);
  digitalWrite(LED_ROJO, LOW);
}

void senalSinConexion() {
  for (int i = 0; i < 3; i++) {
    digitalWrite(LED_ROJO, HIGH);
    delay(200);
    digitalWrite(LED_ROJO, LOW);
    delay(200);
  }
}

// --------------------------------------------------
// Convertir UID a hexadecimal
// --------------------------------------------------

String uidEnHex() {
  String uid = "";

  for (byte i = 0; i < lector.uid.size; i++) {
    if (lector.uid.uidByte[i] < 0x10) {
      uid += "0";
    }

    uid += String(lector.uid.uidByte[i], HEX);
  }

  uid.toUpperCase();

  return uid;
}

// --------------------------------------------------
// Enviar solicitudes POST
// --------------------------------------------------

int enviarPost(String ruta, String cuerpo, String &respuesta) {

  String url = String(URL_API) + ruta;
  respuesta = "";

  for (int intento = 1; intento <= 3; intento++) {

    HTTPClient http;
    int codigo = -1;

    Serial.print("Intento ");
    Serial.print(intento);
    Serial.print(" de 3: ");
    Serial.println(url);

    if (url.startsWith("https://")) {

      WiFiClientSecure clienteSeguro;
      clienteSeguro.setInsecure();

      http.setTimeout(15000);

      if (http.begin(clienteSeguro, url)) {
        http.addHeader("Content-Type", "application/json");
        http.addHeader("X-Clave-Dispositivo", CLAVE_DISPOSITIVO);

        codigo = http.POST(cuerpo);
        respuesta = http.getString();

        http.end();
      }

    } else {

      WiFiClient cliente;

      http.setTimeout(15000);

      if (http.begin(cliente, url)) {
        http.addHeader("Content-Type", "application/json");
        http.addHeader("X-Clave-Dispositivo", CLAVE_DISPOSITIVO);

        codigo = http.POST(cuerpo);
        respuesta = http.getString();

        http.end();
      }
    }

    Serial.print("Código HTTP: ");
    Serial.println(codigo);

    if (codigo > 0) {
      Serial.println("Respuesta del servidor:");
      Serial.println(respuesta);
      return codigo;
    }

    Serial.println("No se recibió respuesta del servidor.");
    delay(1000);
  }

  return -1;
}

// --------------------------------------------------
// Enviar lectura de tarjeta
// --------------------------------------------------

void mandarLectura(String uid) {

  JsonDocument documento;

  documento["uid"] = uid;
  documento["carril"] = CARRIL;

  String cuerpo;
  serializeJson(documento, cuerpo);

  String respuesta;

  int codigo = enviarPost("/lecturas", cuerpo, respuesta);

  if (codigo == -1) {
    Serial.println("Error: sin conexión después de 3 intentos.");
    senalSinConexion();
    return;
  }

  JsonDocument resultado;
  DeserializationError error = deserializeJson(resultado, respuesta);

  if (codigo == 200 && !error) {

    String accion = resultado["accion"] | "";

    if (accion == "entrada" || accion == "salida") {
      Serial.println("Lectura aceptada.");
      senalVerdeCorta();

    } else if (accion == "repetida") {
      Serial.println("Lectura repetida.");
      senalVerdeRepetida();

    } else {
      Serial.println("Respuesta recibida del servidor.");
    }

  } else if (
    codigo == 401 ||
    codigo == 404 ||
    codigo == 409
  ) {

    Serial.println("Lectura rechazada.");
    senalRojaLarga();

  } else {

    Serial.println("Respuesta inesperada del servidor.");
    senalRojaLarga();
  }
}

// --------------------------------------------------
// Enviar latido cada 30 segundos
// --------------------------------------------------

void mandarLatido() {

  JsonDocument documento;

  documento["carril"] = CARRIL;

  String cuerpo;
  serializeJson(documento, cuerpo);

  String respuesta;

  int codigo = enviarPost("/latido", cuerpo, respuesta);

  if (codigo == 200) {
    Serial.println("Latido enviado. Carril en línea.");

  } else if (codigo == -1) {
    Serial.println("No se pudo enviar el latido.");
  }
}

// --------------------------------------------------
// Configuración inicial
// --------------------------------------------------

void setup() {

  Serial.begin(115200);

  pinMode(LED_VERDE, OUTPUT);
  pinMode(LED_ROJO, OUTPUT);
  pinMode(BUZZER, OUTPUT);

  digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_ROJO, LOW);

  SPI.begin();

  lector.PCD_Init();
  lector.PCD_DumpVersionToSerial();

  Serial.println();
  Serial.println("Conectando al WiFi...");

  WiFi.begin(WIFI_NOMBRE, WIFI_CONTRASENA);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi conectado.");
  Serial.print("Dirección IP: ");
  Serial.println(WiFi.localIP());

  senalVerdeCorta();

  Serial.println("LECTOR RFID LISTO.");
}

// --------------------------------------------------
// Programa principal
// --------------------------------------------------

void loop() {

  if (millis() - ultimoLatidoMs > LATIDO_MS) {
    mandarLatido();
    ultimoLatidoMs = millis();
  }

  if (
    !lector.PICC_IsNewCardPresent() ||
    !lector.PICC_ReadCardSerial()
  ) {
    delay(50);
    return;
  }

  String uid = uidEnHex();

  lector.PICC_HaltA();

  if (
    uid == ultimoUid &&
    millis() - ultimoUidMs < ANTIRREBOTE_MS
  ) {
    return;
  }

  ultimoUid = uid;
  ultimoUidMs = millis();

  Serial.print("Tarjeta detectada: ");
  Serial.println(uid);

  mandarLectura(uid);
}