// firmware/esp32/lector_carril/lector_carril.ino — Equipo E1
// Lector de un carril: ESP32 + RC522. Lee la tarjeta, manda el UID a la API y avisa con LED y buzzer.
// Se programa en Arduino Cloud Editor. La red WiFi y la clave van en la pestaña Secret (arduino_secrets.h).

#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <SPI.h>
#include <MFRC522.h>
#include <ArduinoJson.h>
#include "arduino_secrets.h"   // SECRET_WIFI_NOMBRE, SECRET_WIFI_CONTRASENA, SECRET_CLAVE_DISPOSITIVO

// --------------------------------------------------
// Configuración del carril (no es secreta)
// --------------------------------------------------

// Pruebas en el salón: IP de la computadora que corre Flask (python run.py con host 0.0.0.0).
//   NO usar 127.0.0.1: en el ESP32 esa dirección es el propio ESP32.
// Demostración: "https://<nombre>.onrender.com/api"
const char* URL_API = "http://192.168.1.100:5000/api";
const int CARRIL = 1;

// Pines del ESP32
#define SS_PIN 5
#define RST_PIN 22
#define LED_VERDE 25
#define LED_ROJO 26
#define BUZZER 27

// Lector RFID
MFRC522 lector(SS_PIN, RST_PIN);

// Tiempos
const unsigned long LATIDO_MS = 30000;      // cada 30 s avisa que sigue encendido
const unsigned long ANTIRREBOTE_MS = 3000;  // el mismo UID antes de 3 s no se vuelve a mandar
const int INTENTOS = 3;                     // PI-17: Render tarda en despertar
const int ESPERA_LECTURA_MS = 15000;        // cada intento de lectura espera hasta 15 s
const int ESPERA_LATIDO_MS = 3000;          // el latido hace UN intento de 3 s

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
// WiFi: se conecta y, si se cae, se vuelve a conectar
// --------------------------------------------------

void conectarWiFi() {

  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  Serial.print("Conectando al WiFi ");
  Serial.println(SECRET_WIFI_NOMBRE);

  WiFi.begin(SECRET_WIFI_NOMBRE, SECRET_WIFI_CONTRASENA);

  // Espera hasta 20 s; el LED rojo parpadea mientras tanto
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) {
    digitalWrite(LED_ROJO, i % 2);
    delay(500);
  }
  digitalWrite(LED_ROJO, LOW);

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("WiFi conectado. Dirección IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("Sin WiFi; se reintenta en la siguiente lectura.");
  }
}

// --------------------------------------------------
// Convertir UID a hexadecimal (4 o 7 bytes, MAYÚSCULAS, sin separadores)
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
// Lecturas: 3 intentos de 15 s. Latido: 1 intento de 3 s.
// Devuelve el código HTTP, o -1 si no hubo respuesta.
// --------------------------------------------------

int enviarPost(String ruta, String cuerpo, String &respuesta, int intentos, int esperaMs) {

  String url = String(URL_API) + ruta;
  respuesta = "";

  for (int intento = 1; intento <= intentos; intento++) {

    conectarWiFi();

    int codigo = -1;

    if (WiFi.status() == WL_CONNECTED) {

      HTTPClient http;
      WiFiClientSecure clienteSeguro;
      WiFiClient cliente;
      bool listo;

      Serial.print("Intento ");
      Serial.print(intento);
      Serial.print(" de ");
      Serial.print(intentos);
      Serial.print(": ");
      Serial.println(url);

      if (url.startsWith("https://")) {
        clienteSeguro.setInsecure();   // demostración: no se valida el certificado de Render
        listo = http.begin(clienteSeguro, url);
      } else {
        listo = http.begin(cliente, url);
      }

      if (listo) {
        http.setTimeout(esperaMs);
        http.addHeader("Content-Type", "application/json");
        http.addHeader("X-Clave-Dispositivo", SECRET_CLAVE_DISPOSITIVO);

        codigo = http.POST(cuerpo);

        if (codigo > 0) {
          respuesta = http.getString();
        }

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

    if (intento < intentos) {
      delay(3000);
    }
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

  int codigo = enviarPost("/lecturas", cuerpo, respuesta, INTENTOS, ESPERA_LECTURA_MS);

  if (codigo == -1) {
    Serial.println("Error: sin conexión después de 3 intentos.");
    senalSinConexion();
    return;
  }

  if (codigo == 200) {

    JsonDocument resultado;
    deserializeJson(resultado, respuesta);

    String accion = resultado["accion"] | "";

    if (accion == "repetida") {
      Serial.println("Lectura repetida.");
      senalVerdeRepetida();
    } else {
      // entrada o salida: el 200 siempre es lectura aceptada
      Serial.println("Lectura aceptada.");
      senalVerdeCorta();
    }

  } else {
    // 404 no registrada, 409 sin clases o ya registrada, 401 clave mala, 400 datos mal
    Serial.println("Lectura rechazada.");
    senalRojaLarga();
  }
}

// --------------------------------------------------
// Enviar latido cada 30 segundos (un solo intento corto)
// --------------------------------------------------

void mandarLatido() {

  if (WiFi.status() != WL_CONNECTED) {
    // Sin WiFi no se espera aquí: así el carril sigue leyendo tarjetas
    WiFi.reconnect();
    return;
  }

  JsonDocument documento;

  documento["carril"] = CARRIL;

  String cuerpo;
  serializeJson(documento, cuerpo);

  String respuesta;

  int codigo = enviarPost("/latido", cuerpo, respuesta, 1, ESPERA_LATIDO_MS);

  if (codigo == 200) {
    Serial.println("Latido enviado. Carril en línea.");
  } else {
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
  lector.PCD_DumpVersionToSerial();   // si dice 0x00 o 0xFF, revisar los cables del RC522

  Serial.println();
  conectarWiFi();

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
