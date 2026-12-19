"""Building blocks of the device page: cards, list rows, switches, menus
and fold-out forms. One look for all parts of the module, it follows the
colours of the FHEMWEB style (light and dark)."""

import html

# simple line icons (24x24, stroke)
ICONS = {
    "router": "<rect x='3' y='13' width='18' height='7' rx='2'/><path d='M7 16.5h.01"
    "M11 16.5h.01M8 9.5a5 5 0 0 1 8 0M5.5 7a8.5 8.5 0 0 1 13 0M17 13V10'/>",
    "devices": "<rect x='3' y='4' width='13' height='10' rx='1.5'/><path d='M7 18h5"
    "M9.5 14v4'/><rect x='17' y='9' width='4' height='11' rx='1'/>",
    "shield": "<path d='M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6z'/>"
    "<path d='M9 12l2 2 4-4'/>",
    "link": "<path d='M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1'/>"
    "<path d='M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1'/>",
    "wifi": "<path d='M2 8.5a15 15 0 0 1 20 0M5 12a10.5 10.5 0 0 1 14 0"
    "M8.5 15.5a5.5 5.5 0 0 1 7 0'/><circle cx='12' cy='19' r='1'/>",
    "guest": "<circle cx='9' cy='8' r='3.5'/><path d='M2.5 20a6.5 6.5 0 0 1 13 0'/>"
    "<path d='M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6.5 6.5 0 0 1 3.5 6'/>",
    "port": "<path d='M4 12h12M12 7l5 5-5 5'/><path d='M20 4v16'/>",
    "gear": "<circle cx='12' cy='12' r='3'/><path d='M12 2v3M12 19v3M2 12h3M19 12h3"
    "M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1'/>",
    "globe": "<circle cx='12' cy='12' r='9'/><path d='M3 12h18M12 3a14 14 0 0 1 0 18"
    "M12 3a14 14 0 0 0 0 18'/>",
    "lock": "<rect x='5' y='11' width='14' height='10' rx='2'/><path d='M8 11V8a4 4 0 0 1 8 0v3'/>",
    "network": "<rect x='9' y='2.5' width='6' height='5' rx='1'/><rect x='2.5' "
    "y='16.5' width='6' height='5' rx='1'/><rect x='15.5' y='16.5' width='6' "
    "height='5' rx='1'/><path d='M12 7.5v4.5M5.5 16.5V12h13v4.5'/>",
}


def esc(value):
    return html.escape(str(value if value is not None else ""))


def icon(name):
    return (
        "<svg class='owIcon' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
        "stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round' "
        f"aria-hidden='true'>{ICONS[name]}</svg>"
    )


def head(icon_name, title, sub="", side=""):
    return (
        f"<div class='owHead'><span class='owHeadIcon'>{icon(icon_name)}</span>"
        f"<div class='owHeadText'><h4>{title}</h4>"
        + (f"<small>{sub}</small>" if sub else "")
        + f"</div><div class='owSide'>{side}</div></div>"
    )


def card(icon_name, title, sub="", side="", body="", wide=False):
    cls = "owCard owWide" if wide else "owCard"
    return (
        f"<section class='{cls}'>{head(icon_name, title, sub, side)}"
        + (f"<div class='owBody'>{body}</div>" if body else "")
        + "</section>"
    )


def fold(icon_name, title, sub="", body="", opened=False):
    """card that opens on a click on its head (settings)"""
    return (
        f"<details class='owCard owWide owFold'{' open' if opened else ''}>"
        f"<summary>{head(icon_name, title, sub, '<span class=owChevron></span>')}"
        f"</summary><div class='owBody'>{body}</div></details>"
    )


def tabs(device, panels):
    """tab bar with one panel per area of the router: panels =
    [(key, icon, label, count, html)]. The browser remembers the open tab
    of every device (the page reloads after each change)."""
    store = esc(f"owTab:{device}")
    bar = "".join(
        f"<button type='button' role='tab' class='owTab' data-tab='{key}' "
        f"aria-selected='{'true' if i == 0 else 'false'}' "
        f'onclick=\'owTab(this.closest(".owRoot"),"{key}")\'>{icon(icon_name)}'
        f"<span>{label}</span>" + (f"<em>{count}</em>" if count else "") + "</button>"
        for i, (key, icon_name, label, count, _) in enumerate(panels)
    )
    body = "".join(
        f"<div class='owPanel' role='tabpanel' data-panel='{key}'"
        f"{'' if i == 0 else ' hidden'}><div class='owGrid2'>{content}</div></div>"
        for i, (key, _, _, _, content) in enumerate(panels)
    )
    return (
        f"<div class='owTabbed' data-store='{store}'><nav class='owTabs' "
        f"role='tablist'>{bar}</nav>{body}</div>"
        "<script>(function(){var s=document.currentScript.previousElementSibling;"
        "var k=null;try{k=localStorage.getItem(s.dataset.store)}catch(e){}"
        "if(k)owTab(s.closest('.owRoot'),k,true);})();</script>"
    )


