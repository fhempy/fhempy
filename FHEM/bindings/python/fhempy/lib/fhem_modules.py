"""Install the FHEM modules (.pm files) of the running fhempy version in FHEM.

The module installer of FHEMWEB (www/fhempy) is installed the same way.

The files are taken from the GitHub tag of the running version and sent through
the websocket, therefore it also works when fhempy runs on another host.
FHEM writes them, updates its controls file for FHEM update and reloads the
loaded modules, so neither FHEM update nor a FHEM restart is needed.
"""
import base64
import hashlib
import logging

from packaging.version import InvalidVersion, Version

from . import fhem, utils
from .version import __version__

logger = logging.getLogger(__name__)

RAW_URL = "https://raw.githubusercontent.com/fhempy/fhempy/v{version}/{path}"
CONTROLS_FILE = "controls_pythonbinding.txt"
# argument of FHEM update which works without fhempy as FHEM update source
CONTROLS_URL = "https://raw.githubusercontent.com/fhempy/fhempy/master/" + CONTROLS_FILE
# for users whose FHEM modules are too old because the installation failed
UPDATE_HINT = f"run 'update all {CONTROLS_URL}' and restart FHEM"
VERSION_KEY = "fhempy_modules_version"
# commands with this name are handled by BindingsIo outside of device functions
COMMAND_NAME = "fhempy_modules"

STORED_VERSION_CMD = (
    "my ($err, $ver) = getKeyValue('" + VERSION_KEY + "');; defined($ver) ? $ver : ''"
)


MISSING_FILES_CMD = (
    "my $mp = $main::attr{global}{modpath};; my @missing;; "
    "if (open(my $fh, '<', $mp.'/FHEM/" + CONTROLS_FILE + "')) { "
    "while (my $line = <$fh>) { my @p = split(' ', $line);; "
    "next if (@p != 4 || $p[0] ne 'UPD');; "
    # unreadable files (mode 000 written by fhempy 2.10.2 - 2.11.0) count as missing
    "my @st = CORE::stat($mp.'/'.$p[3]);; "
    "push @missing, $p[3] if (!@st || !($st[2] & 0400));; } "
    "close($fh);; } join(' ', @missing)"
)


def perl_list(entries):
    """Perl list for foreach: Perl rejects an empty "foreach my $x ()" with a
    syntax error, an empty anonymous array is a valid empty list."""
    return "@{[" + entries + "]}"


def hashes_command(paths):
    """Perl code which returns "path sha256 path sha256 ..." of the readable
    files in FHEM, so only changed files are sent."""
    entries = ",".join("'" + path + "'" for path in paths if valid_path(path))
    return (
        "require Digest::SHA;; my $mp = $main::attr{global}{modpath};; my @out;; "
        "foreach my $p (" + perl_list(entries) + ") { "
        # unreadable files (mode 000) are sent again, FHEM then fixes the mode
        "my @st = CORE::stat($mp.'/'.$p);; next if (!@st || !($st[2] & 0400));; "
        "open(my $fh, '<:raw', $mp.'/'.$p) or next;; "
        "my $data = do { local $/;; <$fh> };; close($fh);; "
        "push @out, $p, Digest::SHA::sha256_hex(defined($data) ? $data : '');; } "
        "join(' ', @out)"
    )


def parse_hashes(result):
    parts = str(result or "").split()
    if len(parts) % 2:
        return {}
    return dict(zip(parts[::2], parts[1::2]))


def changed_files(files, hashes):
    """Only files which differ from the ones in FHEM."""
    return {
        path: content
        for path, content in files.items()
        if hashlib.sha256(content).hexdigest() != hashes.get(path)
    }


def valid_path(path):
    """Only files of the FHEM directory and the module installer of FHEMWEB."""
    return (
        path.startswith(("FHEM/", "www/fhempy/"))
        and ".." not in path.split("/")
        and "\\" not in path
        and "'" not in path
    )


