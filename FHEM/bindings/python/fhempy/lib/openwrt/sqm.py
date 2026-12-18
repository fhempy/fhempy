"""SQM (smart queue management, sqm-scripts with cake): keeps the internet
fast for everyone while one device downloads or uploads a lot (no lag in
video calls and games). The queues set up in LuCI (or GL.iNet) are read;
set sqm changes the first queue or makes one for the WAN port."""

from . import ui, uci
from .packages import install_script
from .router import RouterError

OWN = "fh_sqm"
INSTALL = install_script("sqm-scripts", optional=("luci-app-sqm",))
RESTART = "/etc/init.d/sqm enable; /etc/init.d/sqm restart"
STATUS = "echo '##fhempy sqm'; [ -x /etc/init.d/sqm ] && echo installed"


def queues(state):
    """{section: opts} of the sqm queues"""
    return {
        name: opts
        for name, opts in state.get("sqm", {}).items()
        if opts.get(".type") == "queue"
    }


def mbit(kbit):
    try:
        value = int(kbit) / 1000
    except (TypeError, ValueError):
        return 0
    return round(value, 1) if value % 1 else int(value)


def parse_mbit(value, what):
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        raise ValueError(f"{what}: Mbit/s, e.g. 95") from None
    if not 0.1 <= number <= 100000:
        raise ValueError(f"{what}: Mbit/s, e.g. 95")
    return int(number * 1000)


class SqmMixin:
    SETS = {
        "sqm": {
            "args": ["state"],
            "argsh": ["state", "download", "upload"],
            "options": "on,off",
            "help": "Smart queue management against lag while the line is busy: "
            "<code>sqm on download=90 upload=36</code> (Mbit/s, about 90 % of what "
            "the line really gives), <code>sqm off</code>.",
        },
        "sqm_install": {"help": "Install sqm-scripts on the router."},
    }
    HTML = ["sqm_html"]
    AFTER_UPDATE = ["sqm_readings"]

    def sqm_installed(self):
        return (self.sections.get("sqm") or "").strip() == "installed"

    def sqm_queue(self):
        """(section, opts) of the queue in use: the enabled one, else the first"""
        found = queues(self.uci)
        for name, opts in found.items():
            if opts.get("enabled") == "1":
                return name, opts
        return next(iter(found.items()), (None, {}))

    async def sqm_readings(self):
        name, opts = self.sqm_queue()
        if not name:
            await self.set_readings(sqm="off" if self.sqm_installed() else "missing")
            return
        await self.set_readings(
            sqm="on" if opts.get("enabled") == "1" else "off",
            sqm_download_mbit=mbit(opts.get("download")),
            sqm_upload_mbit=mbit(opts.get("upload")),
        )

    async def set_sqm_install(self, hash, params):
        try:
            await self.router.check(INSTALL, limit=600)
        except RouterError as err:
            return f"Failed: {err}"
        await self.refresh()
        return None

    async def set_sqm(self, hash, params):
        await self.ensure_state()
        if not self.sqm_installed():
            return "sqm-scripts are not installed: set sqm_install"
        on = params.get("state") != "off"
        name, opts = self.sqm_queue()
        batch = uci.Batch()
        try:
            download = (
                parse_mbit(params["download"], "download")
                if params.get("download")
                else None
            )
            upload = (
                parse_mbit(params["upload"], "upload") if params.get("upload") else None
            )
        except ValueError as err:
            return str(err)
        if on:
            if not (download or opts.get("download")) or not (
                upload or opts.get("upload")
            ):
                return "download= and upload= are needed (Mbit/s)"
            if not name:
                device = self.wan_device()
                if not device:
                    return "No WAN port found"
                name = OWN
                batch.section(
                    "sqm",
                    OWN,
                    "queue",
                    interface=device,
                    qdisc="cake",
                    script="piece_of_cake.qos",
                    linklayer="none",
                )
            batch.option("sqm", name, "enabled", True)
            if download:
                batch.option("sqm", name, "download", str(download))
            if upload:
                batch.option("sqm", name, "upload", str(upload))
        elif name:
            batch.option("sqm", name, "enabled", False)
        else:
            return None
        try:
            await self.apply(batch)
            await self.router.check(RESTART, limit=60)
        except (RouterError, uci.UciError) as err:
            return f"Failed: {err}"
        await self.refresh()
        await self.sqm_readings()
        return None

    def sqm_html(self):
        name = self.js_name()
        if not self.sqm_installed() and not queues(self.uci):
            return ui.card(
                "network",
                "Smart queue (SQM)",
                "No lag in video calls and games while someone downloads.",
                body=ui.button(
                    "Install SQM", f'owCmd({name},"sqm_install")', "primary"
                ),
            )
        section, opts = self.sqm_queue()
        enabled = opts.get("enabled") == "1"
        sub = (
            ui.meta(
                f"↓ {mbit(opts.get('download'))} Mbit/s",
                f"↑ {mbit(opts.get('upload'))} Mbit/s",
                ui.esc(opts.get("interface") or ""),
                ui.esc(opts.get("qdisc") or ""),
            )
            if section
            else "not set up yet"
        )
        form = ui.form(
            name,
            "sqm on",
            ui.field(
                "Download Mbit/s",
                ui.text_input(
                    "download",
                    str(mbit(opts.get("download")) or ""),
                    "90",
                    " inputmode=decimal",
                ),
            )
            + ui.field(
                "Upload Mbit/s",
                ui.text_input(
                    "upload",
                    str(mbit(opts.get("upload")) or ""),
                    "36",
                    " inputmode=decimal",
                ),
            ),
            "Save",
            note="About 90 % of what a speed test shows. More options: LuCI → "
            "Network → SQM QoS.",
        )
        return ui.card(
            "network",
            "Smart queue (SQM)",
            sub,
            side=ui.switch(
                enabled,
                f'owSwitch(this,{name},"sqm on","sqm off")',
                "SQM on/off",
            ),
            body=ui.add("Speeds", form, opened=not section),
        )
