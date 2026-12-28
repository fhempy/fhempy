"""Fast JSON in FHEM: FHEM decodes every fhempy message with JSON. Without
Cpanel::JSON::XS (or JSON::XS) BindingsIo uses the pure Perl JSON::PP, which
is about 50 times slower (a readings message and its reply: 87 us instead of
1.8 us on a PC, large answers like the device catalog took 1-1.5 s instead
of 80 ms on a Raspberry Pi 2).

The doctor shows a finding for every BindingsIo device which uses JSON::PP
and installs the Debian package with one click, if fhempy runs on the FHEM
computer and may run apt-get (root or sudo without password). Otherwise it
shows the command to run.
"""

import asyncio
import os
import shutil

PACKAGE = "libcpanel-json-xs-perl"
MANUAL_COMMAND = f"sudo apt install {PACKAGE}"
INSTALL_TIMEOUT = 600

# BindingsIo picks its JSON module when it is loaded: reload it and give the
# BindingsIo devices the new one. The reload runs after this command finished
# (it runs inside BindingsIo), without a "Subroutine X redefined" warning per
# sub, like the reload after a fhempy update (fhem_modules).
RELOAD_PERL = (
    "InternalTimer(gettimeofday() + 0.1, sub { my $warn = $SIG{__WARN__};"
    " local $SIG{__WARN__} = sub { return if ($_[0] =~ m/^Subroutine \\S+ redefined/);"
    " $warn->(@_) if (ref($warn) eq 'CODE') };"
    " my $err = CommandReload(undef, '10_BindingsIo');"
    ' Log3(undef, 1, "fhempy: reload of 10_BindingsIo failed: $err") if ($err);'
    " $defs{$_}{JSON_BACKEND} = $main::json_backend"
    " foreach (grep { ($defs{$_}{TYPE} // '') eq 'BindingsIo' } keys %defs);"
    " }, undef); 'reload'"
)
# the JSON module BindingsIo uses now
BACKEND_PERL = "$main::json_backend // ''"
RELOAD_WAIT = 2

TEXTS = {
    "DE": {
        "title": "FHEM verarbeitet fhempy-Nachrichten langsam",
        "detail": "{d} nutzt JSON::PP (reines Perl)",
        "help": (
            "FHEM liest jede Nachricht von fhempy mit JSON. Ohne das Perl-Paket "
            "Cpanel::JSON::XS braucht das etwa 50-mal so lange, bei vielen "
            "Geräten bremst das ganz FHEM. Ein Klick installiert es "
            "({p}), danach läuft es sofort ohne Neustart."
        ),
        "help_manual": (
            "FHEM liest jede Nachricht von fhempy mit JSON. Ohne das Perl-Paket "
            "Cpanel::JSON::XS braucht das etwa 50-mal so lange, bei vielen "
            "Geräten bremst das ganz FHEM. Auf dem FHEM-Rechner im Terminal "
            "ausführen: {c}, danach FHEM neu starten."
        ),
        "no_apt": "apt-get gibt es hier nicht. Bitte {p} von Hand installieren.",
        "failed": (
            "Die Installation hat nicht geklappt ({e}). Bitte im Terminal "
            "ausführen: {c}, danach hier nochmal klicken."
        ),
        "reload_failed": "Installiert, aber BindingsIo neu laden ging nicht: {e}",
        "running": "Wird installiert, das kann ein paar Minuten dauern …",
    },
    "EN": {
        "title": "FHEM handles fhempy messages slowly",
        "detail": "{d} uses JSON::PP (pure Perl)",
        "help": (
            "FHEM reads every message of fhempy with JSON. Without the Perl "
            "package Cpanel::JSON::XS that takes about 50 times as long, with "
            "many devices it slows down all of FHEM. One click installs it "
            "({p}), it is used right away without a restart."
        ),
        "help_manual": (
            "FHEM reads every message of fhempy with JSON. Without the Perl "
            "package Cpanel::JSON::XS that takes about 50 times as long, with "
            "many devices it slows down all of FHEM. Run this in a terminal on "
            "the FHEM computer: {c}, then restart FHEM."
        ),
        "no_apt": "apt-get isn't available here. Please install {p} by hand.",
        "failed": (
            "The installation didn't work ({e}). Please run this in a "
            "terminal: {c}, then click here again."
        ),
        "reload_failed": "Installed, but reloading BindingsIo failed: {e}",
        "running": "Installing, this can take a few minutes …",
    },
}


def text(lang, key, **values):
    return TEXTS.get(lang, TEXTS["EN"])[key].format(**values)


def slow_devices(data):
    """BindingsIo devices with JSON::PP from the doctor's FHEM data"""
    slow = data.get("json_slow")
    if not isinstance(slow, list):
        return []
    return sorted(str(name) for name in slow if name)


def findings(data, lang="EN", running=False, error=""):
    """data: {json_slow: [BindingsIo names], json_local: 1 if fhempy runs on
    the FHEM computer (local BindingsIo)}, running: the installation runs,
    error: text of the last failed installation"""
    slow = slow_devices(data)
    if not slow:
        return []
    local = bool(data.get("json_local"))
    detail = text(lang, "detail", d=", ".join(slow))
    if running:
        detail += ". " + text(lang, "running")
    elif error:
        detail += ". " + error
    if running:
        help_ = text(lang, "help", p=PACKAGE)
        fixes = []
    elif local:
        help_ = text(lang, "help", p=PACKAGE)
        fixes = [{"fix": "json_xs", "label": "jsonXs"}]
    else:
        help_ = text(lang, "help_manual", c=MANUAL_COMMAND)
        fixes = []
    return [
        {
            "id": "json",
            "level": "warning",
            "kind": "json",
            "title": text(lang, "title"),
            "detail": detail,
            "help": help_,
            "fixes": fixes,
        }
    ]


def install_command(is_root=None, which=shutil.which):
    """apt-get command line which installs the package, None without apt-get
    or a way to run it as root"""
    if which("apt-get") is None:
        return None
    if is_root is None:
        is_root = os.geteuid() == 0
    apt = [
        "apt-get",
        "install",
        "-y",
        "-q",
        "-o",
        "DPkg::Lock::Timeout=120",
        PACKAGE,
    ]
    if is_root:
        return apt
    sudo = which("sudo")
    if sudo is None:
        return None
    # -n: never ask for a password, fails if sudo needs one
    return [sudo, "-n", *apt]


def _last_line(output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return lines[-1][:200] if lines else ""


async def install(command):
    """Runs the install command, returns the error text ("" if it worked)"""
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    try:
        proc = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env,
        )
    except OSError as error:
        return str(error)
    try:
        output, _ = await asyncio.wait_for(proc.communicate(), INSTALL_TIMEOUT)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return "timeout"
    if proc.returncode != 0:
        return _last_line(output.decode(errors="replace")) or (
            f"exit code {proc.returncode}"
        )
    return ""
