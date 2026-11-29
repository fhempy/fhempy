#!/usr/bin/env python3
"""Constants for the Tuya integration."""

CONF_CLIENT_ID = "HA_3y9q4ak7g4ephrvke"
CONF_SCHEMA = "haauthorize"
APP_QR_CODE_HEADER = "tuyaSmart--qrLogin?token="

# Tuya product id -> {data point code: scale offset}
# Some products report values with a different scale than their Tuya
# specification says. The offset is added to the specification scale
# (1 = divide the value by 10 once more). Same corrections as in the
# tuya module.
PRODUCT_SCALE_CORRECTIONS = {
    "wifvoilfrqeo6hvu": {"cur_voltage": 1, "cur_power": 1},
    "37mnhia3pojleqfh": {"cur_voltage": 1, "cur_power": 1},
}
