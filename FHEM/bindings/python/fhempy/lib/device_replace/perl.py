"""Perl code the module sends to FHEM.

Replacing and undoing each run as one piece of Perl: FHEM does nothing else
in between, no event of the devices comes in the middle.

FHEM's rename tells every notify, DOIF, FileLog and structure about the new
name, they change their definition (RENAMED event). Replacing wants that for
what named the new device (its own FileLog). Undoing renames the device back
and must not take the automations of the old name along: the definitions
changed by that rename are put back, except the ones the first rename
changed.
"""

from .. import fhem

# definition and attributes of all devices, to compare after a rename
SNAPSHOT = (
    "my $dr_snap = sub { my %s; foreach my $d (keys %defs) { my $h = $defs{$d};"
    " next if (!$h || $h->{TEMPORARY});"
    " $s{$d} = { d => ($h->{DEF} // ''), a => { %{$attr{$d} // {}} } } } return \\%s };"
    " my $dr_changed = sub { my ($x, $y) = @_; my @c;"
    " foreach my $d (sort keys %$x) { next if (!$y->{$d});"
    " my $ch = ($x->{$d}{d} ne $y->{$d}{d}) ? 1 : 0;"
    " my %k = map { $_ => 1 } (keys %{$x->{$d}{a}}, keys %{$y->{$d}{a}});"
    ' foreach my $k (keys %k) { $ch = 1 if (($x->{$d}{a}{$k} // "\\0")'
    ' ne ($y->{$d}{a}{$k} // "\\0")) } push @c, $d if ($ch) } return \\@c };'
)


# devices in {list} which changed between {before} and {now}: back to
# {before}, only if nobody changed them since {now}
RESTORE = (
    " foreach my $d (@{{{list}}}) {{ my $h = $defs{{$d}}; next if (!$h);"
    " if ({before}->{{$d}}{{d}} ne {now}->{{$d}}{{d}} && ($h->{{DEF}} // '') eq {now}->{{$d}}{{d}}) {{"
    ' $r = CommandModify(undef, "$d " . {before}->{{$d}}{{d}}); push @e, "modify $d: $r" if ($r) }}'
    " foreach my $k (keys %{{{before}->{{$d}}{{a}}}}) {{"
    ' next if (({now}->{{$d}}{{a}}{{$k}} // "\\0") eq {before}->{{$d}}{{a}}{{$k}});'
    ' CommandAttr(undef, "$d $k " . {before}->{{$d}}{{a}}{{$k}}) }} }}'
)


def _p(value):
    return fhem.perlString(value)


def scan():
    """all devices: type, definition, attributes, readings (cut) and the age
    of the newest reading in seconds"""
    return (
        "my %r; my $now = time(); foreach my $d (keys %defs) { my $h = $defs{$d};"
        " next if (!$h || $h->{TEMPORARY} || defined($h->{SNIPPET}));"
        " my %rd; my $newest = '';"
        " foreach my $k (keys %{$h->{READINGS} // {}}) { next if ($k =~ /^\\./);"
        " my $rv = $h->{READINGS}{$k}; $rd{$k} = substr($rv->{VAL} // '', 0, 60);"
        " $newest = $rv->{TIME} if (($rv->{TIME} // '') gt $newest) }"
        " $r{$d} = { NAME => $d, TYPE => $h->{TYPE}, NR => ($h->{NR} // 0),"
        " FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''), DEF => ($h->{DEF} // ''),"
        " attrs => { %{$attr{$d} // {}} }, readings => \\%rd,"
        " age => ($newest ? int($now - time_str2num($newest)) : undef) } }"
        " to_json(\\%r)"
    )


def detail(names):
    """everything about some devices: readings with time, set commands"""
    items = ",".join(_p(n) for n in names)
    return (
        "my %r; foreach my $d (" + items + ") { my $h = $defs{$d}; next if (!$h);"
        " my %rd; foreach my $k (keys %{$h->{READINGS} // {}}) {"
        " next if ($k =~ /^\\./); my $rv = $h->{READINGS}{$k};"
        " $rd{$k} = { v => ($rv->{VAL} // ''), t => ($rv->{TIME} // '') } }"
        " $r{$d} = { NAME => $d, TYPE => $h->{TYPE}, NR => ($h->{NR} // 0),"
        " FHEMPYTYPE => ($h->{FHEMPYTYPE} // ''), DEF => ($h->{DEF} // ''),"
        " STATE => ($h->{STATE} // ''), attrs => { %{$attr{$d} // {}} },"
        " readings => \\%rd, sets => (getAllSets($d) // '') } }"
        " to_json(\\%r)"
    )


def _attr_cmds(device, attrs):
    """CommandAttr for attrs, userattr first (it allows the others)"""
    order = sorted(attrs, key=lambda a: (a != "userattr", a.lower()))
    return "".join(
        f" $r = CommandAttr(undef, {_p(f'{device} {a} {attrs[a]}')});"
        f" push @e, {_p(f'attr {a}: ')} . $r if ($r);"
        for a in order
    )


def _modify_cmds(changes):
    """rules back or forth: only if nobody changed them meanwhile"""
    cmds = ""
    for rule, (before, after) in sorted(changes.items()):
        cmds += (
            f" if ($defs{{{_p(rule)}}} && ($defs{{{_p(rule)}}}{{DEF}} // '') eq {_p(before)})"
            f" {{ $r = CommandModify(undef, {_p(f'{rule} {after}')});"
            f" push @e, {_p(f'modify {rule}: ')} . $r if ($r);"
            f" push @rules, {_p(rule)} if (!$r) }}"
            f" else {{ push @e, {_p(f'{rule} was changed meanwhile, left as it is')} }}"
        )
    return cmds