def dot(state):
    """state: on (green), off (grey), warn (amber)"""
    return f"<span class='owDot owDot-{state}'></span>"


def badge(text, kind=""):
    return f"<span class='owBadge{' owBadge-' + kind if kind else ''}'>{text}</span>"


def row(state, title, sub="", side="", extra="", attrs=""):
    return (
        f"<div class='owRow'{attrs}>{dot(state) if state else ''}"
        f"<div class='owMain'><div class='owTitle'>{title}</div>"
        + (f"<small>{sub}</small>" if sub else "")
        + f"</div><div class='owSide'>{side}</div>{extra}</div>"
    )


def meta(*parts):
    """secondary line: the parts joined with a dot"""
    return " · ".join(p for p in parts if p)


def button(label, onclick, kind="", title=""):
    cls = f"owBtn owBtn-{kind}" if kind else "owBtn"
    tip = f" title='{esc(title)}'" if title else ""
    return (
        f"<button type='button' class='{cls}'{tip} onclick='{onclick}'>{label}</button>"
    )


def menu(items):
    """the "..." menu of a row, items: html of buttons"""
    # dangerous ones (remove, block) at the end
    items = sorted((i for i in items if i), key=lambda i: "owDanger" in i)
    if not items:
        return ""
    return (
        "<details class='owMenu'><summary title='More' aria-label='More'>"
        "<span></span></summary><div class='owPop'>" + "".join(items) + "</div>"
        "</details>"
    )


def item(label, onclick, danger=False):
    return (
        f"<button type='button'{' class=owDanger' if danger else ''} "
        f"onclick='{onclick}'>{label}</button>"
    )


def switch(checked, onchange, title=""):
    tip = f" title='{esc(title)}'" if title else ""
    return (
        f"<label class='owSwitch'{tip}><input type='checkbox'"
        f"{' checked' if checked else ''} onchange='{onchange}'><i></i></label>"
    )


def add(label, form, opened=False):
    """button that folds out a form"""
    return (
        f"<details class='owAdd'{' open' if opened else ''}><summary>"
        f"<span class='owPlus'>+</span> {label}</summary>{form}</details>"
    )


def field(label, control, hint="", wide=False):
    return (
        f"<label class='owField{' owFieldWide' if wide else ''}'><span>{label}"
        "</span>" + control + (f"<em>{hint}</em>" if hint else "") + "</label>"
    )


def text_input(name, value="", placeholder="", extra=""):
    return (
        f"<input name='{name}' value='{esc(value)}'"
        + (f" placeholder='{esc(placeholder)}'" if placeholder else "")
        + f"{extra}>"
    )


def select(name, options, current=None, extra=""):
    """options: [(value, label)]"""
    return (
        (f"<select name='{name}'" if name else "<select")
        + f"{extra}>"
        + "".join(
            f"<option value='{esc(v)}'{' selected' if v == current else ''}>"
            f"{esc(label)}</option>"
            for v, label in options
        )
        + "</select>"
    )


def form(dev, command, fields, submit, note="", cls=""):
    return (
        f"<form class='owForm{' ' + cls if cls else ''}' onsubmit='return "
        f"owForm(this,{dev},\"{command}\")'><div class='owGrid'>{fields}</div>"
        + (f"<p class='owHint'>{note}</p>" if note else "")
        + f"<div class='owActions'><button type='submit' class='owBtn owBtn-primary'>"
        f"{submit}</button></div></form>"
    )


def reveal(key, label):
    """button that shows the hidden part key (QR code, settings)"""
    return button(label, f"owReveal(this,{esc(repr(key))})")


def hidden(key, body):
    return f"<div class='owReveal' data-reveal='{esc(key)}' hidden>{body}</div>"


def secret(value):
    return (
        f"<code class='owSecret' title='Click to copy' onclick='owCopy(this)'>"
        f"{esc(value)}</code>"
    )


