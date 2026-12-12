#!/usr/bin/python3 -I
"""Root helper of the fhempy module wireguard_client.

fhempy runs as user fhem. A WireGuard interface, routes and NAT need root.
fhem may only run this helper with sudo, it knows a few fixed commands. The
WireGuard configuration is written by the helper itself from checked values
(keys, addresses, networks, endpoint). fhempy never passes config text or
commands: PostUp/PreUp lines of an imported configuration can't be used to
run something as root, the only PostUp lines are the fixed ones below.

Install it once as root, the device page shows the command:
    sudo python3 .../wireguard_client/helper.py install fhem
This installs wireguard-tools (and iptables if missing), copies the helper
to /usr/local/sbin (owned by root, fhem can't change it) and allows fhem to
run it with sudo without password.

Every tunnel has its own interface wgc<name> and systemd unit
wg-quick@wgc<name>, the VPN server of the module wireguard (wgfhempy) is
never touched.

Only the Python standard library is used, it runs with the system Python.
"""

import base64
import binascii
import ipaddress
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile

HELPER_VERSION = 1
INSTALL_PATH = "/usr/local/sbin/fhempy-wireguard-client"
SUDOERS_PATH = "/etc/sudoers.d/fhempy-wireguard-client"
CONFIG_DIR = "/etc/wireguard"
PACKAGES = {"wg": "wireguard-tools", "iptables": "iptables"}
INTERFACE = re.compile(r"^wgc[a-z0-9]{1,12}$")
USER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
IFNAME = re.compile(r"^[A-Za-z0-9_.-]{1,15}$")
HOSTNAME = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)
MAX_ADDRESSES = 4
MAX_DNS = 4
MAX_NETWORKS = 64
ENV = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "LANG": "C.UTF-8",
    "LC_ALL": "C.UTF-8",
    "DEBIAN_FRONTEND": "noninteractive",
}


class Invalid(Exception):
    pass


def run(args, **kwargs):
    # stdin may hold the sudo password line (NOPASSWD): never pass it on
    kwargs.setdefault("stdin", subprocess.DEVNULL)
    try:
        return subprocess.run(args, env=ENV, check=False, **kwargs)
    except OSError as err:
        # program missing (e.g. wg before the install)
        return subprocess.CompletedProcess(args, 127, str(err).encode(), b"")


def output(args):
    result = run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return result.returncode, result.stdout.decode("utf-8", "replace")


def has_systemd():
    return shutil.which("systemctl", path=ENV["PATH"]) is not None and (
        os.path.isdir("/run/systemd/system")
    )


def check_interface(name):
    name = str(name or "")
    if not INTERFACE.match(name):
        raise Invalid(f"invalid interface {name}")
    return name


def config_path(interface):
    return os.path.join(CONFIG_DIR, check_interface(interface) + ".conf")


def unit(interface):
    return "wg-quick@" + check_interface(interface)


def check_key(value, optional=False):
    """a WireGuard key: 32 bytes base64"""
    if optional and value in (None, ""):
        return None
    value = str(value or "")
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise Invalid("invalid key") from None
    if len(raw) != 32 or base64.b64encode(raw).decode() != value:
        raise Invalid("invalid key")
    return value


def check_list(values, maximum, what):
    if values is None:
        return []
    if not isinstance(values, list) or len(values) > maximum:
        raise Invalid(f"invalid {what}")
    return values


def check_networks(values, what="networks"):
    networks = []
    for value in check_list(values, MAX_NETWORKS, what):
        try:
            net = ipaddress.ip_network(str(value), strict=False)
        except ValueError:
            raise Invalid(f"invalid network {value}") from None
        if str(net) not in networks:
            networks.append(str(net))
    return networks


def check_int(value, low, high, what, optional=False):
    if optional and value in (None, ""):
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise Invalid(f"invalid {what}")
    if not low <= value <= high:
        raise Invalid(f"invalid {what}")
    return value


def check_endpoint_host(value):
    value = str(value or "")
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        pass
    if not HOSTNAME.match(value):
        raise Invalid("invalid endpoint")
    return value


