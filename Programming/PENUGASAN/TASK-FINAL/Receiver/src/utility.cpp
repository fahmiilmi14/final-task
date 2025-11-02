#include "main.h"

esp_now_peer_info_t peer_info;

uint8_t mac_addresses[MAC_ADDRESS_TOTAL][MAC_ADDRESS_LENGTH] = {
    {0x24, 0x0A, 0xC4, 0x0A, 0x10, 0x10},   // Fauzan Firdaus
    {0x24, 0x0A, 0xC4, 0x0A, 0x10, 0x11},   // Africha Sekar wangi
    {0x24, 0x0A, 0xC4, 0x0A, 0x11, 0x10},   // Rafaina Erin Sadia
    {0x24, 0x0A, 0xC4, 0x0A, 0x11, 0x11},   // Antonius Michael Yordanis Hartono
    {0x24, 0x0A, 0xC4, 0x0A, 0x12, 0x10},   // Dinda Sofi Azzahro
    {0x24, 0x0A, 0xC4, 0x0A, 0x12, 0x11},   // Muhammad Fahmi Ilmi
    {0x24, 0x0A, 0xC4, 0x0A, 0x13, 0x10},   // Dhanishara Zaschya Putri Syamsudin
    {0x24, 0x0A, 0xC4, 0x0A, 0x13, 0x11},   // Irsa Fairuza
    {0x24, 0x0A, 0xC4, 0x0A, 0x14, 0x10},   // Revalinda Bunga Nayla Laksono
    {0x24, 0x0A, 0xC4, 0x0A, 0x21, 0x11},   // BISMA (9)
    {0x24, 0x0A, 0xC4, 0x0A, 0x21, 0x10},   // JSON (10)
    {0x24, 0x0A, 0xC4, 0x0A, 0x20, 0x11},   // FARUG (11)
};

const char* mac_names[MAC_ADDRESS_TOTAL] = {
    "Fauzan Firdaus", 
    "Africha Sekar Wangi", 
    "Rafaina Erin Sadia", 
    "Antonius Michael Yordanis Hartono", 
    "Dinda Sofi Azzahro", 
    "Muhammad Fahmi Ilmi", 
    "Dhanishara Zaschya Putri Syamsudin", 
    "Irsa Fairuza", 
    "Revalinda Bunga Nayla Laksono", 
    "BISMA", // 9
    "JSON", // 10
    "FARUG", // 11
};

esp_err_t mulai_esp_now(int index_mac_address) {
    WiFi.mode(WIFI_STA);
    WiFi.disconnect();

    esp_err_t result = esp_now_init();
    if (result != ESP_OK) return result;

    result = esp_now_register_recv_cb(callback_data_esp_now);
    if (result != ESP_OK) return result;

    result = esp_now_register_send_cb(callback_pengiriman_esp_now);

    uint8_t mac[MAC_ADDRESS_LENGTH];
    memcpy(mac, mac_addresses[index_mac_address], MAC_ADDRESS_LENGTH);
    result = esp_wifi_set_mac(WIFI_IF_STA, mac);
    if (result != ESP_OK) return result;

    memset(&peer_info, 0, sizeof(esp_now_peer_info_t));
    peer_info.channel = 0;
    peer_info.encrypt = false;

    for (int i = 0; i < MAC_ADDRESS_TOTAL; i++) {
        memcpy(peer_info.peer_addr, mac_addresses[i], MAC_ADDRESS_LENGTH);
        result = esp_now_add_peer(&peer_info);
        if (result != ESP_OK) {
             return result;
        }
    }

    return ESP_OK;
}

int cari_mac_index(const uint8_t* mac) {
    for (int i = 0; i < MAC_ADDRESS_TOTAL; i++) {
        if (memcmp(mac, mac_addresses[i], MAC_ADDRESS_LENGTH) == 0)
            return i;
    }
    return -1;
}

String mac_index_to_names(int mac_index) {
    if ((mac_index < 0 || mac_index >= MAC_ADDRESS_TOTAL) || (mac_index == -1)) {
        return "Unknown";
    }
    return mac_names[mac_index];
}

void callback_data_esp_now(const uint8_t* mac, const uint8_t* data, int len) {
    int index_mac_asal = cari_mac_index(mac);
    process_perintah(data, len, index_mac_asal); 
    // 2. Kirim balik ke Webots melalui Serial USB
    if (len >= 1) {
        // Kirim karakter perintah (payload) balik ke port Serial
        Serial.write(data[0]); 
    }
}

void callback_pengiriman_esp_now(const uint8_t* mac_addr, esp_now_send_status_t status) {
    Serial.printf("\nStatus pengiriman ESP-NOW: %s\n", esp_err_to_name(status));
}


void callback_data_serial(const uint8_t* data, int len) {
    // Tidak melakukan apa-apa di Receiver
}


void baca_serial(void (*callback)(const uint8_t* data, int len)) {
    // Tidak melakukan apa-apa di Receiver
}


void process_perintah(const uint8_t* data, int len, int index_mac_address_asal) {
    if (len >= 1) {
        char command_key = (char)data[0];
        Serial.printf("[RX-OK] Dari %s. Perintah: '%c'. ", 
            mac_index_to_names(index_mac_address_asal).c_str(), command_key);
    }
}