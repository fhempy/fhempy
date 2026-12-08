
# Tuya SmartLife
This module uses the official tuya library to communicate with all sort of tuya devices supported by SmartLife app.

## Installation
 1. Setup all your devices within the SmartLife app.
 2. Get the user code from the SmartLife app: Me > Settings (gear) > Account and Security > User Code.
 3. Define the tuya_smartlife_integration device in FHEM.
 4. Open the device in FHEMWEB and scan the QR code with the SmartLife app (+ > Scan) and confirm the login in the app.

That's it: fhempy notices the scan by itself, stores the login and creates all
devices of your SmartLife account. An expired QR code is replaced automatically.
If the login expires later, use `set tuya_smartlife_integration relogin` and scan
the new QR code. With a [notification center](../notifications/README.md) the
FHEMWEB bell tells you when this is needed, with a button to the device page.

## Usage
```
define tuya_smartlife_integration fhempy tuya_smartlife USERCODE
```

 - USERCODE: From the SmartLife app account settings page
 - The older form `define tuya_smartlife_integration fhempy tuya_smartlife setup USERCODE` still works.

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
