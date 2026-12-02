#include <WiFiS3.h>
#include <WiFiSSLClient.h>
#include <Arduino_LED_Matrix.h>
#include "arduino_secrets.h"
#include "tablero_config.h"

ArduinoLEDMatrix matriz;
String ultimaPartida = "";
unsigned long ambosDesde = 0, ultimaConsulta = 0;
bool altaSolicitada = false;
bool reinicioPendiente = true;

void mostrarDigito(int numero) {
  const uint8_t digitos[10][5] = {
    {7,5,5,5,7}, {2,6,2,2,7}, {7,1,7,4,7}, {7,1,7,1,7}, {5,5,7,1,1},
    {7,4,7,1,7}, {7,4,7,5,7}, {7,1,1,1,1}, {7,5,7,5,7}, {7,5,7,1,7}
  };
  uint8_t imagen[8][12] = {};
  for (int y=0; y<5; y++) for (int x=0; x<3; x++)
    imagen[y+1][x+4] = (digitos[numero][y] >> (2-x)) & 1;
  matriz.renderBitmap(imagen, 8, 12);
}

// Solo se conecta como cliente TLS: no hay WiFiServer ni puerto HTTP en la tarjeta.
bool pedir(const char *metodo, const char *ruta, const String &cuerpo, String &respuesta) {
  WiFiSSLClient cliente;
  cliente.setCACert(CERTIFICADO_PC);
  cliente.setConnectionTimeout(4000);
  cliente.setTimeout(2000);
  if (!cliente.connect(SERVIDOR_HOST, SERVIDOR_PUERTO)) { cliente.stop(); reinicioPendiente=true; return false; }
  cliente.print(metodo); cliente.print(" "); cliente.print(ruta); cliente.println(" HTTP/1.1");
  cliente.print("Host: "); cliente.print(SERVIDOR_HOST); cliente.print(":"); cliente.println(SERVIDOR_PUERTO);
  cliente.print("X-Tablero: "); cliente.println(TOKEN_TABLERO);
  cliente.println("Content-Type: application/json");
  cliente.println("Connection: close");
  cliente.print("Content-Length: "); cliente.println(cuerpo.length());
  cliente.println(); cliente.print(cuerpo);
  unsigned long inicio = millis();
  while (!cliente.available() && cliente.connected() && millis()-inicio < 5000UL) delay(1);
  String estado = cliente.readStringUntil('\n');
  if (!estado.startsWith("HTTP/1.1 200 ")) { cliente.stop(); reinicioPendiente=true; return false; }
  bool fin = false;
  int total = 0;
  while (cliente.connected() && millis()-inicio < 5000UL && total < 4096) {
    String linea = cliente.readStringUntil('\n');
    total += linea.length();
    if (linea == "\r" || linea.length() == 0) { fin = true; break; }
  }
  respuesta = "";
  while (fin && millis()-inicio < 5000UL && respuesta.length() < 1024 && (cliente.connected() || cliente.available())) {
    while (cliente.available() && respuesta.length() < 1024) respuesta += (char)cliente.read();
    delay(1);
  }
  cliente.stop(); respuesta.trim();
  bool valida = fin && respuesta.length() > 0 && respuesta.length() < 1024;
  if (!valida) reinicioPendiente=true;
  return valida;
}

bool evento(const String &id, int ronda, int secuencia, const char *tipo, long t1=-1, long t2=-1, int falsa=0) {
  String datos = "{\"partida\":\"" + id + "\",\"ronda\":" + String(ronda) + ",\"secuencia\":" + String(secuencia);
  datos += ",\"tipo\":\"" + String(tipo) + "\",\"tiempo1\":" + (t1<0 ? String("null") : String(t1));
  datos += ",\"tiempo2\":" + (t2<0 ? String("null") : String(t2)) + ",\"falsa_salida\":" + String(falsa) + "}";
  String respuesta;
  bool aceptado = pedir("POST", "/tablero/evento", datos, respuesta) && respuesta.indexOf("\"aceptado\":true") >= 0;
  // Un evento descartado puede ser de un duelo cancelado. Abortar ese juego
  // no debe invalidar una sesión nueva que ya haya preparado otro duelo.
  return aceptado;
}

