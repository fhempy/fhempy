# fhempy with Docker

Running FHEM in Docker? There are two ways:

**Separate containers (recommended)**: [fhempy-docker](https://github.com/fhem/fhempy-docker) provides a ready-made image per module, e.g. `ghcr.io/fhem/fhempy-docker-<modulename>:latest`. System packages and security updates come with the image, nothing is installed into a running container. Start the container in the same network as FHEM and connect it with `define fhempy_peer_<modulename> BindingsIo fhempy-<modulename>:15733 fhempy`.

**Directly in the FHEM container** (e.g. [fhem-docker](https://github.com/fhem/fhem-docker)): fine for modules which only need Python packages (most cloud and network modules). fhempy creates its own Python environment in `.fhempy` of the FHEM directory, so keep that directory on a volume. Modules which need system packages (`apt install ...`) should use a separate container: packages installed into a running container are lost when it is recreated and don't get updates with the image.

For Bluetooth and Matter (both ways):
- Bluetooth: BlueZ runs on the host, the container needs `network_mode: host` and the host's D-Bus socket (`/run/dbus:/run/dbus:ro`)
- Matter: `network_mode: host` with IPv6, for Bluetooth commissioning also `cap_add: [NET_ADMIN, NET_RAW]`. Node.js is installed automatically, no D-Bus or Avahi needed.

[← Back to the README](../README.md)