STYLE = """<style>
.owRoot{--ow-accent:#2b7de9;--ow-ok:#1fa463;--ow-warn:#e39b16;--ow-bad:#d64545;
--ow-line:color-mix(in srgb,currentColor 13%,transparent);
--ow-soft:color-mix(in srgb,currentColor 4%,transparent);
--ow-muted:color-mix(in srgb,currentColor 62%,transparent);
max-width:1180px;margin:8px 0 14px;font-size:14px;line-height:1.4}
.owRoot *{box-sizing:border-box}
.owRoot h4{margin:0;font-size:16px;font-weight:600;color:inherit}
.owRoot small{display:block;color:var(--ow-muted);font-size:12.5px}
.owHero{display:flex;flex-wrap:wrap;align-items:center;gap:14px 24px;padding:16px 18px;
border:1px solid var(--ow-line);border-radius:16px;background:var(--ow-soft)}
.owHero .owHeroIcon{width:46px;height:46px;border-radius:12px;display:grid;place-items:center;
background:color-mix(in srgb,var(--ow-accent) 14%,transparent);color:var(--ow-accent)}
.owHero .owHeroIcon .owIcon{width:28px;height:28px}
.owHeroName{font-size:20px;font-weight:600}
.owChips{display:flex;flex-wrap:wrap;gap:8px;margin-left:auto}
.owChip{display:inline-flex;align-items:center;gap:7px;padding:6px 12px;border-radius:999px;
border:1px solid var(--ow-line);white-space:nowrap}
.owChip b{font-weight:600}
.owProblem{margin:12px 0 0;padding:10px 14px;border-radius:12px;
border:1px solid color-mix(in srgb,var(--ow-bad) 45%,transparent);
background:color-mix(in srgb,var(--ow-bad) 8%,transparent)}
.owTabs{display:flex;gap:4px;margin-top:14px;padding:4px;border-radius:14px;overflow-x:auto;
border:1px solid var(--ow-line);background:var(--ow-soft);scrollbar-width:none}
.owTabs::-webkit-scrollbar{display:none}
.owRoot .owTab{flex:1 0 auto;display:inline-flex;align-items:center;justify-content:center;gap:7px;
font:inherit;font-size:14px;color:inherit;padding:8px 14px;border:0;border-radius:10px;
background:transparent;cursor:pointer;white-space:nowrap;opacity:.75}
.owRoot .owTab:hover{opacity:1;background:color-mix(in srgb,currentColor 6%,transparent)}
.owRoot .owTab[aria-selected=true]{opacity:1;font-weight:600;color:var(--ow-accent);
background:color-mix(in srgb,var(--ow-accent) 13%,transparent)}
.owTab .owIcon{width:18px;height:18px}
.owTab em{font-style:normal;font-size:11.5px;font-weight:600;padding:0 7px;border-radius:999px;
background:color-mix(in srgb,currentColor 10%,transparent)}
.owPanel[hidden]{display:none}
.owRoot a.owChip{color:inherit;text-decoration:none;cursor:pointer}
.owRoot a.owChip:hover{background:color-mix(in srgb,currentColor 6%,transparent)}
.owGrid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,470px),1fr));
gap:14px;margin-top:14px;align-items:start}
.owCard{border:1px solid var(--ow-line);border-radius:16px;background:var(--ow-soft);min-width:0}
.owWide{grid-column:1/-1}
.owHead{display:flex;align-items:center;gap:12px;padding:14px 16px}
.owHeadIcon{flex:none;width:34px;height:34px;border-radius:10px;display:grid;place-items:center;
background:color-mix(in srgb,var(--ow-accent) 12%,transparent);color:var(--ow-accent)}
.owIcon{width:20px;height:20px;display:block}
.owHeadText{flex:1;min-width:0}
.owSide{display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.owBody{padding:0 16px 14px}
.owFold>summary{list-style:none;cursor:pointer}
.owFold>summary::-webkit-details-marker{display:none}
.owChevron{width:9px;height:9px;border-right:2px solid var(--ow-muted);
border-bottom:2px solid var(--ow-muted);transform:rotate(45deg);margin:0 6px 4px}
.owFold[open] .owChevron{transform:rotate(-135deg);margin-top:6px}
.owList{border-top:1px solid var(--ow-line)}
.owRow{display:flex;align-items:center;gap:12px;padding:10px 2px;border-bottom:1px solid var(--ow-line);
flex-wrap:wrap}
.owMain{flex:1 1 180px;min-width:0}
.owTitle{font-weight:600;display:flex;flex-wrap:wrap;align-items:center;gap:6px;word-break:break-word}
.owRow>.owReveal{flex-basis:100%}
.owRow>.owSide{margin-left:auto}
.owRow>.owSide:empty{display:none}
.owDot{flex:none;width:9px;height:9px;border-radius:50%;background:color-mix(in srgb,currentColor 28%,transparent)}
.owDot-on{background:var(--ow-ok);box-shadow:0 0 0 3px color-mix(in srgb,var(--ow-ok) 20%,transparent)}
.owDot-warn{background:var(--ow-warn)}
.owBadge{font-size:11.5px;font-weight:600;padding:1px 8px;border-radius:999px;
background:color-mix(in srgb,currentColor 9%,transparent);color:var(--ow-muted)}
.owBadge-ok{background:color-mix(in srgb,var(--ow-ok) 16%,transparent);color:var(--ow-ok)}
.owBadge-accent{background:color-mix(in srgb,var(--ow-accent) 15%,transparent);color:var(--ow-accent)}
.owBadge-warn{background:color-mix(in srgb,var(--ow-warn) 20%,transparent);color:var(--ow-warn)}
.owBadge-bad{background:color-mix(in srgb,var(--ow-bad) 15%,transparent);color:var(--ow-bad)}
.owRoot .owBtn,.owRoot .owAdd>summary{font:inherit;font-size:13px;color:inherit;cursor:pointer;
padding:6px 14px;border-radius:999px;border:1px solid var(--ow-line);background:transparent;
white-space:nowrap;line-height:1.3}
.owRoot .owBtn:hover,.owRoot .owAdd>summary:hover{background:color-mix(in srgb,currentColor 7%,transparent)}
.owRoot .owBtn-primary{background:var(--ow-accent);border-color:var(--ow-accent);color:#fff}
.owRoot .owBtn-primary:hover{background:color-mix(in srgb,var(--ow-accent) 85%,#000)}
.owAdd{margin-top:12px}
.owAdd>summary{display:inline-flex;align-items:center;gap:6px;list-style:none}
.owAdd>summary::-webkit-details-marker{display:none}
.owAdd[open]>summary{background:color-mix(in srgb,currentColor 7%,transparent)}
.owPlus{font-size:16px;line-height:1;color:var(--ow-accent)}
.owAdds{display:flex;flex-wrap:wrap;gap:0 8px}
.owAdds .owAdd[open]{flex-basis:100%}
.owForm{margin-top:10px;padding:14px;border-radius:12px;border:1px solid var(--ow-line)}
.owGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px 14px}
.owField{display:flex;flex-direction:column;gap:4px;min-width:0}
.owField>span{font-size:12.5px;font-weight:600;color:var(--ow-muted)}
.owField>em{font-style:normal;font-size:12px;color:var(--ow-muted)}
.owFieldWide{grid-column:1/-1}
.owRoot input:not([type=checkbox]):not([type=file]),.owRoot select,.owRoot textarea{font:inherit;
color:inherit;width:100%;padding:7px 10px;border-radius:9px;border:1px solid color-mix(in srgb,currentColor 22%,transparent);
background:color-mix(in srgb,currentColor 3%,transparent);margin:0}
.owRoot select option{color:#222;background:#fff}
.owRoot input:focus,.owRoot select:focus,.owRoot textarea:focus{outline:2px solid
color-mix(in srgb,var(--ow-accent) 55%,transparent);outline-offset:0;border-color:var(--ow-accent)}
.owRoot textarea{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12.5px;resize:vertical}
.owRoot .owSide select{width:auto;padding:5px 8px;font-size:13px}
.owActions{display:flex;gap:8px;align-items:center;margin-top:12px}
.owHint{margin:10px 0 0;font-size:12.5px;color:var(--ow-muted)}
.owSwitch{position:relative;display:inline-block;width:42px;height:24px;flex:none;cursor:pointer}
.owSwitch input{position:absolute;opacity:0;width:0;height:0}
.owSwitch i{position:absolute;inset:0;border-radius:999px;transition:.2s;
background:color-mix(in srgb,currentColor 22%,transparent)}
.owSwitch i:before{content:"";position:absolute;left:3px;top:3px;width:18px;height:18px;border-radius:50%;
background:#fff;transition:.2s;box-shadow:0 1px 2px rgba(0,0,0,.3)}
.owSwitch input:checked+i{background:var(--ow-ok)}
.owSwitch input:checked+i:before{transform:translateX(18px)}
.owSwitch input:focus-visible+i{outline:2px solid var(--ow-accent)}
.owRoot .owToggle{flex-direction:row;align-items:center;gap:10px;cursor:pointer;align-self:center}
.owRoot .owToggle>span{color:inherit;font-weight:normal;font-size:13.5px}
.owMenu{position:relative}
.owMenu>summary{list-style:none;cursor:pointer;width:30px;height:30px;border-radius:50%;display:grid;place-items:center}
.owMenu>summary::-webkit-details-marker{display:none}
.owMenu>summary:hover,.owMenu[open]>summary{background:color-mix(in srgb,currentColor 9%,transparent)}
.owMenu>summary span,.owMenu>summary span:before,.owMenu>summary span:after{width:4px;height:4px;
border-radius:50%;background:currentColor;display:block;position:relative}
.owMenu>summary span:before,.owMenu>summary span:after{content:"";position:absolute;left:0}
.owMenu>summary span:before{top:-7px}.owMenu>summary span:after{top:7px}
.owPop{position:absolute;right:0;top:34px;z-index:30;min-width:190px;padding:6px;border-radius:12px;
border:1px solid var(--ow-line);background:var(--ow-bg,#fff);color:#222;
box-shadow:0 10px 30px rgba(0,0,0,.18)}
.owPop button{display:block;width:100%;text-align:left;font:inherit;font-size:13.5px;color:inherit;
padding:8px 10px;border:0;border-radius:8px;background:transparent;cursor:pointer;white-space:nowrap}
.owPop button:hover{background:rgba(0,0,0,.06)}
.owPop .owDanger{color:var(--ow-bad)}
.owRate{display:flex;gap:12px;font-variant-numeric:tabular-nums;font-size:13px;white-space:nowrap}
.owRate span{min-width:92px;text-align:right}
.owRate .owDown:before{content:"\\2193  ";color:var(--ow-accent)}
.owRate .owUp:before{content:"\\2191  ";color:var(--ow-ok)}
.owHead .owRate{color:var(--ow-muted)}
.owHead .owRate span{min-width:0}
.owReveal{padding:12px 0 4px}
.owQr{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start}
.owQr img{width:220px;border-radius:10px;padding:6px;background:#fff}
.owQr pre{flex:1 1 260px;margin:0;white-space:pre-wrap;font-size:12px;padding:10px;border-radius:10px;
background:color-mix(in srgb,currentColor 5%,transparent)}
.owSecret{cursor:copy;padding:2px 7px;border-radius:6px;background:color-mix(in srgb,currentColor 8%,transparent)}
.owChips2{display:flex;flex-wrap:wrap;gap:6px}
.owChips2 label{cursor:pointer}
.owChips2 input{position:absolute;opacity:0;pointer-events:none}
.owChips2 span{display:inline-block;padding:5px 12px;border-radius:999px;border:1px solid var(--ow-line);font-size:13px}
.owChips2 input:checked+span{background:color-mix(in srgb,var(--ow-accent) 15%,transparent);
border-color:var(--ow-accent);color:var(--ow-accent);font-weight:600}
.owLinks{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.owLinks label{cursor:pointer}
.owLinks input{display:none}
.owSearch{margin:0 0 10px;max-width:320px}
.owMore>summary{cursor:pointer;padding:10px 2px;color:var(--ow-muted);font-size:13px}
.owEmpty{color:var(--ow-muted);padding:6px 0}
.owConf,.owLog{white-space:pre-wrap;font-size:12px}
.owNote{color:var(--ow-muted);font-size:12.5px;margin:12px 4px}
.owRoot fieldset{border:0;padding:0;margin:0 0 14px}
.owRoot legend{font-weight:600;margin-bottom:8px;padding:0}
.owRules{display:grid;grid-template-columns:14px 22px minmax(130px,1.3fr) minmax(100px,.9fr)
minmax(110px,1.1fr) minmax(90px,1fr) minmax(64px,.6fr) minmax(56px,.5fr) minmax(130px,1fr) 64px auto;
column-gap:12px;font-size:13.5px}
.owRuleHead,.owRule{grid-column:1/-1;display:grid;grid-template-columns:subgrid;align-items:center}
.owRuleHead{font-size:12px;font-weight:600;color:var(--ow-muted);padding:0 0 6px}
.owRule{padding:9px 0;border-top:1px solid var(--ow-line)}
.owRuleOff>.owCell,.owRuleOff>.owPlace{opacity:.5}
.owRuleName{font-weight:600;min-width:0;overflow-wrap:anywhere}
.owCell{min-width:0;overflow-wrap:anywhere}
.owAny{color:var(--ow-muted)}
.owPlace{color:var(--ow-muted);font-variant-numeric:tabular-nums;text-align:right}
.owRuleSide{display:flex;align-items:center;gap:6px;justify-content:flex-end}
.owGrip{width:10px;height:18px;cursor:grab;touch-action:none;opacity:.45;
background:radial-gradient(currentColor 1.2px,transparent 1.6px) 0 0/5px 6px}
.owGrip:hover{opacity:.9}
.owDragging{background:color-mix(in srgb,var(--ow-accent) 10%,transparent);border-radius:8px}
.owDragging .owGrip{cursor:grabbing}
@media (max-width:900px){
.owRules{display:block}
.owRuleHead{display:none}
.owRule{grid-template-columns:14px 22px 1fr auto;gap:4px 10px}
.owRule .owRuleSide{grid-column:4;grid-row:1}
.owRule .owCell[data-label]{grid-column:3/-1;display:flex;gap:10px}
.owRule .owCell[data-label]:before{content:attr(data-label);flex:none;width:92px;font-size:12px;color:var(--ow-muted)}
}
@media (max-width:640px){
.owHero{padding:14px}.owChips{margin-left:0}
.owRoot .owTab{flex:1 0 auto;padding:8px 10px;gap:5px}
.owTab[aria-selected=false] span,.owTab[aria-selected=false] em{display:none}
.owHead{padding:12px}.owBody{padding:0 12px 12px}
.owRate span{min-width:0}
.owMac{display:none}
}
</style>"""

