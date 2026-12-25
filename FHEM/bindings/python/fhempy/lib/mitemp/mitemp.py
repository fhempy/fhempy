from ..ble_monitor.passive_sensor import PassiveSensor


class mitemp(PassiveSensor):
    """Xiaomi Mi temperature/humidity sensor (MJ_HT_V1, LYWSDCGQ).

    The values come from the advertisements of the sensor (shared Bluetooth
    scan of fhempy and ESPHome Bluetooth proxies), no connection needed."""

    READINGS = {
        "temperature": "temperature",
        "humidity": "humidity",
        "battery": "battery",
    }
    USAGE = "Usage: define mi_temphum fhempy mitemp <MAC>"