def controls_files(controls):
    """Files listed in the controls file, limited to the FHEM directory and the
    module installer of FHEMWEB (www/fhempy)."""
    files = []
    for line in controls.splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[0] != "UPD":
            continue
        path = parts[3]
        if not valid_path(path):
            logger.warning("Ignore unexpected file in controls file: %s", path)
            continue
        files.append(path)
    return files


def needs_install(installed, running):
    """Only install newer modules, a newer fhempy might run on another host."""
    if not installed:
        return True
    try:
        return Version(running) > Version(installed)
    except InvalidVersion:
        return installed != running


async def download(version, only=None):
    """Files of the controls file at the tag of version, only=paths limits it to
    these files (without the controls file)."""
    # urllib in a thread, aiohttp would cost ~16 MB RAM just for this download
    files = {}

    async def get(path):
        return await utils.http_get(
            RAW_URL.format(version=version, path=path), timeout=60
        )

    controls = await get(CONTROLS_FILE)
    for path in controls_files(controls.decode("utf-8")):
        if only is None or path in only:
            files[path] = await get(path)
    if only is None:
        # write the controls file last, FHEM update relies on it
        files["FHEM/" + CONTROLS_FILE] = controls
    return files


def install_command(version, files):
    """Perl code which writes the changed files and reloads the loaded modules.

    It runs in BindingsIo_processCommand, $hash is the BindingsIo device.
    Only perl code is used, it works with every BindingsIo version.
    """
    entries = ",".join(
        "['" + path + "','" + base64.b64encode(content).decode("ascii") + "']"
        for path, content in files.items()
    )
    return (
        "do { require MIME::Base64;; require File::Basename;; require File::Path;; "
        "my $version = " + fhem.perlString(version) + ";; "
        "my $modpath = $main::attr{global}{modpath};; "
        "my (@changed, @errors);; "
        "foreach my $entry (" + perl_list(entries) + ") { "
        "  my ($path, $data) = @$entry;; "
        "  last if (@errors);; "
        "  my $content = MIME::Base64::decode_base64($data);; "
        "  my $file = $modpath.'/'.$path;; "
        # CORE::stat, other FHEM modules might import File::stat into main
        "  my @stat = CORE::stat($file);; "
        # an unreadable file (mode 000) gets the mode of a new file
        "  my $mode = @stat && ($stat[2] & 0400) ? $stat[2] & 07777 : undef;; "
        "  my $old;; "
        "  if (open(my $in, '<:raw', $file)) { local $/;; $old = <$in>;; close($in);; } "
        "  next if (defined($mode) && defined($old) && $old eq $content);; "
        "  File::Path::make_path(File::Basename::dirname($file));; "
        "  my $tmp = $file.'.fhempy_new';; "
        "  my $out;; "
        "  if (!open($out, '>:raw', $tmp)) { push @errors, \"$path: $!\";; next;; } "
        "  my $written = print {$out} $content;; "
        "  if (!close($out) || !$written) { push @errors, \"$path: $!\";; unlink($tmp);; next;; } "
        # a new file gets the mode of FHEM's own files (e.g. 0744 or 0644)
        "  my @ref = CORE::stat($modpath.'/'.($path =~ m{^www/} "
        "    ? 'www/pgm2/fhemweb.js' : 'FHEM/98_update.pm'));; "
        "  chmod(defined($mode) ? $mode : ($path =~ m{/bin/} ? 0755 "
        "    : (@ref && ($ref[2] & 0400) ? $ref[2] & 0777 : 0644)), $tmp);; "
        "  if (!rename($tmp, $file)) { push @errors, \"$path: $!\";; unlink($tmp);; next;; } "
        "  push @changed, $path;; "
        "} "
        "my @reload = map { m{^FHEM/(\\d\\d_(\\w+))\\.pm$} && $main::modules{$2} "
        "  && $main::modules{$2}{LOADED} ? ($1) : () } @changed;; "
        "if (@errors) { "
        "  Log3 $hash, 1, \"BindingsIo ($hash->{NAME}): failed to install FHEM modules of \""
        "    .\"fhempy $version: \".join(', ', @errors);; "
        "  readingsSingleUpdate($hash, 'update_status', 'failed: FHEM modules of fhempy '"
        "    .$version.' not installed: '.join(', ', @errors), 1);; "
        "} else { "
        "  setKeyValue('" + VERSION_KEY + "', $version);; "
        "  if (@changed) { "
        "    Log3 $hash, 3, \"BindingsIo ($hash->{NAME}): installed FHEM modules of fhempy \""
        "      .\"$version: \".join(', ', @changed);; "
        "    readingsSingleUpdate($hash, 'update_status', 'finished, fhempy '.$version"
        "      .' running, FHEM modules updated', 1);; "
        "  } "
        "} "
        # reload after this command finished, BindingsIo itself might be reloaded
        # reloading a loaded module redefines all of its subs, Perl warns once
        # per sub ("Subroutine X redefined") and fhem_doctor listed ~50 warnings
        "InternalTimer(gettimeofday() + 1, sub { my $warn = $SIG{__WARN__};; "
        "local $SIG{__WARN__} = sub { return if ($_[0] =~ m/^Subroutine \\S+ redefined/);; "
        "$warn->(@_) if (ref($warn) eq 'CODE');; };; foreach my $module (@reload) { "
        "  my $ret = CommandReload(undef, $module);; "
        "  Log3 undef, 1, \"fhempy: reload of $module failed: $ret\" if ($ret);; "
        "} }, undef) if (@reload);; "
        "join(',', @changed).(@errors ? ' errors: '.join(', ', @errors) : '');; "
        "}"
    )


