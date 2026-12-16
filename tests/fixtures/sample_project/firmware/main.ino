#include <WiFi.h>
#include <WebServer.h>

#define LED_PIN 2

WebServer server(80);

void handleRoot() {
  server.send(200, "text/plain", "hi");
}

void setup() {
  server.on("/", handleRoot);
  server.begin();
}

void loop() {
  server.handleClient();
}
