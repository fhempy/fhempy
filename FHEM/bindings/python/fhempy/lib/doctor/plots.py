"""Plots (SVG) without any data and FileLogs which write nothing any more.

FHEM tells which regular expressions a plot looks for in which FileLog (its
own parser of the .gplot file), the log files are read here in a thread, so
FHEM isn't blocked by big files. A plot is only listed when it is certain
that nothing matches. Everything which can't be checked is left out: DbLog,
Perl in plotReplace, a fixed start date, log files of another computer, logs
which are only a few days old, more than MAX_BYTES to read.

A FileLog tells itself when it wrote the last line (reading linesInTheFile).
After a change of the file (%m) that is only the time of the change, then the
files tell.
"""

import datetime
import os
import re
import time
import warnings

from .. import fhem

# plots asked from FHEM with one command (it reads their .gplot files)
BATCH = 20
CHUNK = 256 * 1024
# log files read per check, plots not decided until then are left out
MAX_BYTES = 300 * 1024 * 1024
# pause after every chunk: other threads of a Raspberry Pi want to run
PAUSE = 0.01
# a log which is younger says nothing, the device may just be quiet
MIN_LOG_DAYS = 7
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?=[_ ])")
# date wildcards in the name of a log file
WILDCARDS = {"%Y": r"\d{4}", "%j": r"\d{3}"}
# placeholders of the .gplot file which weren't replaced
PLACEHOLDER_RE = re.compile(r"<\w+>|%\w+%")
YEARS_RE = re.compile(r"^(\d*)years?$")


def command(names):
    """Perl command: what the plots read"""
    devices = ",".join(fhem.perlString(n) for n in names)
    return (
        "use Cwd (); my %r; if (defined(&SVG_readgplotfile)) {"
        " foreach my $d (" + devices + ") { my $h = $defs{$d};"
        " next if (!$h || $h->{TYPE} ne 'SVG');"
        " my $l = $defs{$h->{LOGDEVICE} // ''};"
        " next if (!$l || $l->{TYPE} ne 'FileLog');"
        " next if (AttrVal($d, 'plotReplace', '') =~ /\\{/);"
        " my @s = eval { SVG_readgplotfile($d,"
        " \"$main::FW_gplotdir/$h->{GPLOTFILE}.gplot\", 'SVG') };"
        " next if (!$s[3] || !$s[3]{src});"
        " $r{$d} = {DEF => $h->{DEF}, file => $h->{LOGFILE},"
        " attrs => {map { $_ => AttrVal($d, $_, '') }"
        " qw(fixedrange fixedoffset startDate)},"
        " src => {map { my $n = $_; my $f = $defs{$n} // {};"
        " my $c = $f->{currentlogfile} // '';"
        " $n => {type => ($f->{TYPE} // ''), arg => $s[3]{src}{$n}{arg},"
        " logfile => ($f->{logfile} // ''), current => $c,"
        " size => ($c ne '' ? (-s $c) : undef),"
        " reformat => AttrVal($n, 'reformatFn', ''),"
        " archive => AttrVal($n, 'archivedir', '')} } keys %{$s[3]{src}}}} } }"
        " to_json({cwd => Cwd::getcwd(), plots => \\%r})"
    )


def filelog_command(names):
    """Perl command: when the FileLogs wrote and where their files are"""
    devices = ",".join(fhem.perlString(n) for n in names)
    return (
        "use Cwd (); my %r; foreach my $d (" + devices + ") {"
        " my $h = $defs{$d};"
        " next if (!$h || $h->{TYPE} ne 'FileLog' || $h->{READONLY});"
        " my $c = $h->{currentlogfile} // '';"
        " $r{$d} = {DEF => $h->{DEF}, logfile => ($h->{logfile} // ''),"
        " current => $c, size => ($c ne '' ? (-s $c) : undef),"
        " archive => AttrVal($d, 'archivedir', ''),"
        " lines => ReadingsVal($d, 'linesInTheFile', 0),"
        " time => ReadingsTimestamp($d, 'linesInTheFile', '')} }"
        " to_json({cwd => Cwd::getcwd(), logs => \\%r})"
    )


