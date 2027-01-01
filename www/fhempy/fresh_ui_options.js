/* Settings of a device in the words of people, for Fresh UI. Loaded with the
   first settings page. FHEM keeps every setting as an attribute; here they have
   a name, a unit and a control that fits. An option without a line in LABELS is
   shown too, with the text of its module. */
(function () {
  "use strict";
  // attribute | German | English | unit (or "German;English") | hint German | hint English
  var LABELS =
    "language|Sprache|Language||Leer: Sprache von FHEM|Empty: the language of FHEM\n" +
    "interval|Aktualisieren alle|Update every||Wie oft neue Werte geholt werden|How often new values are fetched\n" +
    "update_interval|Aktualisieren alle|Update every||Wie oft neue Werte geholt werden|How often new values are fetched\n" +
    "deviceUpdateInterval|Geräte aktualisieren alle|Update devices every|s\n" +
    "dingPollInterval|Auf Klingeln prüfen alle|Look for rings every|s\n" +
    "notifications|Mitteilungen|Notifications||Hinweise unter der Glocke und mit Push am Handy|Messages at the bell and with push on the phone\n" +
    "notify|Mitteilungen|Notifications\n" +
    "notify_device|Push-Gerät|Push device||Leer: alle Push-Geräte|Empty: all push devices\n" +
    "push|Push-Gerät|Push device||Schickt Mitteilungen auch auf die Handys|Also sends messages to the phones\n" +
    "push_level|Auf die Handys ab|To the phones from\n" +
    "bell|Glocke auf jeder Seite|Bell on every page\n" +
    "vin|Fahrgestellnummer|Vehicle identification number||Nur bei mehreren Autos im Konto nötig|Only for several cars in the account\n" +
    "car|Auto (Fahrgestellnummer)|Car (identification number)\n" +
    "port|Port|Port\n" +
    "https_port|Port für https|Port for https\n" +
    "devices|Geräte|Devices||Leer: alle|Empty: all\n" +
    "hidden_devices|Ausgeblendete Geräte|Hidden devices||Durch Komma getrennt|Separated by commas\n" +
    "exclude_devices|Nicht berücksichtigen|Leave out||Geräte, durch Komma getrennt|Devices, separated by commas\n" +
    "rooms|Räume|Rooms||Durch Komma getrennt, leer: alle|Separated by commas, empty: all\n" +
    "exclude|Nie schalten|Never switch||Lampen, durch Komma getrennt|Lamps, separated by commas\n" +
    "country|Land|Country||Dessen Sender stehen vorne, zum Beispiel AT, DE oder CH. Leer: das Land deines Browsers|Its stations come first, for example AT, DE or CH. Empty: the country of your browser\n" +
    "own_speakers|Weitere Lautsprecher|More speakers||Gerät:Befehl mit $URL, durch Komma getrennt|Device:command with $URL, separated by commas\n" +
    "speaker|Lautsprecher|Speaker||Leer: der erste gefundene|Empty: the first one found\n" +
    "round_minutes|Dauer einer Runde|Length of a round|min\n" +
    "outdoor_sensor|Außensensor|Outdoor sensor||Leer: das Wettergerät|Empty: the weather device\n" +
    "username|Benutzername|User name\n" +
    "password|Passwort|Password\n" +
    "github_token|GitHub-Token|GitHub token\n" +
    "backup_time|Sicherung um|Backup at\n" +
    "backup_files|Gesicherte Dateien|Files in the backup||Durch Komma getrennt, * erlaubt|Separated by commas, * allowed\n" +
    "hostname|Adresse|Address\n" +
    "location|Ort|Place||Adresse oder Koordinaten, leer: Standort von FHEM|Address or coordinates, empty: the location of FHEM\n" +
    "station|Wetterstation|Weather station||Leer: die nächste|Empty: the nearest one\n" +
    "ttsLanguage|Sprache der Ansagen|Language of announcements\n" +
    "speak_lang|Sprache der Ansagen|Language of announcements\n" +
    "tts_device|Sprachausgabe-Gerät|Text to speech device||Leer: das erste gefundene|Empty: the first one found\n" +
    "ttsVolume|Lautstärke der Ansagen|Volume of announcements||Leer: wie gerade eingestellt|Empty: as it is\n" +
    "ttsSpeakOnError|Fehler ins Log schreiben|Write failures to the log\n" +
    "ttsDirectory|Verzeichnis für Ansagen|Directory for announcements\n" +
    "autoZone|Mitspielen, wenn andere dasselbe spielen|Join speakers playing the same\n" +
    "speakChannel|Sendername ansagen|Say the name of the channel\n" +
    "local_cloud|Ersatz für die Bose-Cloud|Replacement of the Bose cloud\n" +
    "cloud_port|Port der lokalen Cloud|Port of the local cloud\n" +
    "autoAddDLNAServers|Musikserver selbst hinzufügen|Add music servers automatically\n" +
    "originHandler|Eigener Code beim Quellenwechsel|Own code when the source changes\n" +
    "favorite_1|Favorit 1|Favourite 1\n" +
    "favorite_2|Favorit 2|Favourite 2\n" +
    "favorite_3|Favorit 3|Favourite 3\n" +
    "favorite_4|Favorit 4|Favourite 4\n" +
    "favorite_5|Favorit 5|Favourite 5\n" +
    "speak_port|Port für Ansagen|Port for announcements\n" +
    "player|Abspielen mit|Play with\n" +
    "voice|Stimme|Voice\n" +
    "speed|Sprechtempo|Speaking speed\n" +
    "type|Art des Geräts|Kind of appliance||Leer: am Namen erkannt|Empty: found by the name\n" +
    "power_reading|Messwert der Leistung|Reading with the power||Leer: selbst gefunden|Empty: found automatically\n" +
    "done_by|Ausgeräumt meldet|Emptied is told by||Zum Beispiel ein Türkontakt am Gerät|For example a door contact at the appliance\n" +
    "popup|Hinweis bei neuen Geräten|Popup for new devices\n" +
    "ble|Bluetooth-Suche|Bluetooth scan\n" +
    "ble_interval|Bluetooth-Suche alle|Bluetooth scan every|s\n" +
    "home_assistant|Auch Home-Assistant-Integrationen vorschlagen|Also suggest integrations of Home Assistant\n" +
    "mqtt|MQTT-Broker|MQTT broker||auto: selbst gefunden|auto: found automatically\n" +
    "mqtt_username|Benutzername am MQTT-Broker|User name at the MQTT broker\n" +
    "mqtt_password|Passwort am MQTT-Broker|Password at the MQTT broker\n" +
    "max_heart_rate|Maximaler Puls|Maximum heart rate|1/min|Leer: aus dem Alter berechnet|Empty: calculated from the age\n" +
    "age|Alter|Age\n" +
    "weight|Gewicht|Weight|kg\n" +
    "sex|Geschlecht|Sex\n" +
    "gender|Geschlecht|Gender\n" +
    "height|Größe|Height|cm\n" +
    "birthday|Geburtstag|Birthday||Jahr-Monat-Tag|Year-month-day\n" +
    "wheel_circumference|Radumfang|Wheel circumference|mm\n" +
    "absent_timeout|Abwesend nach|Absent after|s\n" +
    "absent_after|Abwesend nach|Absent after|s\n" +
    "hci_interface|Bluetooth-Adapter|Bluetooth adapter\n" +
    "hci_device|Bluetooth-Adapter|Bluetooth adapter\n" +
    "adapter|Bluetooth-Adapter|Bluetooth adapter\n" +
    "bluetooth_adapter|Bluetooth-Adapter|Bluetooth adapter\n" +
    "read_characteristics|Vom Gerät lesen|Read from the device\n" +
    "reset_time|Neustart um|Restart at\n" +
    "absentInterval|Prüfen alle, wenn abwesend|Check every, while absent|s\n" +
    "presentInterval|Prüfen alle, wenn anwesend|Check every, while present|s\n" +
    "absentThreshold|Abwesend nach Fehlversuchen|Absent after failed checks\n" +
    "presentThreshold|Anwesend nach Treffern|Present after successful checks\n" +
    "tempMin|Niedrigste Temperatur|Lowest temperature|°C\n" +
    "tempMax|Höchste Temperatur|Highest temperature|°C\n" +
    "widget|Bedienung der Temperatur|Control of the temperature\n" +
    "batteryRawEmpty|Batteriewert bei 0 %|Battery value at 0 %\n" +
    "batteryRawFull|Batteriewert bei 100 %|Battery value at 100 %\n" +
    "doorbell|Türklingel|Doorbell||Leer: selbst gefunden|Empty: found automatically\n" +
    "cameras|Kameras|Cameras||Name=Adresse, durch Leerzeichen getrennt|name=address, separated by spaces\n" +
    "go2rtc|Adresse von go2rtc|Address of go2rtc\n" +
    "door_camera|Kamera beim Klingeln|Camera when somebody rings||Leer: die erste|Empty: the first one\n" +
    "door_opener|Befehl des Türöffners|Command of the door opener\n" +
    "settings_pin|PIN für die Einstellungen|PIN for the settings||4 bis 8 Ziffern|4 to 8 digits\n" +
    "alarm_pin|PIN zum Unscharfschalten|PIN to disarm||4 bis 8 Ziffern|4 to 8 digits\n" +
    "alarm_system|Alarmanlage|Alarm system\n" +
    "floors|Räume nach Stockwerk|Rooms by floor\n" +
    "may_open|Dürfen offen stehen|May be open\n" +
    "notices|Eigene Hinweise|Own notices\n" +
    "device_views|Eigene Ansichten|Own views\n" +
    "energy_price|Strompreis|Price of electricity|€/kWh|Mit Komma getrennt auch die Einspeisung|Separated by a comma also the feed-in tariff\n" +
    "appliances|Waschmaschine, Trockner, Geschirrspüler|Washing machine, dryer, dishwasher\n" +
    "measure_only|Steckdosen, die nur messen|Plugs which only measure\n" +
    "fhem_state|Zustand wie in FHEM zeigen|Show the state like FHEM\n" +
    "christmas|Weihnachtsbeleuchtung|Christmas lights\n" +
    "christmas_season|Weihnachtszeit|Christmas season\n" +
    "keep_on|Bei „Alles aus“ anlassen|Stay on with “All off”||Durch Komma getrennt|Separated by commas\n" +
    "ip_check_interval|Adresse prüfen alle|Check the address every|min\n" +
    "stale_hours|Wetter veraltet nach|Weather outdated after|h\n" +
    "dead_days|Stilles Gerät nach|Quiet device after|Tage;days\n" +
    "unused_days|Unbenutzt nach|Unused after|Tage;days\n" +
    "read_log|FHEM-Log auswerten|Read the FHEM log\n" +
    "event_stats|Ereignisse zählen|Count events\n" +
    "spike_stats|Lastspitzen messen|Measure load spikes\n" +
    "device_pages|Auf jeder Geräteseite „Wer steuert das?“|“Who controls this?” on every device page\n" +
    "keep_connected|Bluetooth-Verbindung halten|Keep the Bluetooth connection||Befehle gehen schneller, braucht mehr Batterie|Commands are faster, needs more battery\n" +
    "max_retries|Versuche beim Verbinden|Attempts to connect\n" +
    "port_dashboard|Port der Oberfläche|Port of the dashboard\n" +
    "esp_log|Log des ESP übernehmen ab|Log of the ESP from\n" +
    "max_topics|Anzahl Themen|Number of topics\n" +
    "keywords_unread|Suchwörter für ungelesene Themen|Keywords for unread topics\n" +
    "keywords_unread_replies|Suchwörter für ungelesene Antworten|Keywords for unread replies\n" +
    "changes_days|Änderungen aufheben|Keep changes for|Tage;days|0: nicht aufzeichnen|0: not recorded\n" +
    "window|Zeit zwischen Auslöser und Handgriff|Time between trigger and action|s\n" +
    "min_streak|Treffer in Folge bis zum Vorschlag|Hits in a row before a suggestion\n" +
    "min_confidence|Trefferquote mindestens|Hit rate at least|%\n" +
    "max_p_value|Zufall höchstens|Chance at most\n" +
    "physical|Auch aus Wandschaltern lernen|Learn from wall switches too\n" +
    "user_modules|Module, die Personen bedienen|Modules used by people\n" +
    "ignore_devices|Nie lernen von|Never learn from||Ausdruck für Gerätenamen|Expression for device names\n" +
    "automation_room|Raum neuer Automationen|Room of new automations\n" +
    "mixer|Mischer|Mixer||Gerät:Befehl|device:command\n" +
    "mixer_invert|Mischer umgekehrt|Mixer inverted||0 % heißt ganz warm|0 % means fully hot\n" +
    "mixer_step|Kleinste Änderung am Mischer|Smallest change of the mixer|%\n" +
    "mixer_interval|Mischer verstellen höchstens alle|Move the mixer at most every|s\n" +
    "pump|Umwälzpumpe|Circulation pump\n" +
    "pump_model|Pumpenmodell|Pump model\n" +
    "pump_setting|Einstellung der Pumpe|Setting of the pump\n" +
    "pump_power|Leistung der Pumpe|Power of the pump|W|Nur wenn der Schalter nicht misst|Only if its switch does not measure\n" +
    "flow_factor|Korrektur des Durchflusses|Correction of the flow\n" +
    "fixed_flow|Fester Durchfluss|Known flow|l/h\n" +
    "flow_sensor|Fühler im Vorlauf|Sensor of the flow\n" +
    "return_sensor|Fühler im Rücklauf|Sensor of the return\n" +
    "supply_sensor|Fühler vor dem Mischer|Sensor before the mixer\n" +
    "heat_source|Wärme kommt von|Heat source\n" +
    "weather|Wettergerät|Weather device||Leer: selbst gefunden|Empty: found automatically\n" +
    "thermometers|Eigene Raumthermometer|Own room thermometers||Raum=Gerät, durch Komma getrennt|room=device, separated by commas\n" +
    "thermostat_rooms|Räume der Thermostate|Rooms of the thermostats||Thermostat=Raum, durch Komma getrennt|thermostat=room, separated by commas\n" +
    "exclude_thermostats|Nicht gesteuerte Thermostate|Thermostats which are not controlled||Durch Komma getrennt|Separated by commas\n" +
    "design_flow|Vorlauf am kältesten Tag|Flow on the coldest day|°C|Startwert, wird mit der Zeit gelernt|Start value, learned over time\n" +
    "design_outdoor|Kälteste Außentemperatur|Coldest outdoor temperature|°C\n" +
    "min_flow|Vorlauf mindestens|Flow at least|°C\n" +
    "max_flow|Vorlauf höchstens|Flow at most|°C|Bei Fußbodenheizung 45|45 for floor heating\n" +
    "heating_limit|Nicht mehr heizen ab|No heating from|°C|Außentemperatur|Outdoor temperature\n" +
    "forecast_hours|Wettervorhersage beachten|Look ahead at the weather|h\n" +
    "comfort_default|Komfort in neuen Räumen|Comfort in new rooms|°C\n" +
    "eco_default|Eco in neuen Räumen|Eco in new rooms|°C\n" +
    "vacation_default|Temperatur im Urlaub|Temperature on vacation|°C\n" +
    "fold_menu|Technische Räume im Menü einklappen|Fold technical rooms in the menu\n" +
    "pairing_data|Kopplungsdaten|Pairing data\n" +
    "reading_style|Art der Werte|Style of the values\n" +
    "adults|Erwachsene|Adults\n" +
    "children|Kinder|Children\n" +
    "age_child1|Alter Kind 1|Age of child 1\n" +
    "age_child2|Alter Kind 2|Age of child 2\n" +
    "age_child3|Alter Kind 3|Age of child 3\n" +
    "age_child4|Alter Kind 4|Age of child 4\n" +
    "primary_interface|Netzwerkanschluss|Network interface\n" +
    "test_dcl|Geräte mit Testzertifikat zulassen|Allow devices with a test certificate\n" +
    "time_sync|Uhren der Geräte stellen|Set the clocks of devices\n" +
    "autocreate|Neue Geräte selbst anlegen|Create new devices automatically\n" +
    "force_autocreate|Neue Geräte immer anlegen|Always create new devices\n" +
    "server_log_level|Log des Servers|Log of the server\n" +
    "dimRate|Dimmgeschwindigkeit|Dimming speed||1 bis 254|1 to 254\n" +
    "rawReadings|Alle Rohwerte zeigen|Show all raw values\n" +
    "bridge_room|Raum der Bridge|Room of the bridge\n" +
    "bridge_name|Name der Bridge|Name of the bridge\n" +
    "allow_set|KI darf schalten|The AI may switch devices\n" +
    "allow_automations|Darf Automationen anlegen|May create automations\n" +
    "require_approval|Automationen erst nach Freigabe|Automations only after approval\n" +
    "allow_fhem_command|Beliebige FHEM-Befehle erlauben|Allow any FHEM command\n" +
    "update_functions|Abfragen und Abstände|Queries and intervals\n" +
    "access_key|Zugangsschlüssel|Access key\n" +
    "metering_point|Zählpunkt|Metering point||Leer: der erste|Empty: the first one\n" +
    "detection_interval|Bild prüfen alle|Check the picture every|s\n" +
    "detection_threshold|Erkennung sicher ab|Detection is certain from\n" +
    "presence|Anwesenheit erkennen von|Presence of\n" +
    "server_interface|VPN-Anschluss|VPN interface\n" +
    "client_traffic|Datenverkehr neuer VPN-Geräte|Traffic of new VPN devices\n" +
    "endpoint|Internetadresse von zu Hause|Internet address of your home||Leer: selbst gefunden|Empty: found automatically\n" +
    "port_forwarding|Portfreigabe im Router|Port forwarding of the router\n" +
    "read_after_brushing|Nach dem Putzen auslesen|Read after brushing\n" +
    "battery_interval|Batterie lesen alle|Read the battery every|h\n" +
    "display_time_duration|Uhrzeit zeigen|Show the time for|s\n" +
    "display_weather_duration|Wetter zeigen|Show the weather for|s\n" +
    "update_readings|Werte schreiben|Write values\n" +
    "update_min_interval|Spätestens nach|At the latest after\n" +
    "readings_device_id|Werte mit Gerätenummer|Values with the device ID\n" +
    "readings_cmpl_dev_str|Alle Werte in einem|All values in one\n" +
    "default_device_readings|Übliche Werte lesen|Read the usual values\n" +
    "error_reading|Fehler als eigener Wert|Errors as an own value\n" +
    "device_readings|Weitere Werte|More values\n" +
    "device_readings_json|Weitere Werte (JSON)|More values (JSON)\n" +
    "protocol|Protokoll|Protocol\n" +
    "hotkey|Tastenkürzel Strg+K|Shortcut Ctrl+K\n" +
    "api_key|API-Schlüssel|API key\n" +
    "spin|S-PIN|S-PIN\n" +
    "target_temperature|Wunschtemperatur|Target temperature|°C\n" +
    "ac_without_external_power|Klimatisieren ohne Ladekabel|Air conditioning without a charging cable\n" +
    "auxiliary_heating_duration|Dauer der Standheizung|Duration of the auxiliary heating|s\n" +
    "auxiliary_heating_mode|Standheizung|Auxiliary heating\n" +
    "charging_profile_json|Ladeprofil (JSON)|Charging profile (JSON)\n" +
    "EV_Type|Antrieb|Type of vehicle\n" +
    "scan_mode|Bluetooth-Suche|Bluetooth scan\n" +
    "scan|Bluetooth-Suche|Bluetooth scan\n" +
    "encryption_key|Schlüssel des Sensors|Key of the sensor\n" +
    "update_status_interval|Status holen alle|Fetch the status every|s\n" +
    "update_devices_interval|Geräte holen alle|Fetch the devices every|s\n" +
    "default_device|Standard-Lautsprecher|Default speaker\n" +
    "spotify_connect|Abspielen im Browser|Play in the browser\n" +
    "player_name|Name des Players|Name of the player\n" +
    "filesystems|Dateisysteme|File systems\n" +
    "network-interfaces|Netzwerkanschlüsse|Network interfaces\n" +
    "processes|Größte Verbraucher zeigen|Show the busiest processes\n" +
    "temp_warning|Warnen ab CPU-Temperatur|Warn from a CPU temperature of|°C|0: nie|0: never\n" +
    "disk_warning|Warnen, wenn der Speicherplatz voll ist zu|Warn when the disk is full by|%|0: nie|0: never\n" +
    "ram_warning|Warnen, wenn der Arbeitsspeicher voll ist zu|Warn when the memory is full by|%|0: nie|0: never\n" +
    "auto_update|Selbst installieren|Install automatically\n" +
    "update_time|Täglich prüfen um|Check every day at\n" +
    "reboot_time|Neustart, wenn nötig, um|Reboot, if needed, at||Leer: nie|Empty: never\n" +
    "nightly_reboot|Jede Nacht neu starten um|Reboot every night at||Leer: nie|Empty: never\n" +
    "hold_packages|Nur von Hand aktualisieren|Update only by hand\n" +
    "backup|Sicherung vor dem Update|Backup before the update\n" +
    "min_free_mb|Freier Speicherplatz mindestens|Free disk space at least|MB\n" +
    "hidden|Nicht zeigen|Do not show\n" +
    "always_show|Immer zeigen|Always show\n" +
    "skip_events|Nie aufzeichnen|Never record\n" +
    "keep_days|Aufheben|Keep for|Tage;days\n" +
    "keep_details_days|Technische Ereignisse aufheben|Keep technical events for|Tage;days\n" +
    "away_summary|Zusammenfassung nach Abwesenheit ab|Summary after an absence of|h\n" +
    "localkey|Lokaler Schlüssel|Local key\n" +
    "scale_override|Kommastellen korrigieren|Correct decimal places\n" +
    "ignore|Nicht prüfen|Do not check\n" +
    "grace|Warten nach dem Start|Wait after the start|s\n" +
    "windows|Weitere Fenster und Türen|More windows and doors||Durch Komma getrennt|Separated by commas\n" +
    "humidity_max|Lüften ab Luftfeuchte|Air from a humidity of|%\n" +
    "co2_max|Lüften ab CO₂|Air from CO₂|ppm\n" +
    "temperature_max|Kühl lüften ab|Air to cool down from|°C\n" +
    "min_difference|Außenluft trockener um mindestens|Outdoor air drier by at least|g/m³\n" +
    "window_minutes|Fenster zu lange offen nach|Window open too long after||Minuten oder auto|Minutes or auto\n" +
    "notify_delay|Mitteilung erst nach|Message only after|min\n" +
    "provider|KI|AI\n" +
    "model|Modell|Model||Leer: ein schnelles, günstiges|Empty: a fast, cheap one\n" +
    "ollama_url|Adresse von Ollama|Address of Ollama||Leer: im Heimnetz gesucht|Empty: searched in the home network\n" +
    "speech|Spracherkennung|Speech recognition\n" +
    "allow_control|Darf schalten|May switch devices\n" +
    "ask_before|Vorher fragen|Ask before\n" +
    "button|Mikrofon auf jeder Seite|Microphone on every page\n" +
    "max_duration|Fehler ab einer Dauer von|Error from a duration of|ms\n" +
    "headers|Kopfzeilen (JSON)|Headers (JSON)\n" +
    "response_contains|Antwort muss enthalten|The answer must contain\n" +
    "traffic|Durch das VPN geht|Through the VPN goes\n" +
    "services|Dienste|Services\n" +
    "hotspot_delay|WLAN-Hotspot später starten|Start the Wi-Fi hotspot later|min\n" +
    "hotspot_power|Sendeleistung des Hotspots|Power of the hotspot\n" +
    "hotspot_traffic|Datenverkehr des Hotspots|Traffic of the hotspot\n" +
    "custom_domains|Eigene Webadressen|Own web addresses\n" +
    "remote_networks|Netze der Gegenseite|Networks of the other side\n" +
    "share_network|Heimnetz für die Gegenseite öffnen|Open the home network for the other side\n" +
    "quality|Bildqualität|Quality of the picture\n" +
    "lenses|Linsen|Lenses\n" +
    "servers|Server|Servers\n" +
    "update_check|Täglich nach neuer Version sehen|Look for a new version every day\n" +
    "spotify_sp_dc|Spotify-Cookie sp_dc|Spotify cookie sp_dc\n" +
    "spotify_sp_key|Spotify-Cookie sp_key|Spotify cookie sp_key";
  // what a module does while the attribute is not set, tested against the modules
  var DEFAULTS = {
    "alphaesscloud": {"interval": "60"},
    "appliance_monitor": {"notifications": "on"},
    "arp_presence": {"interval": "60"},
    "autodiscovery": {"popup": "1", "ble": "continuous", "ble_interval": "300", "home_assistant": "1", "mqtt": "auto"},
    "ble_fitness": {"sex": "male", "wheel_circumference": "2105"},
    "ble_monitor": {"hci_interface": "0", "scan": "shared"},
    "ble_presence": {"absent_timeout": "60", "hci_device": "hci0", "read_characteristics": "battery"},
    "ble_reset": {"reset_time": "04:00"},
    "bmw": {"interval": "2400"},
    "bose_soundtouch": {"local_cloud": "on", "ttsSpeakOnError": "1", "autoZone": "off", "autoAddDLNAServers": "0"},
    "bt_presence": {"absentInterval": "10", "presentInterval": "60", "absentThreshold": "0", "presentThreshold": "0"},
    "chefbbq": {"adapter": "auto", "widget": "slider", "tempMin": "30", "tempMax": "250", "batteryRawEmpty": "100", "batteryRawFull": "158"},
    "dashboard": {"christmas_season": "auto"},
    "ddnssde": {"ip_check_interval": "15"},
    "doctor": {"stale_hours": "12", "dead_days": "7", "unused_days": "90", "read_log": "1", "event_stats": "1", "spike_stats": "1"},
    "doif_editor": {"device_pages": "1"},
    "eq3bt": {"keep_connected": "on", "max_retries": "5"},
    "erelax_vaillant": {"update_interval": "300"},
    "esphome": {"disable": "0", "port_dashboard": "6052"},
    "esphome_device": {"esp_log": "none"},
    "fhem_forum": {"interval": "15", "max_topics": "10"},
    "fresh_ui": {"changes_days": "365"},
    "fusionsolar": {"interval": "300"},
    "geizhals": {"interval": "3"},
    "geosphere": {"notifications": "on"},
    "github_backup": {"backup_time": "03:38"},
    "goodwe": {"interval": "300"},
    "google_translate_tts": {"port": "0"},
    "googlecast": {"speak_port": "0", "player": "DefaultMediaRenderer"},
    "gree_climate": {"interval": "60"},
    "habits": {"physical": "1", "automation_room": "Habits", "push": "1"},
    "heating_control": {"mixer_invert": "0", "mixer_step": "2", "mixer_interval": "30", "flow_factor": "1.0", "heat_source": "buffer", "design_flow": "55", "design_outdoor": "-12", "min_flow": "20", "max_flow": "60", "heating_limit": "16", "forecast_hours": "6", "comfort_default": "21", "eco_default": "18", "vacation_default": "16"},
    "helloworld": {"interval": "100"},
    "home_organizer": {"fold_menu": "1"},
    "homekit": {"interval": "60"},
    "house_ghost": {"round_minutes": "10"},
    "huawei_modbus": {"interval": "30"},
    "ikos": {"interval": "24", "adults": "2", "children": "0", "age_child1": "3", "age_child2": "3", "age_child3": "3", "age_child4": "3"},
    "kia_hyundai": {"update_interval": "15"},
    "matter": {"port": "5580", "test_dcl": "0", "time_sync": "1", "autocreate": "1", "server_log_level": "info", "dimRate": "30", "rawReadings": "0"},
    "matter_bridge": {"port": "5550", "bridge_room": "MatterBridge", "bridge_name": "FHEM"},
    "mcp_server": {"allow_set": "1", "allow_automations": "1", "require_approval": "1", "automation_room": "AI", "allow_fhem_command": "0"},
    "miio": {"update_functions": "status:60,info:600"},
    "miscale": {"hci_interface": "0", "height": "0"},
    "mqtt_ha_discovery": {"force_autocreate": "0"},
    "nefit": {"interval": "900"},
    "netzburgenland_smartmeter": {"interval": "3600"},
    "notifications": {"bell": "1", "push_level": "info"},
    "object_detection": {"detection_interval": "2", "detection_threshold": "0.6"},
    "openmeteo_weather": {"interval": "61", "language": "en"},
    "openwrt": {"interval": "30", "absent_after": "120", "client_traffic": "home", "notifications": "on"},
    "oralb": {"read_after_brushing": "on", "battery_interval": "6"},
    "piclock": {"display_time_duration": "20", "display_weather_duration": "5"},
    "piper": {"speed": "1.0", "port": "0"},
    "pyit600": {"update_interval": "60", "update_readings": "always", "update_min_interval": "0", "readings_device_id": "off", "readings_cmpl_dev_str": "on"},
    "rct_power": {"interval": "10", "disable": "0", "update_readings": "on_change", "default_device_readings": "on", "error_reading": "on"},
    "remote_access": {"hostname": "fhem", "username": "fhem"},
    "ring": {"deviceUpdateInterval": "300", "dingPollInterval": "5"},
    "scooter": {"interval": "60", "keep_connected": "0", "protocol": "auto"},
    "search": {"hotkey": "1"},
    "seatconnect": {"update_interval": "3600", "update_readings": "onchange"},
    "skoda_api": {"update_interval": "1800", "target_temperature": "21", "ac_without_external_power": "1", "auxiliary_heating_duration": "120", "auxiliary_heating_mode": "HEATING"},
    "skodaconnect": {"update_interval": "300", "update_readings": "always", "EV_Type": "none"},
    "smlight_ble_proxy": {"scan_mode": "passive"},
    "spotify": {"update_status_interval": "60", "update_devices_interval": "300", "spotify_connect": "off"},
    "spotify_connect_player": {"player_name": "FHEM Web Player"},
    "system_monitor": {"interval": "60", "filesystems": "fs_root:/:Root", "processes": "on", "temp_warning": "75", "disk_warning": "90", "ram_warning": "90", "notifications": "on"},
    "system_update": {"auto_update": "security", "update_time": "03:15", "backup": "required", "min_free_mb": "500", "notify": "problems"},
    "tibber": {"interval": "3600"},
    "timeline": {"keep_days": "730", "away_summary": "20", "keep_details_days": "14"},
    "tuya": {"update_interval": "10"},
    "update_guard": {"grace": "300", "notifications": "on"},
    "ventilation": {"humidity_max": "60", "co2_max": "1200", "temperature_max": "25", "min_difference": "1.0", "window_minutes": "auto", "notify": "all", "notify_delay": "10"},
    "voice_assistant": {"speech": "auto", "allow_control": "1", "allow_automations": "1", "ask_before": "critical", "automation_room": "Automations", "button": "1"},
    "volvo": {"interval": "300"},
    "volvo_software_update": {"interval": "1800"},
    "warema": {"interval": "60"},
    "websitetests": {"interval": "600", "max_duration": "800"},
    "wireguard": {"client_traffic": "home", "port_forwarding": "upnp", "interval": "30"},
    "wireguard_client": {"traffic": "remote", "hotspot_delay": "0", "hotspot_power": "high", "hotspot_traffic": "all", "share_network": "off", "notifications": "on", "interval": "30"},
    "xiaomi_camera": {"quality": "hd", "lenses": "1"},
    "xiaomi_gateway3": {"disable": "0"},
    "zappi": {"interval": "60"},
    "zigbee2mqtt": {"disable": "0", "update_check": "1"}
  };
  var WORDS = {
    DE: { on: "An", off: "Aus", auto: "Automatisch", all: "Alle", none: "Keine", always: "Immer", onchange: "Nur bei Änderung", on_change: "Nur bei Änderung", home: "Nur ins Heimnetz", info: "Alles", warning: "Warnungen und Fehler", error: "Nur Fehler", problems: "Nur Probleme", security: "Sicherheitsupdates", required: "Erforderlich", optional: "Wenn möglich", male: "Männlich", female: "Weiblich", continuous: "Dauernd", interval: "In Abständen", battery: "Batterie", passive: "Nur zuhören", active: "Auch nachfragen", manual: "Von Hand", upnp: "Automatisch (UPnP)", critical: "Nur bei Wichtigem", washer: "Waschmaschine", dryer: "Trockner", dishwasher: "Geschirrspüler", slider: "Schieberegler", knob: "Drehregler", DE: "Deutsch", EN: "Englisch", de: "Deutsch", en: "Englisch", fr: "Französisch", it: "Italienisch", nl: "Niederländisch", es: "Spanisch", buffer: "Pufferspeicher", heat_pump: "Wärmepumpe", heatpump: "Wärmepumpe", gas: "Gastherme", oil: "Ölkessel", district: "Fernwärme", wood: "Holz", pellet: "Pellets", solar: "Solar", hd: "Hoch", sd: "Niedrig", high: "Hoch", medium: "Mittel", low: "Niedrig", same: "Wie das Gerät", remote: "Nur die Gegenseite", services: "Einzelne Dienste", devices: "Einzelne Geräte", readable: "Lesbar", shared: "Gemeinsam", browser: "Browser", HEATING: "Heizen", VENTILATION: "Lüften" },
    EN: { on: "On", off: "Off", auto: "Automatic", onchange: "Only on changes", on_change: "Only on changes", home: "Only to the home network", info: "Everything", warning: "Warnings and errors", error: "Only errors", problems: "Only problems", security: "Security updates", interval: "In intervals", passive: "Only listen", active: "Also ask", upnp: "Automatic (UPnP)", critical: "Only what matters", washer: "Washing machine", DE: "German", EN: "English", de: "German", en: "English", fr: "French", it: "Italian", nl: "Dutch", es: "Spanish", hd: "High", sd: "Low", heat_pump: "Heat pump", heatpump: "Heat pump", same: "Like the device", remote: "Only the other side", services: "Single services", devices: "Single devices", HEATING: "Heating", VENTILATION: "Ventilation" }
  };
  var SECRET = /password|passwd|token|_pin$|^spin$|api_key|access_key|localkey|encryption_key|sp_dc|sp_key|pairing_data/i;
  // these have a place of their own on the page
  var ELSEWHERE = /^(alias|room|group|icon|comment|genericDeviceType|disable)$/;
  var table = null;
  function labels() {
    if (!table) { table = {}; LABELS.split("\n").forEach(function (line) { var p = line.split("|"); table[p[0]] = p; }); }
    return table;
  }
  function plain(html) { var d = document.createElement("div"); d.innerHTML = String(html || "").replace(/<br>/g, " "); return d.textContent.replace(/\s+/g, " ").trim(); }

  window.freshUiOptions = function (node, o) {
    var dev = o.dev, de = o.lang === "DE", esc = o.esc, t = o.t, A = dev.A, words = WORDS[o.lang] || WORDS.EN;
    var now = function (a) { return A[a] === undefined ? "" : String(A[a]); };
    var word = function (v) { return words[v] || String(v).replace(/_/g, " ").replace(/^[a-z]/, function (c) { return c.toUpperCase(); }); };

    function row(label, hint, control, wide) { return '<div class="fhth-optrow' + (wide ? " wide" : "") + '"><div class="fhth-lbl">' + esc(label) + (hint ? "<small>" + esc(hint) + "</small>" : "") + "</div>" + control + "</div>"; }
    function toggle(on, attrs, label) { return '<button type="button" class="fhth-toggle' + (on ? " on" : "") + '" role="switch" aria-checked="' + on + '" aria-label="' + esc(label) + '" ' + attrs + "></button>"; }
    function field(a, type, label, extra, unit) {
      return '<span class="fhth-optval"><input class="fhth-field" type="' + type + '" data-opt="' + esc(a) + '" value="' + esc(now(a)) + '" aria-label="' + esc(label) + '" autocomplete="' + (type === "password" ? "new-password" : "off") + '" autocapitalize="off" ' + (extra || "") + ">" + (unit ? "<em>" + esc(unit) + "</em>" : "") + "</span>";
    }
    function choice(a, label, list, empty) {
      var cur = now(a);
      if (cur && !list.some(function (x) { return x[0] === cur; })) list = list.concat([[cur, cur]]);
      return '<span class="fhth-optval"><select class="fhth-field" data-opt="' + esc(a) + '" aria-label="' + esc(label) + '"><option value="">' + esc(empty) + "</option>" + list.map(function (x) { return '<option value="' + esc(x[0]) + '"' + (x[0] === cur ? " selected" : "") + ">" + esc(x[1]) + "</option>"; }).join("") + "</select></span>";
    }
    function edit(a, label) { return '<button type="button" class="fhth-btn sm" data-optedit="' + esc(a) + '" aria-label="' + esc(label + ": " + t("edit")) + '">' + o.ic("pencil", "sm") + " " + esc(t(now(a) ? "edit" : "setAdd")) + "</button>"; }

    /* rooms and groups: the value opens the same dialog as in the list of attributes */
    function places(a, label) {
      var names = now(a).split(",").map(function (x) { return x.trim(); }).filter(Boolean).join(", ");
      return '<span class="fhth-optval"><button type="button" class="fhth-field fhth-optpick" data-optedit="' + a + '" aria-haspopup="dialog" aria-label="' + esc(label + ": " + (names || t("setAdd"))) + '"><span' + (names ? "" : ' class="faint"') + ">" + esc(names || t("setAdd")) + "</span>" + o.ic("pencil", "sm") + "</button></span>";
    }

    /* one option of the module */
    function option(a) {
      var help = o.docs ? plain(o.docs.full(a)) : "", known = labels()[a], spec = String(o.specs[a] || "");
      var label = known ? known[de ? 1 : 2] || a : a.replace(/[_-]/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/^./, function (c) { return c.toUpperCase(); });
      var hint = known ? known[de ? 4 : 5] || "" : help.length < 160 ? help : help.split(/(?<=[.!?])\s/)[0].slice(0, 160);
      var unit = known && known[3] || "", said = help.match(/default(?:\s+is|:)?\s+(-?[\d.]*\d|on\b|off\b)/i) || help.match(/(-?[\d.]*\d|\bon|\boff)\s*\(default/i);
      var std = (DEFAULTS[dev.fhempy] || {})[a];
      if (std === undefined && said) std = said[1];
      if (unit.indexOf(";") > 0) unit = unit.split(";")[de ? 0 : 1];
      if (!unit && /interval$/i.test(a)) unit = /minute/i.test(help) ? "min" : /hour/i.test(help) ? "h" : "s";
      var cur = now(a), list = spec.replace(/^select,/, "").split(",").filter(Boolean), pair = list.slice().sort().join();
      if (/^(textField-long|multiple|sortable|widgetList)/.test(spec) || cur.length > 60 || /\n/.test(cur) || /json$|^headers$|Handler$/.test(a)) return row(label, hint, edit(a, label));
      if ((pair === "0,1" || pair === "off,on") && (cur || std !== undefined)) {
        var yes = pair === "0,1" ? "1" : "on", no = pair === "0,1" ? "0" : "off", on = (cur || std) === yes;
        // back to what the module does anyway: no attribute is needed
        return row(label, hint, toggle(on, 'data-opttoggle="' + esc(a) + '" data-to="' + ((on ? no : yes) === std ? "" : on ? no : yes) + '"', label));
      }
      if (list.length > 1 && !/^(textField|slider|knob|colorpicker|time)/.test(spec)) return row(label, hint, choice(a, label, list.map(function (v) { return [v, pair === "0,1" ? word(v === "1" ? "on" : "off") : word(v)]; }), t("setAuto") + (std !== undefined ? " (" + word(std) + ")" : "")));
      if (SECRET.test(a)) return row(label, hint, field(a, "password", label));
      if (/^\d\d:\d\d$/.test(cur || std || "") || /_time$/.test(a) && !cur) return row(label, hint, field(a, "time", label) + (std && !cur ? '<span class="faint">' + esc(std) + "</span>" : ""));
      var number = /^-?\d+([.]\d+)?$/.test(cur || std || "");
      return row(label, hint, field(a, "text", label, (number ? 'inputmode="decimal" data-num="1" ' : "") + 'placeholder="' + esc(std !== undefined ? std : "") + '"', unit), !number && !unit);
    }

    // what somebody types right now stays
    var active = document.activeElement, typing = node.contains(active) && active.matches("input[data-opt]") && active.value !== active.defaultValue ? { a: active.getAttribute("data-opt"), v: active.value } : null;
    var kinds = t("kinds"), kindList = Object.keys(kinds).map(function (k) { return [k, kinds[k]]; });
    var own = Object.keys(o.specs).filter(function (a) { return !ELSEWHERE.test(a) && (dev.fhempy ? o.docs && o.docs.own(a) : false); });
    var html = '<div class="fhth-card fhth-setsec"><h2>' + esc(t("setLook")) + "</h2>" +
      row(t("setName"), "", field("alias", "text", t("setName"), 'placeholder="' + esc(dev.name) + '"'), true) +
      row(t("setRoom"), "", places("room", t("setRoom")), true) +
      row(t("setGroup"), "", places("group", t("setGroup")), true) +
      row(t("setIcon"), "", '<button type="button" class="fhth-btn sm" data-optedit="icon">' + o.icon + " " + esc(t("edit")) + "</button>") +
      (o.specs.genericDeviceType !== undefined ? row(t("setKind"), t("setKindHint"), choice("genericDeviceType", t("setKind"), kindList, t("setAuto"))) : "") +
      row(t("setNote"), "", field("comment", "text", t("setNote")), true) +
      row(t("setUser"), t("setUserHint"), toggle(o.daily, "data-optdaily", t("setUser"))) +
      row(t("setFunction"), t("setFunctionHint"), toggle(o.inMenu, "data-optmenu", t("setFunction"))) + "</div>";
    if (dev.fhempy && !o.docs && !o.docsWhy) html += '<div class="fhth-card fhth-setsec"><h2>' + esc(t("setOptions")) + '</h2><div class="fhth-whyrow wait"></div></div>';
    else if (own.length) html += '<div class="fhth-card fhth-setsec"><h2>' + esc(t("setOptions")) + "</h2>" + own.map(option).join("") + "</div>";
    html += '<div class="fhth-card fhth-setsec"><h2>' + esc(t("setDevice")) + "</h2>" +
      (o.specs.disable !== undefined ? row(t("setOff"), t("setOffHint"), toggle(now("disable") === "1", 'data-opttoggle="disable" data-to="' + (now("disable") === "1" ? "" : "1") + '"', t("setOff"))) : "") +
      '<a class="fhth-ctlrow" href="' + esc(o.techUrl) + '"><div class="fhth-lbl">' + esc(t("tabTech")) + "<small>" + esc(t("setTech")) + '</small></div><span class="faint">' + o.ic("chevron-right", "sm") + "</span></a></div>";
    var focus = node.contains(active) && active.getAttribute("data-opt");
    node.innerHTML = html;
    if (focus) {
      var again = o.qa("[data-opt]", node).filter(function (n) { return n.getAttribute("data-opt") === focus; })[0];
      if (again) { if (typing) again.value = typing.v; again.focus({ preventScroll: true }); }
    }
    node.onchange = function (e) {
      var a = e.target.getAttribute("data-opt"), v = e.target.value.trim();
      if (!a) return;
      // people write numbers with a comma
      if (e.target.hasAttribute("data-num") && /^-?\d+,\d+$/.test(v)) v = v.replace(",", ".");
      e.target.defaultValue = e.target.value;
      o.save(a, v);
    };
    node.onkeydown = function (e) { if (e.key === "Enter" && e.target.matches("input[data-opt]")) e.target.blur(); };
    node.onclick = function (e) {
      var b = e.target.closest("[data-opttoggle], [data-optedit], [data-optdaily], [data-optmenu]");
      if (!b) return;
      if (b.hasAttribute("data-optedit")) { o.edit(b.getAttribute("data-optedit")); return; }
      b.classList.toggle("on"); // at once, the answer of FHEM draws it again
      if (b.hasAttribute("data-optdaily")) o.setDaily(b.classList.contains("on"));
      else if (b.hasAttribute("data-optmenu")) o.setInMenu(b.classList.contains("on"));
      else o.save(b.getAttribute("data-opttoggle"), b.getAttribute("data-to"));
    };
  };
})();