SCRIPT = """<script>
function owAnswer(r) {
  if (r && r.indexOf("<html>") === 0) FW_okDialog(r.replace(/<\\/?html>/g, ""));
  else if (r) FW_okDialog("<pre>" + FW_htmlQuote(r) + "</pre>");
  else location.reload();
}
function owCmd(dev, cmd, ask) {
  if (ask && !confirm(cmd.split(" ")[0].replace(/_/g, " ") + "?")) return false;
  FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + dev + " " + cmd) +
    "&XHR=1", owAnswer);
  return true;
}
function owTab(root, key, quiet) {
  var box = root.querySelector(".owTabbed");
  if (!box || !box.querySelector('[data-panel="' + key + '"]')) return false;
  box.querySelectorAll(".owTab").forEach(function(t) {
    t.setAttribute("aria-selected", t.dataset.tab == key ? "true" : "false");
  });
  box.querySelectorAll(".owPanel").forEach(function(p) { p.hidden = p.dataset.panel != key; });
  if (!quiet) try { localStorage.setItem(box.dataset.store, key); } catch (e) {}
  return false;
}
function owDnsVpn(input, dev, iface) {
  var ip = input.closest(".owDnsVpn").querySelector("input.owDnsIp").value.replace(/\\s+/g, "");
  if (!owCmd(dev, "tunnel_dns " + iface + " " + (input.checked ? "on" : "off") + (ip ? " dns=" + ip : "")))
    input.checked = !input.checked;
}
function owSwitch(input, dev, on, off, askOff) {
  var ok = input.checked ? owCmd(dev, on) : owCmd(dev, off, askOff);
  if (!ok) input.checked = !input.checked;
}
function owRuleDrag(ev, dev) {
  // drag a traffic rule by its handle (mouse and touch), the place is sent
  // to fhempy when it is let go
  var row = ev.target.closest(".owRule"), list = row.parentNode;
  var rows = function() { return Array.prototype.slice.call(list.querySelectorAll(".owRule")); };
  var start = rows().indexOf(row);
  ev.preventDefault();
  row.classList.add("owDragging");
  function move(e) {
    var others = rows().filter(function(r) { return r !== row; });
    for (var i = 0; i < others.length; i++) {
      var box = others[i].getBoundingClientRect();
      if (e.clientY < box.top + box.height / 2) { list.insertBefore(row, others[i]); return; }
    }
    list.appendChild(row);
  }
  function up() {
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", up);
    document.removeEventListener("pointercancel", up);
    row.classList.remove("owDragging");
    var end = rows().indexOf(row);
    if (end != start) owCmd(dev, "rule_move " + row.dataset.rule + " " + (end + 1));
  }
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", up);
  document.addEventListener("pointercancel", up);
}
function owReveal(button, key) {
  var root = button.closest(".owCard") || document;
  var box = root.querySelector('[data-reveal="' + key + '"]');
  if (box) box.hidden = !box.hidden;
  var menu = button.closest(".owMenu");
  if (menu) menu.open = false;
}
function owCopy(el) {
  if (navigator.clipboard) navigator.clipboard.writeText(el.textContent);
}
function owFilter(input) {
  var q = input.value.toLowerCase();
  input.closest(".owCard").querySelectorAll(".owRow[data-search]").forEach(function(r) {
    r.hidden = q && r.dataset.search.indexOf(q) < 0;
  });
  input.closest(".owCard").querySelectorAll(".owMore").forEach(function(d) { if (q) d.open = true; });
}
function owNetMode(el) {
  var form = el.form, mode = form.elements.namedItem("mode").value;
  var lan = form.elements.namedItem("lan_proto").value;
  var wan = form.elements.namedItem("wan_proto").value;
  form.querySelectorAll(".owRouter").forEach(function(e) { e.hidden = mode != "router"; e.disabled = mode != "router"; });
  form.querySelectorAll(".owAp").forEach(function(e) { e.hidden = mode != "ap" || lan != "static"; });
  form.elements.namedItem("lan_ip").closest("label").hidden = lan != "static";
  form.elements.namedItem("lan_netmask").closest("label").hidden = lan != "static";
  form.querySelectorAll(".owPppoe").forEach(function(e) { e.hidden = wan != "pppoe"; });
  form.querySelectorAll(".owWanStatic").forEach(function(e) { e.hidden = wan != "static"; });
}
function owQuote(v) {
  v = v.replace(/;/g, ";;");
  if (/[\\s"]/.test(v)) v = '"' + v.replace(/"/g, '\\\\"') + '"';
  return v;
}
function owForm(form, dev, cmd) {
  var parts = [cmd];
  for (var i = 0; i < form.elements.length; i++) {
    var e = form.elements[i];
    if (!e.name || !e.value || e.disabled || e.closest("[hidden]")) continue;
    parts.push(e.name + "=" + owQuote(e.value));
  }
  owCmd(dev, parts.join(" "));
  return false;
}
function owFile(input) {
  var file = input.files[0];
  if (!file) return;
  var reader = new FileReader();
  reader.onload = function() { input.form.elements.namedItem("config").value = reader.result; };
  reader.readAsText(file);
}
function owQrMsg(input, text) {
  input.form.querySelector(".owQrMsg").textContent = text;
}
function owQrText(input, text) {
  if (!text || text.indexOf("[Interface]") < 0) {
    owQrMsg(input, "No WireGuard QR code found in the photo.");
    return;
  }
  input.form.elements.namedItem("config").value = text;
  owQrMsg(input, "QR code read, press Connect.");
}
function owQrServer(input, dev, file) {
  // the browser can't read QR codes: fhempy reads a smaller copy of the photo
  createImageBitmap(file).then(function(img) {
    var scale = Math.min(1, 1600 / Math.max(img.width, img.height));
    var canvas = document.createElement("canvas");
    canvas.width = Math.round(img.width * scale);
    canvas.height = Math.round(img.height * scale);
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    var b64 = canvas.toDataURL("image/jpeg", 0.92).split(",")[1].replace(/=+$/, "");
    var body = new URLSearchParams();
    body.append("cmd", "set " + dev + " tunnel_qr " + b64);
    body.append("XHR", "1");
    var csrf = document.body.getAttribute("fwcsrf");
    if (csrf) body.append("fwcsrf", csrf);
    owQrMsg(input, "Reading the QR code ...");
    return fetch(FW_root, {method: "POST", body: body}).then(function(r) { return r.text(); });
  }).then(function(answer) {
    answer = (answer || "").trim();
    if (answer.indexOf("CONF:") === 0) owQrText(input, answer.substring(5));
    else owQrMsg(input, answer.replace(/^ERROR: /, "") || "QR code not readable.");
  }).catch(function(e) { owQrMsg(input, "QR code not readable: " + e); });
}
function owQrImage(el, dev, file) {
  // the browser reads it itself where it can, otherwise or if it finds
  // nothing fhempy reads it
  if (!("BarcodeDetector" in window)) { owQrServer(el, dev, file); return; }
  createImageBitmap(file).then(function(img) {
    return new BarcodeDetector({formats: ["qr_code"]}).detect(img);
  }).then(function(codes) {
    var text = codes.length ? codes[0].rawValue : "";
    if (text.indexOf("[Interface]") >= 0) owQrText(el, text);
    else owQrServer(el, dev, file);
  }).catch(function() { owQrServer(el, dev, file); });
}
function owQr(input, dev) {
  var file = input.files && input.files[0];
  if (file) owQrImage(input, dev, file);
  input.value = "";
}
if (!window.owPasteHooked) {
window.owPasteHooked = true;
document.addEventListener("paste", function(ev) {
  // a pasted screenshot of the QR code
  var form = ev.target.closest && ev.target.closest("form.owImportForm");
  if (!form || !ev.clipboardData) return;
  var items = Array.prototype.slice.call(ev.clipboardData.items || []);
  var item = items.find(function(i) { return i.type.indexOf("image/") === 0; });
  if (!item) return;
  ev.preventDefault();
  owQrImage(form.elements.namedItem("config"), form.dataset.dev, item.getAsFile());
});
document.addEventListener("click", function(ev) {
  // a click elsewhere closes the open "..." menus
  document.querySelectorAll(".owMenu[open]").forEach(function(m) {
    if (!m.contains(ev.target)) m.open = false;
  });
});
}
function owImport(form, dev) {
  var text = form.elements.namedItem("config").value;
  // without "=" padding: FHEM would read "x=" as a named argument
  var b64 = btoa(unescape(encodeURIComponent(text))).replace(/=+$/, "");
  owCmd(dev, "tunnel_import " + form.elements.namedItem("name").value + " " + b64);
  return false;
}
function owServices(button, dev) {
  var box = button.closest(".owServices"), ids = [];
  box.querySelectorAll("input[type=checkbox]:checked").forEach(function(c) { ids.push(c.value); });
  var domains = box.querySelector(".owDomains").value.replace(/\\s+/g, "");
  owCmd(dev, "tunnel_services " + box.getAttribute("data-tunnel") +
    " services=" + (ids.join(",") || "none") + " domains=" + (domains || "none"));
}
</script>"""

