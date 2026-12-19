// Temporary isolated potentiometer test for ESP32 GPIO34
// Does not replace wokwi/sketch.ino

#define SOIL_PIN 34

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  Serial.println("Potentiometer Test Started (GPIO34)...");
}

void loop() {
  int rawValue = analogRead(SOIL_PIN);
  Serial.print("GPIO34 Potentiometer Value: ");
  Serial.println(rawValue);
  delay(250);
}
