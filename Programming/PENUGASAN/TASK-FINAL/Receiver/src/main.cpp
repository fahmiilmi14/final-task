#include "main.h"

const int mac_index_ku = MUHAMMAD_FAHMI_ILMI; 

void setup() {
    Serial.begin(115200);
    Serial.println("\n--- ESP32 Receiver Aktif ---");
    
    if (mulai_esp_now(mac_index_ku) != ESP_OK) {
        Serial.println("Gagal inisialisasi ESP-NOW!");
    } else {
        Serial.printf("ESP-NOW berhasil diinisialisasi sebagai: %s\n", mac_names[mac_index_ku]);
        Serial.println("Menunggu perintah ESP-NOW. Output serial akan dikirim ke Webots.");
    }
}

void loop() {
    
}