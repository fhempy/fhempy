
# Tuya SmartLife
This module uses the official tuya library to communicate with all sort of tuya devices supported by SmartLife app.

## Installation
 1. Setup all your devices within the SmartLife app.
 2. Get the usercode from your SmartLife app account settings page.
 3. Define the tuya_smartlife_integration device in FHEM.
 4. Scan the QR code with the SmartLife app to link your account.
 5. set tuya_smartlife_integration scan_done within FHEM to finish the login process.


## Usage
```
define tuya_smartlife_integration fhempy tuya_smartlife setup USERCODE
```

 - USERCODE: From the SmartLife app account settings page

## Decimal places (scale)
Tuya reports numbers multiplied by 10^scale (e.g. temperature 221 with scale 1 = 22.1 °C).
The scale is taken from the specification of the Tuya product, so readings and
set sliders show the real values. A few products with a wrong specification
are corrected by their product id (internal `PRODUCT_ID`).

If a value is still wrong, set the attribute `scale_override` with
`code:scale` pairs, e.g.
```
attr my_weatherstation scale_override temp_current:1 temp_current_external:1
```
Please open an issue with the `PRODUCT_ID` so the correction can be added for everyone.