def check_config(data):
    """the checked values of the configuration fhempy sends"""
    if not isinstance(data, dict):
        raise Invalid("configuration must be an object")
    addresses = []
    for value in check_list(data.get("addresses"), MAX_ADDRESSES, "addresses"):
        try:
            addresses.append(str(ipaddress.ip_interface(str(value))))
        except ValueError:
            raise Invalid(f"invalid address {value}") from None
    if not addresses:
        raise Invalid("an address is needed")
    dns = []
    for value in check_list(data.get("dns"), MAX_DNS, "dns"):
        try:
            dns.append(str(ipaddress.ip_address(str(value))))
        except ValueError:
            raise Invalid(f"invalid DNS server {value}") from None
    peer = data.get("peer")
    if not isinstance(peer, dict):
        raise Invalid("invalid peer")
    allowed = check_networks(peer.get("allowed_ips"), "allowed IPs")
    if not allowed:
        raise Invalid("no allowed IPs")
    share = data.get("share_network", False)
    if not isinstance(share, bool):
        raise Invalid("invalid share_network")
    return {
        "interface": check_interface(data.get("interface")),
        "private_key": check_key(data.get("private_key")),
        "addresses": addresses,
        "dns": dns,
        "mtu": check_int(data.get("mtu"), 576, 9000, "MTU", optional=True),
        "share_network": share,
        "remote_networks": check_networks(data.get("remote_networks")),
        "peer": {
            "public_key": check_key(peer.get("public_key")),
            "preshared_key": check_key(peer.get("preshared_key"), optional=True),
            "host": check_endpoint_host(peer.get("host")),
            "port": check_int(peer.get("port"), 1, 65535, "endpoint port"),
            "allowed_ips": allowed,
            "keepalive": check_int(
                peer.get("keepalive"), 0, 65535, "keepalive", optional=True
            ),
        },
    }


def default_interface():
    """network interface of the default route (the local network)"""
    code, out = output(["ip", "-4", "route", "show", "default"])
    if code == 0:
        for line in out.splitlines():
            words = line.split()
            if "dev" in words[:-1]:
                name = words[words.index("dev") + 1]
                if IFNAME.match(name) and not INTERFACE.match(name):
                    return name
    return None


def share_rules(action, config, lan):
    """devices of the local network reach the remote networks through this
    computer (it is their route), and the other side reaches the local
    network. NAT both ways: the other side needs no route to the local
    network, the local devices none back to the remote networks."""
    rules = [
        f"iptables -{action} FORWARD -i %i -j ACCEPT",
        f"iptables -{action} FORWARD -o %i -j ACCEPT",
        f"iptables -t nat -{action} POSTROUTING -o %i -j MASQUERADE",
    ]
    if lan:
        rules += [
            f"iptables -t nat -{action} POSTROUTING -s {net} -o {lan} -j MASQUERADE"
            for net in config["remote_networks"]
            if ipaddress.ip_network(net).version == 4
            and ipaddress.ip_network(net).prefixlen > 0
        ]
    rules.append(
        f"iptables -t mangle -{action} FORWARD -p tcp --tcp-flags SYN,RST SYN "
        "-j TCPMSS --clamp-mss-to-pmtu"
    )
    return rules


def endpoint(peer):
    host = peer["host"]
    if ":" in host:
        host = f"[{host}]"
    return f"{host}:{peer['port']}"


def render(config, lan=None, resolvconf=True):
    """wg-quick configuration, only from checked values"""
    peer = config["peer"]
    lines = [
        "# written by fhempy (module wireguard_client), changes are overwritten",
        "[Interface]",
        f"PrivateKey = {config['private_key']}",
        "Address = " + ", ".join(config["addresses"]),
    ]
    if config["dns"] and resolvconf:
        lines.append("DNS = " + ", ".join(config["dns"]))
    if config["mtu"]:
        lines.append(f"MTU = {config['mtu']}")
    if config["share_network"]:
        lines.append("PostUp = sysctl -q -w net.ipv4.ip_forward=1")
        lines += ["PostUp = " + r for r in share_rules("I", config, lan)]
        lines += ["PostDown = " + r for r in share_rules("D", config, lan)]
    lines += [
        "",
        "[Peer]",
        f"PublicKey = {peer['public_key']}",
    ]
    if peer["preshared_key"]:
        lines.append(f"PresharedKey = {peer['preshared_key']}")
    lines += [
        f"Endpoint = {endpoint(peer)}",
        "AllowedIPs = " + ", ".join(peer["allowed_ips"]),
    ]
    if peer["keepalive"]:
        lines.append(f"PersistentKeepalive = {peer['keepalive']}")
    return "\n".join(lines) + "\n"


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def write_private(path, text):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".fhempy")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def interface_up(interface):
    return output(["wg", "show", interface])[0] == 0


def start(interface, restart):
    if has_systemd():
        run(["systemctl", "enable", "--quiet", unit(interface)])
        action = "restart" if restart else "start"
        return run(["systemctl", action, unit(interface)]).returncode
    if restart and interface_up(interface):
        run(["wg-quick", "down", interface], stderr=subprocess.DEVNULL)
    return run(["wg-quick", "up", interface]).returncode


def stop(interface):
    if has_systemd():
        run(["systemctl", "disable", "--quiet", unit(interface)])
        run(["systemctl", "stop", unit(interface)])
    if interface_up(interface):
        run(["wg-quick", "down", interface])
    return 0


def tools_missing():
    return [t for t in PACKAGES if shutil.which(t, path=ENV["PATH"]) is None]