# live speed of the VPN devices while the page is open and visible
SPEED_SCRIPT = """<script>
(function() {
  var last = null;
  function rate(bytes, seconds) {
    var bit = bytes * 8 / seconds;
    if (bit >= 1e6) return (bit / 1e6).toFixed(1) + " Mbit/s";
    return Math.round(bit / 1e3) + " kbit/s";
  }
  function set(selector, text) {
    var e = document.querySelector(selector);
    if (e) e.textContent = text;
  }
  function show(data) {
    var seconds = last ? data.time - last.time : 0;
    var down = 0, up = 0;
    document.querySelectorAll(".owVpn .owDown[data-client]").forEach(function(e) {
      var name = e.dataset.client, upCell = e.nextElementSibling;
      var now = data.clients[name], before = last && last.clients[name];
      if (!now) { e.textContent = "\\u2013"; upCell.textContent = "\\u2013"; return; }
      if (!before || seconds <= 0) return;
      var d = Math.max(0, now.down - before.down), u = Math.max(0, now.up - before.up);
      down += d; up += u;
      e.textContent = rate(d, seconds);
      upCell.textContent = rate(u, seconds);
    });
    if (seconds > 0) {
      set(".owTotalDown", rate(down, seconds));
      set(".owTotalUp", rate(up, seconds));
    }
    if (!last || data.time > last.time) last = data;
  }
  function poll() {
    if (!document.querySelector(".owVpn")) return;
    if (document.visibilityState == "visible") {
      FW_cmd(FW_root + "?cmd=" + encodeURIComponent("get " + DEVICE + " traffic")
        + "&XHR=1", function(r) {
          try { show(JSON.parse(r)); } catch (err) {}
        });
    }
    setTimeout(poll, POLL);
  }
  poll();
})();
</script>"""


def ago(timestamp, now=None):
    """when, short and readable: just now, 5 min ago, 3 h ago, a date"""
    import time

    if not timestamp:
        return "never"
    seconds = (now or time.time()) - timestamp
    if seconds < 90:
        return "just now"
    if seconds < 3600:
        return f"{round(seconds / 60)} min ago"
    if seconds < 86400:
        return f"{round(seconds / 3600)} h ago"
    return time.strftime("%Y-%m-%d", time.localtime(timestamp))