async def install():
    """Install the FHEM modules of the running version if FHEM has older ones."""
    try:
        installed = await fhem.sendCommandName(
            COMMAND_NAME, STORED_VERSION_CMD, label="installed FHEM modules version"
        )
        if not needs_install(installed, __version__):
            await restore_missing(installed)
            return
        logger.info("Install FHEM modules of fhempy %s", __version__)
        try:
            files = await download(__version__)
        except Exception as error:
            # e.g. development versions without a tag
            logger.warning(
                "Couldn't download FHEM modules of fhempy %s: %s", __version__, error
            )
            return
        # FHEM evaluates the command synchronously: sending every file (~1 MB)
        # froze FHEM and the event loop for many seconds on a Raspberry Pi
        hashes = parse_hashes(
            await fhem.sendCommandName(
                COMMAND_NAME,
                hashes_command(list(files)),
                label="checksums of FHEM modules",
            )
        )
        files = changed_files(files, hashes)
        ret = await fhem.sendCommandName(
            COMMAND_NAME,
            install_command(__version__, files),
            label="install FHEM modules",
        )
        logger.info("FHEM modules installed: %s", ret or "no changes")
    except Exception:
        logger.exception("Failed to install FHEM modules")


async def restore_missing(version):
    """Files of the controls file which are missing in FHEM (e.g. deleted by
    mistake) are installed again from the tag of the installed version."""
    result = await fhem.sendCommandName(
        COMMAND_NAME, MISSING_FILES_CMD, label="check for missing FHEM files"
    )
    missing = [path for path in str(result or "").split() if valid_path(path)]
    if not missing:
        return
    logger.warning("FHEM files of fhempy are missing: %s", ", ".join(missing))
    try:
        files = await download(version, only=set(missing))
    except Exception as error:
        logger.warning("Couldn't download the missing FHEM files: %s", error)
        return
    ret = await fhem.sendCommandName(
        COMMAND_NAME, install_command(version, files), label="install FHEM modules"
    )
    logger.info("Missing FHEM files installed again: %s", ret or "none")