def cmd_apply(stdin):
    """writes the configuration and (re)starts the tunnel"""
    try:
        config = check_config(json.loads(stdin.read() or "null"))
    except (Invalid, ValueError) as exc:
        sys.exit(f"invalid configuration: {exc}")
    missing = tools_missing()
    if missing:
        sys.exit(f"{', '.join(missing)} missing, run the install command again")
    resolvconf = shutil.which("resolvconf", path=ENV["PATH"]) is not None
    if config["dns"] and not resolvconf:
        print("DNS of the tunnel ignored: resolvconf is not installed")
    interface = config["interface"]
    path = config_path(interface)
    old = read(path)
    new = render(config, default_interface(), resolvconf)
    write_private(path, new)
    if interface_up(interface) and old == new:
        return 0
    return start(interface, restart=interface_up(interface))


def cmd_status(interface):
    """wg show dump of the interface, exit code 3 if it isn't running"""
    code, out = output(["wg", "show", check_interface(interface), "dump"])
    if code != 0:
        print("not running")
        return 3
    print(out, end="")
    return 0


def cmd_connect(interface):
    """(re)starts the tunnel, it resolves the endpoint name again"""
    if not os.path.exists(config_path(interface)):
        sys.exit("no configuration, import one first")
    return start(interface, restart=True)


def cmd_disconnect(interface):
    """stops the tunnel, also after a reboot"""
    check_interface(interface)
    return stop(interface)


def cmd_remove(interface):
    stop(interface)
    try:
        os.remove(config_path(interface))
    except FileNotFoundError:
        pass
    return 0


def install_packages():
    missing = [PACKAGES[t] for t in tools_missing()]
    if not missing:
        return
    if shutil.which("apt-get", path=ENV["PATH"]) is None:
        sys.exit("please install " + " ".join(missing) + " first")
    print("Installing " + " ".join(missing) + " ...")
    run(["apt-get", "-q", "update"], stdout=subprocess.DEVNULL)
    if run(["apt-get", "-y", "-q", "install"] + missing).returncode != 0:
        sys.exit("apt-get install " + " ".join(missing) + " failed")


def cmd_install(user):
    if not USER.match(user):
        sys.exit(f"invalid user name {user}")
    try:
        user = pwd.getpwnam(user).pw_name
    except KeyError:
        sys.exit(f"user {user} does not exist")
    install_packages()
    source = os.path.realpath(__file__)
    if source != INSTALL_PATH:
        tmp = INSTALL_PATH + ".new"
        shutil.copyfile(source, tmp)
        os.chown(tmp, 0, 0)
        os.chmod(tmp, 0o700)
        os.replace(tmp, INSTALL_PATH)
    line = f"{user} ALL=(root) NOPASSWD: {INSTALL_PATH}\n"
    fd, tmp = tempfile.mkstemp(dir="/etc/sudoers.d", prefix=".fhempy")
    with os.fdopen(fd, "w") as f:
        f.write(line)
    os.chmod(tmp, 0o440)
    if run(["visudo", "-cqf", tmp]).returncode != 0:
        os.remove(tmp)
        sys.exit("visudo rejected the sudoers line, nothing changed")
    os.replace(tmp, SUDOERS_PATH)
    print(f"Installed {INSTALL_PATH}, {user} may run it with sudo.")
    return 0


def own_interfaces():
    try:
        names = os.listdir(CONFIG_DIR)
    except OSError:
        return []
    return [
        n[: -len(".conf")]
        for n in names
        if n.endswith(".conf") and INTERFACE.match(n[: -len(".conf")])
    ]


def cmd_uninstall():
    for interface in own_interfaces():
        cmd_remove(interface)
    for path in (SUDOERS_PATH, INSTALL_PATH):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    print("Removed the WireGuard tunnels of fhempy and the helper.")
    return 0


def main(argv):
    if not argv:
        sys.exit(
            "usage: version|apply|status IF|connect IF|disconnect IF|"
            "remove IF|install USER|uninstall"
        )
    cmd, args = argv[0], argv[1:]
    if cmd == "version":
        print(HELPER_VERSION)
        return 0
    if os.geteuid() != 0:
        sys.exit("must run as root (sudo)")
    per_interface = {
        "status": cmd_status,
        "connect": cmd_connect,
        "disconnect": cmd_disconnect,
        "remove": cmd_remove,
    }
    try:
        if cmd == "apply" and not args:
            return cmd_apply(sys.stdin)
        if cmd == "uninstall" and not args:
            return cmd_uninstall()
        if cmd in per_interface and len(args) == 1:
            return per_interface[cmd](args[0])
        if cmd == "install" and len(args) == 1:
            return cmd_install(args[0])
    except Invalid as exc:
        sys.exit(str(exc))
    sys.exit(f"unknown command {' '.join(argv)}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