def last_written(log, cwd):
    """(time of the last line, whether there is any line); without a line the
    age of the oldest file. None: not known"""
    if str(log.get("lines")).isdigit() and int(log["lines"]) > 0:
        return (log["time"], True) if log.get("time") else None
    files = log_files(log, "CURRENT", cwd)
    if not files:
        return None
    stats = [os.stat(f) for f in files]
    written = [s.st_mtime for s in stats if s.st_size]
    last = max(written) if written else min(s.st_mtime for s in stats)
    return (
        datetime.datetime.fromtimestamp(last).strftime("%Y-%m-%d %H:%M:%S"),
        bool(written),
    )


def quiet_logs(data, days, now=None):
    """{name: {DEF, last, written}} of the FileLogs without a new line for
    days. data: answer of filelog_command(); blocking, runs in a thread"""
    now = now or datetime.datetime.now()
    limit = (now - datetime.timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    found = {}
    for name, log in sorted(data["logs"].items()):
        try:
            last = last_written(log, data["cwd"])
        except OSError:
            continue
        if last and last[0] < limit:
            found[name] = {"DEF": log["DEF"], "last": last[0], "written": last[1]}
    return found


def patterns(arg):
    """compiled regular expressions of the columns ("4:lamp.temp:0:"), None
    when one of them can't be checked"""
    result = []
    for spec in str(arg or "").split():
        fields = spec.split(":", 3)
        regexp = fields[1] if len(fields) > 1 else ""
        if PLACEHOLDER_RE.search(regexp) or "[:" in regexp:
            return None
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                result.append(re.compile(regexp))
        except (re.error, Warning, OverflowError, RecursionError):
            return None
    return result or None


def name_regexp(name):
    """regular expression for the names of the log files, e.g. x-%Y-%m.log"""
    parts = re.split(r"(%[A-Za-z])", name)
    return re.compile(
        "".join(
            WILDCARDS.get(p, r"\d{1,2}")
            if re.fullmatch("%[A-Za-z]", p)
            else re.escape(p)
            for p in parts
        )
    )


def log_files(source, file, cwd):
    """paths of the log files a plot can show, None: not readable here (e.g.
    FHEM runs on another computer)"""
    current = os.path.join(cwd, source["current"])
    folder = os.path.dirname(current)
    if not source["current"] or not os.path.isdir(folder):
        return None
    size = source.get("size")
    try:
        # the same file as FHEM sees (it may have grown meanwhile)
        if size is not None and os.path.getsize(current) < int(size):
            return None
        if size is None and os.path.exists(current):
            return None
    except OSError:
        return None
    folders = [folder]
    if source.get("archive"):
        folders.append(os.path.join(cwd, source["archive"]))
    if file not in ("CURRENT", "-", ""):
        wanted = re.compile(re.escape(os.path.basename(file)))
    else:
        wanted = name_regexp(os.path.basename(source["logfile"]))
    found = {current} if file in ("CURRENT", "-", "") and size is not None else set()
    for path in folders:
        try:
            names = os.listdir(path)
        except OSError:
            # an archive which can't be read may hold the data
            return None
        found |= {os.path.join(path, n) for n in names if wanted.fullmatch(n)}
    return sorted(found, key=os.path.getmtime, reverse=True)


def shown_since(attrs, days, now):
    """first day (YYYY-MM-DD) which counts, None: can't be told"""
    if attrs.get("fixedoffset") or attrs.get("startDate"):
        return None
    fixed = str(attrs.get("fixedrange") or "").split()
    if fixed:
        if len(fixed) > 1 or not re.match(
            r"^\d*(hour|qday|day|week|month|year)", fixed[0]
        ):
            return None
        years = YEARS_RE.match(fixed[0])
        if years:
            days = max(days, 366 * int(years.group(1) or 1))
        many = re.match(r"^(\d+)days?$", fixed[0])
        if many:
            days = max(days, int(many.group(1)))
    return (now - datetime.timedelta(days=days)).strftime("%Y-%m-%d")


def lines_backwards(handle, budget):
    """lines of a file, the newest first, in lists; None: budget used up"""
    end = handle.seek(0, os.SEEK_END)
    rest = b""
    while end > 0:
        start = max(0, end - CHUNK)
        if budget["left"] < end - start:
            yield None
            return
        budget["left"] -= end - start
        handle.seek(start)
        data = handle.read(end - start) + rest
        end = start
        if start > 0:
            rest, newline, data = data.partition(b"\n")
            if not newline:
                # a line longer than a chunk
                continue
        yield data.decode("utf-8", "replace").splitlines()[::-1]
        time.sleep(PAUSE)


def _drop_found(line, pending):
    """removes the plots which show this line"""
    day = line[:10]
    for name, plot in list(pending.items()):
        if day >= plot["since"] and any(r.search(line) for r in plot["res"]):
            del pending[name]


def _too_old(line, pending):
    """whether this line and all before it count for no plot"""
    return bool(DATE_RE.match(line)) and all(
        line[:10] < p["since"] for p in pending.values()
    )


def search(path, pending, budget):
    """removes the plots with data from pending ({name: {since, res}}).
    Returns False when the file couldn't be read to the end"""
    with open(path, "rb") as handle:
        for lines in lines_backwards(handle, budget):
            if lines is None:
                return False
            for line in lines:
                _drop_found(line, pending)
                if not pending:
                    return True
            if lines and _too_old(lines[-1], pending):
                return True
    return True


def first_day(path):
    """day of the first line, None if it has no date (attr outputFormat)"""
    with open(path, "rb") as handle:
        line = handle.readline(1000).decode("utf-8", "replace")
    if not line:
        return time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(path)))
    match = DATE_RE.match(line)
    return match.group(0) if match else None