int botones() {
  return (digitalRead(BOTON_1)==LOW ? 1 : 0) | (digitalRead(BOTON_2)==LOW ? 2 : 0);
}

void jugar(const String &id) {
  int secuencia = 0;
  for (int ronda=1; ronda<=3; ronda++) {
    String comando;
    if (!pedir("GET", "/tablero/comando", "", comando) || comando != id) return;
    digitalWrite(LED_BUILTIN, LOW);
    if (!evento(id, ronda, ++secuencia, "preparada")) return;
    mostrarDigito(ronda);
    unsigned long inicio = millis();
    unsigned long espera = random(1500,3500);  // Solo temporización del juego, no genera credenciales.
    int falsa = 0;
    // Ninguna llamada de red durante la espera aleatoria o la medición.
    while (millis()-inicio < espera) {
      falsa = botones();
      if (falsa) break;
      delayMicroseconds(100);
    }
    long t1 = -1, t2 = -1;
    if (!falsa) {
      digitalWrite(LED_BUILTIN, HIGH);
      unsigned long senal = micros();
      while ((micros()-senal) < 10000000UL && (t1<0 || t2<0)) {
        int pulsados = botones();
        long tiempo = max(1UL, (micros()-senal)/1000UL);
        if ((pulsados & 1) && t1<0) t1 = tiempo;
        if ((pulsados & 2) && t2<0) t2 = tiempo;
        delayMicroseconds(100);
      }
    }
    digitalWrite(LED_BUILTIN, LOW);
    if (!evento(id, ronda, ++secuencia, "cierre", t1, t2, falsa)) return;
    delay(1000);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(BOTON_1, INPUT_PULLUP); pinMode(BOTON_2, INPUT_PULLUP);
  pinMode(LED_BUILTIN, OUTPUT); digitalWrite(LED_BUILTIN, LOW);
  matriz.begin();
  randomSeed(analogRead(A0) ^ micros());
  while (WiFi.begin(SECRET_SSID, SECRET_PASS) != WL_CONNECTED) delay(2000);
  Serial.println("Tablero listo. Mantén ambos botones durante 2 segundos para abrir el alta.");
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    reinicioPendiente=true;
    digitalWrite(LED_BUILTIN, LOW);
    WiFi.begin(SECRET_SSID, SECRET_PASS); delay(2000); return;
  }
  if (reinicioPendiente) {
    String respuesta;
    if (!pedir("POST", "/tablero/reiniciar", "", respuesta)) { delay(1000); return; }
    reinicioPendiente=false;
  }
  if (botones() == 3) {
    if (!ambosDesde) ambosDesde = millis();
    if (!altaSolicitada && millis()-ambosDesde >= 2000UL) {
      altaSolicitada = true;
      String codigo;
      if (pedir("POST", "/tablero/alta", "", codigo) && codigo.length()==6) {
        Serial.print("Código de un solo uso: "); Serial.println(codigo);
        for (int i=0; i<6; i++) {
          mostrarDigito(codigo[i]-'0'); delay(800);
          uint8_t blanco[8][12] = {}; matriz.renderBitmap(blanco,8,12); delay(150);
        }
      } else Serial.println("No se pudo abrir el alta TLS. Revisa certificado, IP, token y firmware Wi-Fi.");
    }
  } else { ambosDesde=0; altaSolicitada=false; }
  if (millis()-ultimaConsulta >= 500UL) {
    ultimaConsulta = millis();
    String id;
    if (pedir("GET", "/tablero/comando", "", id) && id.length()==32 && id != ultimaPartida) {
      ultimaPartida=id; jugar(id); digitalWrite(LED_BUILTIN, LOW);
    }
  }
  delay(5);
}