# FHEM saves only with autosave, otherwise the page asks to save
SAVE = (
    " my $saved = 0; if ($stage eq 'done' && AttrVal('global', 'autosave', 1)) {"
    " my $s = CommandSave(undef, undef) // '';"
    " if ($s =~ m/^(Wrote|Saved) configuration/) { $saved = 1 }"
    " elsif ($s) { push @e, 'save: ' . $s } }"
)


def replace(old, new, attrs, readings, rules):
    """old is deleted, new gets its name and attributes.
    readings: {reading: value} shown right away (before the next update)
    rules: {rule: (definition, new definition)}"""
    init = "".join(
        f" readingsSingleUpdate($defs{{{_p(old)}}}, {_p(k)}, {_p(v)}, 0);"
        for k, v in sorted(readings.items())
    )
    return (
        "my @e; my @rules; my $r; my $stage = 'none'; my $followers = []; "
        + SNAPSHOT
        + ""
        f" if (!$defs{{{_p(old)}}} || !$defs{{{_p(new)}}}) {{ push @e, 'device missing' }}"
        " else { my $b0 = $dr_snap->();"
        f' $r = CommandDelete(undef, {_p(old)}); push @e, "delete: $r" if ($r);'
        " if (!@e) { my $b1 = $dr_snap->(); my $hurt = $dr_changed->($b0, $b1);"
        f" $r = CommandRename(undef, {_p(f'{new} {old}')});"
        " push @e, \"rename: $r\" if ($r); $stage = 'done' if (!$r);"
        " $followers = $dr_changed->($b1, $dr_snap->());"
        f" if (!@e) {{ {_attr_cmds(old, attrs)}{init}"
        + RESTORE.format(before="$b0", now="$b1", list="$hurt")
        + f"{_modify_cmds(rules)} evalStateFormat($defs{{{_p(old)}}}) }} }}"
        " }"
        + SAVE
        + " to_json({ errors => \\@e, saved => $saved, stage => $stage, followers => $followers,"
        " rules => \\@rules })"
    )


def undo(record):
    """everything of replace back: the new device gets its old name and
    attributes again, the old device is defined again with its readings"""
    name, new = record["old"]["NAME"], record["new"]["NAME"]
    old = record["old"]
    before = record["new"].get("attrs") or {}
    set_attrs = {}
    del_attrs = []
    for attr in record.get("attrs") or {}:
        if attr in before:
            set_attrs[attr] = before[attr]
        else:
            del_attrs.append(attr)
    restore_new = _attr_cmds(name, set_attrs) + "".join(
        f" CommandDeleteAttr(undef, {_p(f'{name} {a}')});" for a in sorted(del_attrs)
    )
    restore_new += "".join(
        f" CommandDeleteReading(undef, {_p(f'{name} {r}')});"
        for r in sorted(record.get("bridged") or {})
        if r not in (record["new"].get("readings") or {})
    )
    keep = "{" + ",".join(f"{_p(f)} => 1" for f in record.get("followers") or []) + "}"
    readings = "".join(
        f" CommandSetstate(undef, {_p(f'{name} {v[1]} {k} {v[0]}')});"
        for k, v in sorted((old.get("readings") or {}).items())
        if v[1] and k != "state"
    )
    state = (old.get("readings") or {}).get("state")
    if state and state[1]:
        readings += (
            f" CommandSetstate(undef, {_p(f'{name} {state[1]} state {state[0]}')});"
        )
    back = {
        r: (after, before_)
        for r, (before_, after) in (record.get("rules") or {}).items()
    }
    definition = name + " " + old["TYPE"] + (" " + old["DEF"] if old.get("DEF") else "")
    return (
        "my @e; my @rules; my $r; my $stage = 'none'; " + SNAPSHOT + ""
        f" if (!$defs{{{_p(name)}}}) {{ push @e, {_p(f'{name} does not exist any more')} }}"
        f" elsif ($defs{{{_p(new)}}}) {{ push @e, {_p(f'{new} exists again')} }}"
        " else {"
        f" {_modify_cmds(back)}{restore_new}"
        " my $before = $dr_snap->();"
        f" $r = CommandRename(undef, {_p(f'{name} {new}')});"
        ' push @e, "rename: $r" if ($r);'
        f" my $keep = {keep}; my $after = $dr_snap->();"
        " my $moved = [grep { !$keep->{$_} && $_ ne " + _p(new) + " }"
        " @{$dr_changed->($before, $after)}];"
        f" if (!$r) {{ $r = CommandDefine(undef, {_p(definition)});"
        " push @e, \"define: $r\" if ($r); $stage = 'done' if (!$r) }"
        f" if ($stage eq 'done') {{ {_attr_cmds(name, old.get('attrs') or {})}{readings}"
        + RESTORE.format(before="$before", now="$after", list="$moved")
        + f" evalStateFormat($defs{{{_p(name)}}})"
        + f" if ($defs{{{_p(name)}}}); evalStateFormat($defs{{{_p(new)}}}) if ($defs{{{_p(new)}}});"
        + " } }"
        + SAVE
        + " to_json({ errors => \\@e, saved => $saved, stage => $stage })"
    )