def _plan(plot, cwd, days, now):
    """{files: patterns} of a plot, None when it can't be checked"""
    fixed_file = plot["file"] not in ("CURRENT", "-", "")
    since = "" if fixed_file else shown_since(plot.get("attrs") or {}, days, now)
    if since is None:
        return None
    young = (now - datetime.timedelta(days=MIN_LOG_DAYS)).strftime("%Y-%m-%d")
    jobs = []
    for source in plot["src"].values():
        res = patterns(source["arg"])
        if source["type"] != "FileLog" or source.get("reformat") or res is None:
            return None
        files = log_files(source, plot["file"], cwd)
        if files is None:
            return None
        days_of_files = [first_day(f) for f in files]
        if None in days_of_files or (files and min(days_of_files) > young):
            return None
        jobs += [(f, res) for f in files]
    return {"since": since, "jobs": jobs}


def _plans(data, days, now):
    plans = {}
    for name, plot in data["plots"].items():
        try:
            plan = _plan(plot, data["cwd"], days, now) if plot.get("src") else None
        except OSError:
            # e.g. a log file deleted meanwhile
            plan = None
        if plan is not None:
            plans[name] = plan
    return plans


def _by_file(plans):
    """{path: {plot: {since, res}}}, every file is read once for all plots"""
    files = {}
    for name, plan in plans.items():
        for path, res in plan["jobs"]:
            job = files.setdefault(path, {}).setdefault(
                name, {"since": plan["since"], "res": []}
            )
            job["res"] += res
    return files


def empty(data, days, now=None):
    """names of the plots without data: {name: DEF}. data: answer of
    command(); blocking, runs in a thread"""
    plans = _plans(data, days, now or datetime.datetime.now())
    left = set(plans)
    budget = {"left": MAX_BYTES}
    for path, wanted in _by_file(plans).items():
        pending = {n: job for n, job in wanted.items() if n in left}
        if not pending:
            continue
        before = set(pending)
        try:
            complete = search(path, pending, budget)
        except OSError:
            complete = False
        # those with data, or all of them when it isn't known
        left -= before - set(pending) if complete else before
    return {name: data["plots"][name]["DEF"] for name in sorted(left)}
