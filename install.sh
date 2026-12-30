#!/bin/bash

# shellcheck disable=SC1111,SC2089,SC2090  # German quotes, FHEM commands with quotes

# Installs FHEM and fhempy on a Raspberry Pi or any other computer with
# Raspberry Pi OS, Debian or Ubuntu:
#
#   curl -fsSL https://raw.githubusercontent.com/fhempy/fhempy/master/install.sh | bash
#
# - FHEM comes from its official repository (debian.fhem.de), fhempy from PyPI.
# - A FHEM which is already installed stays as it is, only fhempy is added.
# - Everything which needs root is done here, see docs/installation.md.
# - It can be run again at any time, e.g. after a failed download.
# - Everything it does is written to /var/log/fhempy-install.log
#
#
# Options (curl ... | bash -s -- --lang de):
#   --lang de|en     language of the installer and of a new FHEM
#   --no-password    a new FHEM gets no password
#   --help

REPO_RAW="https://raw.githubusercontent.com/fhempy/fhempy/${FHEMPY_REF:-master}"
FHEM_DEBIAN="${FHEM_DEBIAN:-https://debian.fhem.de}"
FHEMPY_LINE="{eval GetFileFromURL(\"$REPO_RAW/install_fhempy.pl\")}"
INSTALL_LINE="curl -fsSL $REPO_RAW/install.sh | bash"
ISSUES="https://github.com/fhempy/fhempy/issues"
LOG=/var/log/fhempy-install.log
STATE_DIR=/var/lib/fhempy-install
MIN_FREE_MB=2000

# ---------------------------------------------------------------- language, look

# t "deutsch" "english"
t() {
  if [[ "$UI_LANG" == de ]]; then printf '%s' "$1"; else printf '%s' "$2"; fi
}

choose_language() {
  [[ -n "$UI_LANG" ]] && return
  local zone
  zone=$(readlink /etc/localtime 2>/dev/null)
  case "${LC_ALL:-${LC_MESSAGES:-$LANG}}" in
    de*) UI_LANG=de ;;
    *) UI_LANG=en ;;
  esac
  # Raspberry Pi OS is English by default, the time zone is mostly set
  case "$zone" in
    */Berlin | */Vienna | */Zurich | */Busingen | */Vaduz) UI_LANG=de ;;
    *) ;;
  esac
}

setup_look() {
  TTY=0
  # clears the rest of the line, an older text may be longer
  EOL=$'\e[K\n'
  [[ -t 1 ]] && [[ "${TERM:-dumb}" != dumb ]] && TTY=1

  if [[ -z "$UI_UTF8" ]]; then
    UI_UTF8=0
    # the text console of Linux has no symbols like check marks
    case "${LC_ALL:-${LC_CTYPE:-$LANG}}" in
      *[Uu][Tt][Ff]*8*) [[ "$TERM" != linux ]] && UI_UTF8=1 ;;
      *) ;;
    esac
  fi
  # ${#text} has to count characters, not bytes
  if locale -a 2>/dev/null | grep -qix 'C.utf-\?8'; then export LC_ALL=C.UTF-8; else unset LC_ALL; fi

  BOLD="" DIM="" BLUE="" YELLOW="" GREEN="" RED="" OFF=""
  if [[ "$TTY" == 1 ]] && [[ -z "$NO_COLOR" ]]; then
    BOLD=$'\e[1m' OFF=$'\e[0m'
    if [[ "$TERM" == *256color* ]] || [[ -n "$COLORTERM" ]]; then
      DIM=$'\e[38;5;245m' BLUE=$'\e[38;5;74m' YELLOW=$'\e[38;5;221m' GREEN=$'\e[38;5;78m' RED=$'\e[38;5;203m'
    else
      DIM=$'\e[2m' BLUE=$'\e[36m' YELLOW=$'\e[33m' GREEN=$'\e[32m' RED=$'\e[31m'
    fi
  fi

  if [[ "$UI_UTF8" == 1 ]]; then
    S_OK="✓" S_FAIL="✗" S_TODO="○" S_WARN="!" S_DOT="·" S_BAR="━" S_REST="─" S_STAR="✦" S_ARROW="→"
    SPIN=("⠋" "⠙" "⠹" "⠸" "⠼" "⠴" "⠦" "⠧" "⠇" "⠏")
  else
    S_OK="+" S_FAIL="x" S_TODO="." S_WARN="!" S_DOT="-" S_BAR="#" S_REST="-" S_STAR="*" S_ARROW=">"
    SPIN=("|" "/" "-" "\\")
  fi
  # umlauts are fine with every UTF-8 terminal, otherwise write them out
  [[ "$UI_UTF8" == 1 ]] || case "${LC_ALL:-${LC_CTYPE:-$LANG}}" in *[Uu][Tt][Ff]*) ;; *) UI_LANG=en ;; esac
}

banner() {
  echo
  if [[ "$UI_UTF8" == 1 ]]; then
    printf '%s\n' \
      "    ${BLUE}  ▄▄██▄▄      ${OFF}${BOLD}█▀▀ █ █ █▀▀ █▄█${OFF} ${BLUE}█▀█ █ █${OFF}" \
      "    ${BLUE}▄████████▄    ${OFF}${BOLD}█▀▀ █▀█ █▀▀ █ █${OFF} ${BLUE}█▀▀ ▀█▀${OFF}" \
      "    ${BLUE} ██ ${YELLOW}▄▄${BLUE} ██     ${OFF}${BOLD}▀   ▀ ▀ ▀▀▀ ▀ ▀${OFF} ${BLUE}▀    ▀${OFF}" \
      "    ${BLUE} ██ ${YELLOW}██${BLUE} ██     ${OFF}${DIM}$(t "Dein Zuhause, deine Regeln" "Your home, your rules")${OFF}"
  else
    printf '%s\n' \
      "      ${BLUE}/\\${OFF}     ${BOLD}FHEM${OFF} + ${BLUE}fhempy${OFF}" \
      "     ${BLUE}/__\\${OFF}    $(t "Dein Zuhause, deine Regeln" "Your home, your rules")"
  fi
  echo
}

# starts on an empty screen, what was there before stays in the scrollback if
# the terminal has one
clear_screen() {
  [[ "$TTY" == 1 ]] && printf '\e[H\e[2J'
}

# promise "title" "what it means"
promise() {
  local pad
  printf -v pad '%*s' $((26 - ${#1})) ""
  printf '  %s%s%s%s%s\n' "$BLUE" "$1" "$OFF" "$pad" "$2"
}

welcome() {
  clear_screen
  UI_LINES=0
  banner
  printf '  %s%s%s %s\n\n' "$BOLD" "$(t "Schön, dass du da bist!" "Great to have you here!")" "$OFF" \
    "$(t "Dein Smart Home entsteht, lehn dich zurück." \
      "Your smart home is on its way, just lean back.")"
  promise "$(t "Offizielle Quellen" "Official sources")" \
    "$(t "FHEM von fhem.de, fhempy von GitHub, Open Source" \
      "FHEM from fhem.de, fhempy from GitHub, open source")"
  promise "$(t "Alles dabei" "All included")" \
    "$(t "Pakete, Rechte, Bluetooth und Oberfläche Fresh UI" \
      "packages, permissions, Bluetooth, new look Fresh UI")"
  promise "$(t "Nichts geht verloren" "Nothing gets lost")" \
    "$(t "ein vorhandenes FHEM bleibt, wie es ist" \
      "an existing FHEM stays as it is")"
  promise "$(t "Ganz bei dir" "All yours")" \
    "$(t "läuft lokal, ohne Konto und ohne Cloud" \
      "runs locally, no account and no cloud")"
  echo
}

# ---------------------------------------------------------------- live progress

STEP_COUNT=5
STEP_TITLE=() STEP_STATUS=() STEP_NOTE=() STEP_TIME=()
# share of the whole installation in percent
STEP_WEIGHT=(3 30 17 42 8)
UI_LINES=0
TICK=0
TIP=0

tips() {
  if [[ "$UI_LANG" == de ]]; then
    TIPS=(
      "Matter-Geräte ohne Zusatzhardware"
      "dein Zuhause auf einen Blick, am Laptop und am Handy"
      "Automationen ohne eine Zeile Code"
      "Zigbee, ESPHome, Tuya, Spotify, Google Cast ..."
      "über 100 Module, dazu Integrationen von Home Assistant"
      "Geräte im Netzwerk, die ein Klick anlegt"
      "deine Geräte in Apple Home, Google Home und Alexa"
      "eine Timeline, die zeigt, was zuhause passiert ist"
      "eine Waschmaschine, die sagt, wenn sie fertig ist"
      "ein Dashboard für das Tablet an der Wand"
    )
  else
    TIPS=(
      "Matter devices, no extra hardware"
      "your home at a glance, on the laptop and the phone"
      "automations without a line of code"
      "Zigbee, ESPHome, Tuya, Spotify, Google Cast ..."
      "more than 100 modules, plus Home Assistant integrations"
      "devices in your network, created with one click"
      "your devices in Apple Home, Google Home and Alexa"
      "a timeline of everything that happened at home"
      "a washing machine that tells you when it's done"
      "a dashboard for the tablet on the wall"
    )
  fi
}

update_width() {
  local size
  size=$( (stty size </dev/tty) 2>/dev/null)
  WIDTH=${size#* } ROWS=${size% *}
  [[ "$ROWS" =~ ^[0-9]+$ ]] || ROWS=24
  [[ "$WIDTH" =~ ^[0-9]+$ ]] && ((WIDTH >= 20)) || WIDTH=80
  ((WIDTH > 100)) && WIDTH=100
}

# elapsed seconds as 1:05
clock() {
  printf -v CLOCK '%d:%02d' $(($1 / 60)) $(($1 % 60))
}

# shortens CUT to the given number of characters
cut_text() {
  local max=$2
  CUT=$1
  if ((${#CUT} > max)); then
    CUT="${CUT:0:$((max > 3 ? max - 3 : 0))}..."
  fi
}

draw() {
  if [[ -n "$RESIZED" && "$RESIZED" != 0 ]]; then
    # the terminal has moved the lines, start on an empty screen
    RESIZED=""
    welcome
  fi
  local out="" i pct=0 total=0 lines=0 symbol color title right pad bar_len done_len bar rest
  ((UI_LINES > 0)) && out=$'\e['"${UI_LINES}A"
  for ((i = 0; i < STEP_COUNT; i++)); do
    title=${STEP_TITLE[$i]} right="" color="" symbol=""
    case "${STEP_STATUS[$i]}" in
      ok) symbol="${GREEN}$S_OK${OFF}" total=$((total + STEP_WEIGHT[i] * 100)) ;;
      warn) symbol="${YELLOW}$S_WARN${OFF}" total=$((total + STEP_WEIGHT[i] * 100)) ;;
      fail) symbol="${RED}$S_FAIL${OFF}" ;;
      run)
        symbol="${BLUE}${SPIN[$((TICK % ${#SPIN[@]}))]}${OFF}" color=$BOLD
        pct=${RUN_PCT:-0}
        total=$((total + STEP_WEIGHT[i] * pct))
        ;;
      *) symbol="${DIM}$S_TODO${OFF}" color=$DIM ;;
    esac
    if [[ "${STEP_STATUS[$i]}" == run ]]; then
      clock $((SECONDS - RUN_START))
      right=$CLOCK
    elif [[ -n "${STEP_TIME[$i]}" ]]; then
      clock "${STEP_TIME[$i]}"
      right=$CLOCK
    fi
    printf -v pad '%*s' $((24 - ${#title} > 1 ? 24 - ${#title} : 1)) ""
    cut_text "${STEP_NOTE[$i]}" $((WIDTH - 38))
    printf -v rest '%*s' $((WIDTH - 32 - ${#CUT} - ${#right} > 0 ? WIDTH - 32 - ${#CUT} - ${#right} : 0)) ""
    out+="  $symbol $color$title$OFF$pad$DIM$CUT$rest$right$OFF"$EOL
    lines=$((lines + 1))
  done

  # what is happening right now
  cut_text "$RUN_DETAIL" $((WIDTH - 6))
  out+=$EOL"  $DIM$CUT$OFF"$EOL
  total=$((total / 100))
  bar_len=$((WIDTH - 16))
  done_len=$((bar_len * total / 100))
  printf -v bar '%*s' "$done_len" ""
  printf -v rest '%*s' $((bar_len - done_len)) ""
  printf -v right '%3d' "$total"
  out+="  $BLUE${bar// /$S_BAR}$OFF$DIM${rest// /$S_REST}$OFF  $BOLD$right %$OFF""$EOL$EOL"
  local tip_title
  tip_title=$(t "Freu dich auf:" "Look forward to:")
  cut_text "${TIPS[$TIP]}" $((WIDTH - 7 - ${#tip_title}))
  # no advertising below an error
  if [[ -n "$STOPPED" ]]; then
    out+=$EOL
  else
    out+="  $YELLOW$S_STAR $tip_title$OFF $CUT"$EOL
  fi
  lines=$((lines + 5))
  UI_LINES=$lines
  printf '%s' "$out"
}

# removes the live area, e.g. to ask something
clear_live() {
  [[ "$TTY" == 1 ]] && ((UI_LINES > 0)) && printf '\e[%sA\e[J' "$UI_LINES"
  UI_LINES=0
}

# one line of normal text
line() {
  local text=$1
  printf '  %s\n' "$text"
}

# values the steps, which run in the background, hand over
put() {
  local key=$1 value=$2
  printf '%s' "$value" >"$WORK/$key.new" && mv "$WORK/$key.new" "$WORK/$key"
}
get() {
  local key=$1
  cat "$WORK/$key" 2>/dev/null
}
# progress <percent of this step> <what is happening>
progress() {
  local percent=$1 text=$2
  put progress "$percent|$text"
}
note() {
  local text=$1
  put note "$text"
}
# ends a step: what went wrong, and what to do about it
fail_step() {
  local error=$1 hint=$2
  echo "FAILED: $error" >&2
  put error "$error"
  put hint "$hint"
  exit 1
}

# run_step <index> <function>
run_step() {
  local index=$1 func=$2 pid ret line start_tip
  rm -f "$WORK/progress" "$WORK/note" "$WORK/error" "$WORK/hint"
  STEP_STATUS[index]=run
  RUN_START=$SECONDS RUN_PCT=0 RUN_DETAIL=""
  printf '\n===== %s: %s\n' "$(date '+%F %T')" "$func" >>"$LOG"
  "$func" >>"$LOG" 2>&1 </dev/null &
  pid=$!
  RUN_PID=$pid

  if [[ "$TTY" == 1 ]]; then
    start_tip=$SECONDS
    while kill -0 "$pid" 2>/dev/null; do
      if [[ -r "$WORK/progress" ]]; then
        line=""
        read -r line <"$WORK/progress"
        [[ "${line%%|*}" =~ ^[0-9]+$ ]] && ((${line%%|*} >= RUN_PCT)) && RUN_PCT=${line%%|*}
        RUN_DETAIL=${line#*|}
      fi
      ((RUN_PCT > 100)) && RUN_PCT=100
      if [[ -n "$CANCELLED" ]]; then
        RUN_DETAIL=$(t "Abbruch: das laufende Paket wird noch fertig installiert ..." \
          "Cancelling: finishing the running package installation ...")
      fi
      draw
      TICK=$((TICK + 1))
      if ((SECONDS - start_tip >= 8)); then
        start_tip=$SECONDS
        TIP=$(((TIP + 1) % ${#TIPS[@]}))
      fi
      sleep 0.15
    done
  else
    printf '[%s/%s] %s ...\n' $((index + 1)) "$STEP_COUNT" "${STEP_TITLE[$index]}"
  fi
  # a signal ends wait early
  while true; do
    wait "$pid"
    ret=$?
    kill -0 "$pid" 2>/dev/null || break
  done
  RUN_PID=""
  STEP_NOTE[index]=$(get note)
  STEP_TIME[index]=$((SECONDS - RUN_START))
  RUN_DETAIL=""
  if [[ "$ret" != 0 ]]; then
    STEP_STATUS[index]=fail STOPPED=1
    [[ "$TTY" == 1 ]] && draw
    show_error
    exit 1
  fi
  STEP_STATUS[index]=ok
  [[ -e "$WORK/warning" ]] && STEP_STATUS[index]=warn && rm -f "$WORK/warning"
  RUN_PCT=0 STOPPED=$CANCELLED
  if [[ "$TTY" == 1 ]]; then
    draw
  else
    printf '      %s%s\n' "OK" "${STEP_NOTE[$index]:+ ($(get note))}"
  fi
  if [[ -n "$CANCELLED" ]]; then
    show_cancelled
    exit 130
  fi
}

show_error() {
  local error hint
  error=$(get error)
  hint=$(get hint)
  echo
  printf '  %s%s %s%s\n' "$RED$BOLD" "$S_FAIL" \
    "${error:-$(t "Das hat leider nicht geklappt" "Unfortunately this didn't work")}" "$OFF"
  if [[ -n "$hint" ]]; then
    fold -s -w $((${WIDTH:-80} - 6)) <<<"$hint" | sed 's/^/    /'
  fi
  echo
  printf '  %s%s%s\n' "$DIM" "$(t "Die letzten Zeilen des Protokolls:" "The last lines of the log:")" "$OFF"
  tail -n 6 "$LOG" | cut -c "1-$((${WIDTH:-80} - 6))" | sed "s/^/    /"
  echo
  printf '  %s\n    %s\n' \
    "$(t "Du kannst den Installer einfach nochmal starten, er macht dort weiter:" \
      "You can simply start the installer again, it goes on from here:")" "$BOLD$INSTALL_LINE$OFF"
  printf '  %s\n    %s\n' "$(t "Ganzes Protokoll:" "Whole log:")" "$LOG"
  printf '  %s\n    %s\n\n' "$(t "Fehler auf GitHub melden, am besten mit dem Protokoll:" \
    "Report the bug on GitHub, best with the log:")" "$BLUE$ISSUES$OFF"
}

show_cancelled() {
  echo
  line "$(t "Abgebrochen. Mit derselben Zeile geht es jederzeit weiter:" \
    "Cancelled. The same line goes on at any time:")"
  printf '    %s\n\n' "$BOLD$INSTALL_LINE$OFF"
}

on_interrupt() {
  CANCELLED=1
  # an interrupted apt leaves half installed packages, let it finish
  if [[ -n "$RUN_PID" ]] && [[ -e "$WORK/apt" ]]; then
    return
  fi
  [[ -n "$RUN_PID" ]] && kill "$RUN_PID" 2>/dev/null
  show_cancelled
  exit 130
}

cleanup() {
  [[ "$TTY" == 1 ]] && printf '\e[?25h'
  [[ -n "$WORK" ]] && rm -rf "$WORK"
}

# ---------------------------------------------------------------- helpers

have() {
  local program=$1
  command -v "$program" >/dev/null 2>&1
}

has_systemd() { [[ -d /run/systemd/system ]] && have systemctl; }

# fetch <url> <file>
fetch() {
  local url=$1 file=$2
  if have curl; then
    curl -fsSL --connect-timeout 15 --retry 3 -o "$file" "$url"
  else
    wget -q -T 15 -t 3 -O "$file" "$url"
  fi
}

package_installed() {
  local package=$1
  [[ "$(dpkg-query -W -f '${Status}' "$package" 2>/dev/null)" == *" installed" ]]
}

# apt_run <from percent> <to percent> <apt-get arguments>: apt-get with live progress
apt_run() {
  local from=$1 to=$2 ret
  shift 2
  touch "$WORK/apt"
  # keep changed config files, wait for a running automatic update
  DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get -q -y \
    -o APT::Status-Fd=3 -o DPkg::Lock::Timeout=600 \
    -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold \
    "$@" 3> >(apt_progress "$from" "$to")
  ret=$?
  rm -f "$WORK/apt"
  return "$ret"
}

# dlstatus:<n>:<percent>:<text> while loading, pmstatus:<package>:<percent>:<text> while installing
apt_progress() {
  local from=$1 to=$2 kind name pct
  while IFS=: read -r kind name pct _; do
    pct=${pct%%.*}
    [[ "$pct" =~ ^[0-9]+$ ]] || continue
    case "$kind" in
      dlstatus)
        progress $((from + (to - from) * pct * 40 / 10000)) "$(t "Lade Pakete" "Downloading packages") ... $pct %"
        ;;
      pmstatus)
        name=${name%%:*}
        progress $((from + (to - from) * (4000 + pct * 60) / 10000)) "$(t "Installiere" "Installing") $name"
        ;;
      *) ;;
    esac
  done
}

# apt_update <from percent> <to percent> [options]
apt_update() {
  local try from=$1 to=$2
  shift 2
  for try in 1 2 3; do
    apt_run "$from" "$to" "$@" update && return 0
    sleep $((try * 3))
  done
  return 1
}

APT_HINT_DE="Prüfe die Internetverbindung. Falls apt selbst ein Problem hat, zeigt es: sudo apt update"
APT_HINT_EN="Please check the internet connection. If apt itself has a problem, this shows it: sudo apt update"

# ---------------------------------------------------------------- talking to FHEM

# curl with the login of an existing FHEM, which must not show up in ps
fhem_curl() {
  local login
  login=$(get login)
  if [[ -n "$login" ]]; then
    login=${login//\\/\\\\}
    curl -skS --noproxy '*' -K <(printf 'user = "%s"\n' "${login//\"/\\\"}") "$@"
  else
    curl -skS --noproxy '*' "$@"
  fi
}

# fhem_cmd <command>: runs a FHEM command, prints the answer
fhem_cmd() {
  local command=$1 limit=${2:-60} url token
  url=$(get url)
  token=$(fhem_curl -m 60 -D - -o /dev/null "$url?XHR=1" | tr -d '\r' | sed -n 's/^X-FHEM-csrfToken: *//Ip')
  fhem_curl -m "$limit" --data-urlencode "cmd=$command" --data-urlencode "fwcsrf=$token" -d XHR=1 "$url"
}

# finds the web address of FHEM on the given port: 0 found, 2 login needed, 1 no FHEM
probe_port() {
  local port=$1 scheme path headers code
  for scheme in http https; do
    headers=$(fhem_curl -m 10 -D - -o /dev/null "$scheme://127.0.0.1:$port/" 2>/dev/null | tr -d '\r')
    [[ -n "$headers" ]] || continue
    if [[ "$headers" == *" 401 "* ]]; then
      put url "$scheme://127.0.0.1:$port/fhem"
      return 2
    fi
    # FHEMWEB sends / to its start page, the attribute webname may change it
    path=$(sed -n 's/^Location: *//Ip' <<<"$headers" | head -n1)
    path=${path#*://*/}
    path=/${path#/}
    path=${path%%\?*}
    [[ "$path" == / ]] && path=/fhem
    headers=$(fhem_curl -m 10 -D - -o /dev/null "$scheme://127.0.0.1:$port$path?XHR=1" 2>/dev/null | tr -d '\r')
    code=$(head -n1 <<<"$headers")
    put url "$scheme://127.0.0.1:$port$path"
    [[ "$code" == *" 401"* ]] && return 2
    grep -qi '^X-FHEM-csrfToken:' <<<"$headers" && return 0
    # csrfToken may be switched off
    [[ "$(fhem_cmd '{"fhem"."py"}' 10 2>/dev/null)" == fhempy* ]] && return 0
  done
  rm -f "$WORK/url"
  return 1
}

# process id of FHEM, sets FHEM_PID. FHEM in a container is another system.
find_fhem_process() {
  local pid cwd
  FHEM_PID="" FHEM_IN_CONTAINER=""
  for pid in $(pgrep -f 'fhem\.pl'); do
    [[ "$(cat "/proc/$pid/comm" 2>/dev/null)" == perl* ]] || continue
    if [[ "$(readlink "/proc/$pid/ns/pid")" != "$(readlink /proc/self/ns/pid)" ]]; then
      FHEM_IN_CONTAINER=1
      continue
    fi
    cwd=$(readlink "/proc/$pid/cwd")
    if [[ -f "$cwd/fhem.pl" ]]; then
      FHEM_PID=$pid FHEM_DIR=$cwd
      return 0
    fi
  done
  return 1
}

# waits until FHEM answers on one of its ports. 0 found, 2 login needed, 1 no answer
find_fhem_web() {
  local seconds=$1 end port ret login_url=""
  end=$((SECONDS + seconds))
  while true; do
    if find_fhem_process; then
      for port in $(ss -Hltnp 2>/dev/null | grep "pid=$FHEM_PID," | awk '{print $4}' | sed 's/.*://' | sort -nu); do
        probe_port "$port"
        ret=$?
        [[ "$ret" == 0 ]] && return 0
        [[ "$ret" == 2 ]] && [[ -z "$login_url" ]] && login_url=$(get url)
      done
      if [[ -n "$login_url" ]]; then
        put url "$login_url"
        return 2
      fi
    fi
    ((SECONDS >= end)) && return 1
    sleep 1
  done
}

# ---------------------------------------------------------------- 1. check

step_check() {
  local name model arch mem free url file
  progress 5 "$(t "Prüfe das System ..." "Checking the system ...")"
  name=$(. /etc/os-release 2>/dev/null && echo "$PRETTY_NAME")
  # "Debian GNU/Linux 13 (trixie)" is too long for the terminal
  name=${name/ GNU\/Linux/}
  name=${name% (*}
  arch=$(uname -m)
  model=$(tr -d '\0' 2>/dev/null </proc/device-tree/model)
  model=${model%% Rev *}
  mem=$(awk '/^MemTotal/ {printf "%.1f", $2 / 1048576}' /proc/meminfo)
  note "${model:+$model $S_DOT }$name $S_DOT $arch $S_DOT $mem GB RAM"
  echo "System: $model $name $arch $mem GB"

  if ! have apt-get || ! have dpkg; then
    fail_step "$(t "Dieses System wird noch nicht unterstützt" "This system isn't supported yet"): ${name:-?}" \
      "$(t "Der Installer braucht Raspberry Pi OS, Debian oder Ubuntu." \
        "The installer needs Raspberry Pi OS, Debian or Ubuntu.")"
  fi

  progress 20 "$(t "Suche ein vorhandenes FHEM ..." "Looking for an existing FHEM ...")"
  find_existing_fhem

  progress 40 "$(t "Prüfe den Speicherplatz ..." "Checking the free space ...")"
  free=$(df -Pm "$(get fhem_dir_parent)" / | awk 'NR > 1 {print $4}' | sort -n | head -n1)
  if ((free < MIN_FREE_MB)); then
    fail_step "$(t "Zu wenig Speicherplatz: $free MB frei, nötig sind $MIN_FREE_MB MB" \
      "Not enough free space: $free MB free, $MIN_FREE_MB MB are needed")" \
      "$(t "Aufräumen hilft oft schon: sudo apt clean" "Cleaning up often helps: sudo apt clean")"
  fi

  file="$WORK/fetched"
  for url in "$REPO_RAW/install_fhempy.pl" "https://pypi.org/simple/fhempy/" \
    $([[ "$(get mode)" == new ]] && echo "$FHEM_DEBIAN/archive.key"); do
    name=${url#*://}
    name=${name%%/*}
    progress 60 "$(t "Prüfe die Verbindung zu" "Checking the connection to") $name ..."
    if ! fetch "$url" "$file"; then
      if (($(date +%Y) < 2026)); then
        fail_step "$(t "Die Uhr dieses Computers geht falsch" "The clock of this computer is wrong"): $(date)" \
          "$(t "Ohne richtige Uhrzeit gibt es keine sichere Verbindung. Zeigt den Zustand: timedatectl" \
            "Secure connections need the right time. This shows its state: timedatectl")"
      fi
      fail_step "$(t "$name ist nicht erreichbar" "$name can't be reached")" \
        "$(t "Prüfe die Internetverbindung dieses Computers und versuche es nochmal." \
          "Please check the internet connection of this computer and try again.")"
    fi
  done
  progress 100 ""
}

# mode: new (install FHEM) or existing (add fhempy only)
find_existing_fhem() {
  local unit_dir ret
  if find_fhem_process; then
    :
  elif [[ -f /opt/fhem/fhem.pl ]]; then
    FHEM_DIR=/opt/fhem
  elif has_systemd; then
    unit_dir=$(systemctl show -p WorkingDirectory --value fhem 2>/dev/null)
    [[ -n "$unit_dir" ]] && [[ -f "$unit_dir/fhem.pl" ]] && FHEM_DIR=$unit_dir
  fi

  if [[ -z "$FHEM_DIR" ]]; then
    put mode new
    put fhem_dir /opt/fhem
    put fhem_dir_parent /
    if [[ -n "$FHEM_IN_CONTAINER" ]]; then
      fail_step "$(t "FHEM läuft hier schon in einem Container" "FHEM already runs in a container here")" \
        "$(t "So kommt fhempy dazu:" "This is how to add fhempy:") https://github.com/fhempy/fhempy/blob/master/docs/docker.md"
    fi
    if has_systemd && systemctl cat fhempy.service >/dev/null 2>&1; then
      fail_step "$(t "Hier läuft schon fhempy für ein FHEM auf einem anderen Computer" \
        "fhempy already runs here for a FHEM on another computer")" \
        "$(t "Führe den Installer auf dem Computer aus, auf dem FHEM läuft oder laufen soll." \
          "Please run the installer on the computer where FHEM runs or should run.")"
    fi
    if have ss && ss -Hltn 2>/dev/null | awk '{print $4}' | grep -q ':8083$'; then
      fail_step "$(t "Port 8083 ist schon von einem anderen Programm belegt" "Port 8083 is already used by another program")" \
        "$(t "FHEM braucht ihn für die Weboberfläche. Das Programm zeigt:" \
          "FHEM needs it for its web interface. This shows the program:") sudo ss -ltnp 'sport = :8083'"
    fi
    return
  fi

  put fhem_dir "$FHEM_DIR"
  put fhem_dir_parent "$FHEM_DIR"
  # started by this installer, but not finished
  if [[ "$(cat "$STATE_DIR/new" 2>/dev/null)" == "$FHEM_DIR" ]]; then
    put mode new
    return
  fi
  put mode existing
  echo "FHEM found in $FHEM_DIR"

  # curl and ss may still be missing, then the web address is searched later
  if have curl && have ss; then
    if [[ -z "$FHEM_PID" ]] && has_systemd; then
      systemctl start fhem 2>/dev/null
    fi
    progress 30 "$(t "Vorhandenes FHEM gefunden, verbinde ..." "Found an existing FHEM, connecting ...")"
    find_fhem_web 30
    ret=$?
    [[ "$ret" == 2 ]] && put need_login 1
  fi
}

# an existing FHEM may have a password, the only thing the installer has to ask for
ask_login() {
  local user password try code message lines=3
  [[ -e "$WORK/need_login" ]] || return 0
  { : </dev/tty; } 2>/dev/null || return 0
  clear_live
  line "$(t "Dein FHEM hat ein Passwort. Bitte melde dich an, um fhempy einzurichten." \
    "Your FHEM has a password. Please log in to set up fhempy.")"
  printf '  %s%s%s\n\n' "$DIM" "$(t "Es wird nur für diese Installation verwendet und nicht gespeichert." \
    "It's only used for this installation and not stored.")" "$OFF"
  for try in 1 2 3; do
    printf '\e[?25h  %s: ' "$(t "Benutzer" "User")"
    IFS= read -r user </dev/tty || break
    printf '  %s: ' "$(t "Passwort" "Password")"
    IFS= read -rs password </dev/tty || break
    printf '\n\e[?25l\n'
    lines=$((lines + 3))
    put login "$user:$password"
    # a busy FHEM may answer late, that's not a wrong password
    code=$(fhem_curl -m 60 -o /dev/null -w '%{http_code}' "$(get url)?XHR=1" 2>/dev/null)
    if [[ "$code" == [23]* ]]; then
      rm -f "$WORK/need_login"
      # the questions are answered, take them off the screen
      printf '\e[%sA\e[J' "$lines"
      RESIZED=$TTY
      return 0
    fi
    lines=$((lines + 2))
    rm -f "$WORK/login"
    message=$(t "Das hat FHEM nicht angenommen." "FHEM didn't accept this.")
    [[ "$code" == 000 ]] && message=$(t "FHEM antwortet gerade nicht, bitte nochmal." "FHEM doesn't answer right now, please try again.")
    printf '  %s%s%s\n\n' "$YELLOW" "$message" "$OFF"
  done
  # with the wrong password the last message goes, the result says what's left
  RESIZED=$TTY
}

fresh_ui_missing() {
  [[ "$(fhem_cmd '{scalar(grep { ($defs{$_}{FHEMPYTYPE} // "") eq "fresh_ui" } keys %defs)}' 2>/dev/null | head -n1)" == 0 ]]
}

# the look of an existing FHEM is the decision of its owner. Asked before the long
# steps, so that nobody has to wait for the question.
ask_fresh_ui() {
  local answer
  [[ -z "$FRESH_UI_ASKED" ]] && [[ "$(get mode)" == existing ]] || return 0
  [[ -e "$WORK/url" ]] && [[ ! -e "$WORK/need_login" ]] || return 0
  { : </dev/tty; } 2>/dev/null || return 0
  fresh_ui_missing || return 0
  FRESH_UI_ASKED=1
  # nothing of the login stays above the question
  if [[ -n "$RESIZED" && "$RESIZED" != 0 ]]; then
    RESIZED=""
    welcome
  fi
  clear_live
  printf '  %s%s%s\n' "$BOLD" "$(t "Möchtest du auch die neue Oberfläche Fresh UI?" \
    "Would you like the new look Fresh UI, too?")" "$OFF"
  line "$(t "Modern und schnell, am Laptop und am Handy. Deine Geräte und Räume bleiben." \
    "Modern and fast, on the laptop and the phone. Your devices and rooms stay.")"
  printf '  %s%s%s\n\n' "$DIM" "$(t "Zurück zur bisherigen Ansicht geht es jederzeit mit einem Schalter." \
    "A switch brings the previous look back at any time.")" "$OFF"
  while true; do
    printf '\e[?25h  %s ' "$(t "Fresh UI einschalten? [J/n]" "Switch on Fresh UI? [Y/n]")"
    if ! IFS= read -r answer </dev/tty; then
      answer=n
      echo
    fi
    case "$answer" in
      "" | [JjYy] | [Jj][Aa] | [Yy][Ee][Ss])
        put want_fresh_ui 1
        break
        ;;
      [Nn] | [Nn][Ee][Ii][Nn] | [Nn][Oo]) break ;;
      *) ;; # asks again
    esac
  done
  printf '\e[?25l'
  # the question is answered, take it off the screen
  RESIZED=$TTY
}

# ---------------------------------------------------------------- 2. packages

step_packages() {
  local package wanted=() essential=() before
  # needed by FHEM and by the installation of fhempy
  essential=(ca-certificates curl sudo iproute2 procps python3 python3-venv)
  # FHEM decodes messages of fhempy much faster with it
  wanted=("${essential[@]}" libcpanel-json-xs-perl)
  # some Bluetooth modules and piclock build their Python libraries
  wanted+=(bluez libbluetooth-dev libglib2.0-dev libdbus-1-dev libcairo2-dev build-essential autoconf
    libffi-dev libssl-dev libjpeg-dev zlib1g-dev python3-dev git)
  # fhempy has no ffmpeg (cameras) of its own for 32-bit systems
  [[ "$(dpkg --print-architecture)" == armhf ]] && wanted+=(ffmpeg)

  progress 1 "$(t "Lade die Paketlisten ..." "Loading the package lists ...")"
  # a broken source of another program must not stop the installation
  apt_update 1 12 || echo "apt-get update failed, trying to install the packages anyway"
  # PyGObject (eq3bt pairing) builds against libgirepository-2.0 on newer systems
  if apt-cache show libgirepository-2.0-dev >/dev/null 2>&1; then
    wanted+=(libgirepository-2.0-dev)
  else
    wanted+=(libgirepository1.0-dev)
  fi

  local missing=()
  for package in "${wanted[@]}"; do
    package_installed "$package" || missing+=("$package")
  done
  before=$(dpkg-query -f '.\n' -W | wc -l)
  if ((${#missing[@]} > 0)); then
    echo "Installing ${missing[*]}"
    if ! apt_run 12 100 install --no-install-recommends "${missing[@]}"; then
      echo "Not all packages could be installed, trying the essential ones"
      apt_run 60 100 install --no-install-recommends "${essential[@]}" ||
        fail_step "$(t "Die Systempakete konnten nicht installiert werden" \
          "The system packages couldn't be installed")" "$(t "$APT_HINT_DE" "$APT_HINT_EN")"
      touch "$WORK/warning"
      note "$(t "ohne Pakete für Bluetooth-Module" "without packages for Bluetooth modules")"
      return 0
    fi
  fi
  before=$(($(dpkg-query -f '.\n' -W | wc -l) - before))
  if ((before > 0)); then
    note "$before $(t "Pakete installiert" "packages installed")"
  else
    note "$(t "alles schon da" "everything already there")"
  fi
}

# ---------------------------------------------------------------- 3. FHEM

step_fhem() {
  local dir version ret
  if [[ "$(get mode)" == existing ]]; then
    step_existing_fhem
    return
  fi
  dir=/opt/fhem
  mkdir -p "$STATE_DIR"
  echo "$dir" >"$STATE_DIR/new"
  # before FHEM starts, so that it gets the permissions with its first start
  allow_bluetooth_capabilities

  if ! package_installed fhem; then
    # the way described on debian.fhem.de. The fhem package removes this source
    # after the installation, FHEM is updated with its own update command.
    progress 2 "$(t "Verbinde mit der offiziellen FHEM-Quelle ..." "Connecting to the official FHEM source ...")"
    install -d -m 0755 /etc/apt/keyrings
    fetch "$FHEM_DEBIAN/archive.key" "$WORK/archive.key" ||
      fail_step "$(t "debian.fhem.de ist nicht erreichbar" "debian.fhem.de can't be reached")" \
        "$(t "Versuche es bitte in ein paar Minuten nochmal." "Please try again in a few minutes.")"
    install -m 0644 "$WORK/archive.key" /etc/apt/keyrings/debianfhemde.asc
    echo "deb [signed-by=/etc/apt/keyrings/debianfhemde.asc] $FHEM_DEBIAN/nightly/ /" \
      >/etc/apt/sources.list.d/debianfhemde.list
    # only this source, the others were just loaded
    if ! apt_update 5 15 -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/debianfhemde.list \
      -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0 ||
      ! apt_run 15 85 install --no-install-recommends fhem; then
      # a source which doesn't work would disturb every apt update
      rm -f /etc/apt/sources.list.d/debianfhemde.list
      fail_step "$(t "FHEM konnte nicht installiert werden" "FHEM couldn't be installed")" \
        "$(t "$APT_HINT_DE" "$APT_HINT_EN")"
    fi
    rm -f /etc/apt/sources.list.d/debianfhemde.list
  fi

  progress 88 "$(t "Starte FHEM ..." "Starting FHEM ...")"
  add_groups fhem
  if has_systemd; then
    if [[ ! -f /etc/systemd/system/fhem.service ]]; then
      # the package only sets up an init script if it doesn't recognize systemd
      [[ -x /etc/init.d/fhem ]] && /etc/init.d/fhem stop noaptmark
      install -m 0644 "$dir/contrib/init-scripts/fhem.service" /etc/systemd/system/fhem.service
    fi
    systemctl daemon-reload
    systemctl enable fhem
    # a restart gives FHEM the groups and permissions
    systemctl restart fhem || fail_step "$(t "FHEM startet nicht" "FHEM doesn't start")" "sudo journalctl -u fhem"
  elif ! find_fhem_process; then
    /etc/init.d/fhem start noaptmark
  fi
  progress 92 "$(t "Warte auf FHEM ..." "Waiting for FHEM ...")"
  find_fhem_web 180
  ret=$?
  [[ "$ret" == 0 ]] || fail_step "$(t "FHEM antwortet nicht" "FHEM doesn't answer")" \
    "$(t "Das FHEM-Protokoll liegt in" "The FHEM log is in") $dir/log"
  version=$(fhem_cmd version | sed -n 's/^Latest Revision: *\([0-9][0-9]*\).*/\1/p' | head -n1)
  note "$(t "läuft" "running")${version:+ $S_DOT $(t "Stand" "revision") $version}"
}

step_existing_fhem() {
  local ret
  progress 20 "$(t "Verbinde mit deinem FHEM ..." "Connecting to your FHEM ...")"
  if [[ ! -e "$WORK/need_login" ]]; then
    find_fhem_web 60
    ret=$?
    if [[ "$ret" == 2 ]]; then
      touch "$WORK/need_login"
    elif [[ "$ret" != 0 ]]; then
      fail_step "$(t "Dein FHEM in $(get fhem_dir) antwortet nicht" "Your FHEM in $(get fhem_dir) doesn't answer")" \
        "$(t "Starte FHEM und dann den Installer nochmal. Es braucht eine Weboberfläche (FHEMWEB)." \
          "Please start FHEM and then the installer again. It needs a web interface (FHEMWEB).")"
    fi
  fi
  find_fhem_process
  put fhem_user "$(stat -c %U "/proc/$FHEM_PID" 2>/dev/null)"
  note "$(t "vorhanden, bleibt unverändert" "already there, stays as it is")"
}

# ---------------------------------------------------------------- 4. fhempy

# name of the BindingsIo device of the fhempy on this computer
LOCAL_NAME='{join(",", grep { $defs{$_}{TYPE} eq "BindingsIo" && $defs{$_}{localBinding} } sort keys %defs)}'

step_fhempy() {
  local name state end number from=5 since pct
  if [[ -e "$WORK/need_login" ]]; then
    # no login to FHEM, the end shows the line to paste
    touch "$WORK/warning"
    note "$(t "eine Zeile fehlt noch, siehe unten" "one line is left, see below")"
    return 0
  fi
  progress 2 "$(t "Lade die fhempy-Module für FHEM ..." "Downloading the fhempy modules for FHEM ...")"
  name=$(fhem_cmd "$LOCAL_NAME" | head -n1)
  name=${name%%,*}
  if [[ -n "$name" ]] && [[ -n "$(fhem_cmd "{ReadingsVal(\"$name\",\"version\",\"\")}" | head -n1)" ]]; then
    put fhempy_name "$name"
    put already_there 1
    note "$(fhempy_version "$name") $S_DOT $(t "lief schon" "was already running")"
    return 0
  fi
  # unsaved changes of the user are not saved by the installer
  put unsaved "$(fhem_cmd '{int(@main::structChangeHist)}' | head -n1)"

  echo "FHEM command: $FHEMPY_LINE"
  fhem_cmd "$FHEMPY_LINE" 600 | sed -e 's/<[^>]*>//g' | head -n 5 | cut -c1-300
  name=$(fhem_cmd "$LOCAL_NAME" | head -n1)
  name=${name%%,*}
  [[ -n "$name" ]] || fail_step "$(t "Die fhempy-Module konnten nicht in FHEM geladen werden" \
    "The fhempy modules couldn't be loaded into FHEM")" \
    "$(t "Meist hilft es, den Installer nochmal zu starten." "Starting the installer again mostly helps.")"
  put fhempy_name "$name"

  # up to 15 minutes on an old Raspberry Pi
  end=$((SECONDS + 2700)) since=$SECONDS
  while true; do
    [[ -n "$(fhem_cmd "{ReadingsVal(\"$name\",\"version\",\"\")}" | head -n1)" ]] && break
    state=$(fhem_cmd "{ReadingsVal(\"$name\",\"state\",\"\")}" | head -n1)
    if [[ "$state" == *failed* ]]; then
      fail_step "$(t "fhempy konnte nicht installiert werden" "fhempy couldn't be installed")" "${state#*failed: }"
    fi
    ((SECONDS >= end)) && fail_step "$(t "fhempy ist nach 45 Minuten noch nicht fertig" \
      "fhempy isn't ready after 45 minutes")" "$(t "Zustand in FHEM" "State in FHEM"): $state"
    number=$(sed -n 's/^Installing fhempy: \([1-4]\)\/4.*/\1/p' <<<"$state")
    case "$number" in
      1) pct=10 state=$(t "Lade uv, den schnellen Paketmanager für Python ..." "Downloading uv, the fast package manager for Python ...") ;;
      2) pct=18 state=$(t "Richte ein eigenes Python nur für fhempy ein ..." "Setting up a Python just for fhempy ...") ;;
      3) pct=30 state=$(t "Installiere fhempy, das dauert auf einem Raspberry Pi ein paar Minuten ..." \
        "Installing fhempy, this takes some minutes on a Raspberry Pi ...") ;;
      4) pct=80 state=$(t "Starte fhempy ..." "Starting fhempy ...") ;;
      *) pct=5 state=$(t "Bereite fhempy vor ..." "Preparing fhempy ...") ;;
    esac
    ((pct != from)) && since=$SECONDS from=$pct
    # these parts report nothing in between, go on slowly towards the next one
    case "$pct" in 30) number=48 ;; 80) number=18 ;; *) number=7 ;; esac
    progress $((pct + number * (SECONDS - since) / (SECONDS - since + 45))) "$state"
    sleep 1
  done
  note "$(fhempy_version "$name") $S_DOT $(t "läuft" "running")"
}

fhempy_version() {
  local device=$1
  printf 'Version %s' "$(fhem_cmd "{ReadingsVal(\"$device\",\"version\",\"\")}" | head -n1)"
}

# ---------------------------------------------------------------- 5. permissions, look, password

add_groups() {
  local user=$1 group
  for group in bluetooth gpio; do
    getent group "$group" >/dev/null && usermod -aG "$group" "$user"
  done
}

# fhempy runs as child of FHEM: scan and reset Bluetooth adapters without root
allow_bluetooth_capabilities() {
  has_systemd || return 0
  mkdir -p /etc/systemd/system/fhem.service.d
  cat >/etc/systemd/system/fhem.service.d/fhempy.conf <<'EOF'
# written by the fhempy installer: Bluetooth without root,
# see https://github.com/fhempy/fhempy/blob/master/docs/bluetooth.md
[Service]
AmbientCapabilities=CAP_NET_ADMIN CAP_NET_RAW
EOF
}

# the Bluetooth auto recovery of fhempy may restart bluetoothd as last resort
allow_bluetooth_restart() {
  local user=$1 file="$WORK/sudoers" systemctl
  systemctl=$(command -v systemctl)
  [[ -n "$systemctl" ]] && [[ -d /etc/sudoers.d ]] && have visudo || return 0
  echo "$user ALL=NOPASSWD: $systemctl restart bluetooth" >"$file"
  visudo -cqf "$file" && install -m 0440 "$file" /etc/sudoers.d/fhempy-bluetooth
}

# lets the module system_update install updates, only through its own helper
install_update_helper() {
  local user=$1 helper
  has_systemd || return 0
  helper=$(find "$(get fhem_dir)/.fhempy" -path '*/fhempy/lib/system_update/helper.py' -print -quit 2>/dev/null)
  [[ -n "$helper" ]] && python3 -I "$helper" install "$user"
}

# easy to type on a phone: no 0/O, 1/l
new_password() {
  local raw
  raw=$(LC_ALL=C tr -dc 'a-hjkmnp-z2-9' </dev/urandom | head -c 12)
  printf '%s-%s-%s' "${raw:0:4}" "${raw:4:4}" "${raw:8:4}"
}

# switch_on_fresh_ui <from percent> <to percent>: fails if it isn't on the page in time
switch_on_fresh_ui() {
  local from=$1 to=$2 end=$((SECONDS + 180)) text
  text=$(t "Schalte Fresh UI ein ..." "Switching on Fresh UI ...")
  progress "$from" "$text"
  fhem_cmd 'define fresh_ui fhempy fresh_ui'
  until fhem_curl -m 20 "$(get url)" | grep -q fresh_ui; do
    if ((SECONDS >= end)); then
      echo "Fresh UI isn't on the page yet"
      return 1
    fi
    sleep 1
    progress $((from + (to - from) * (SECONDS - end + 180) / 180)) "$text"
  done
}

step_finish() {
  local user=fhem password end name
  [[ "$(get mode)" == existing ]] && user=$(get fhem_user)

  progress 5 "$(t "Erlaube Bluetooth ohne root ..." "Allowing Bluetooth without root ...")"
  if have rfkill; then rfkill unblock bluetooth; fi
  if [[ -n "$user" ]] && [[ "$user" != root ]]; then
    allow_bluetooth_restart "$user"
    if [[ "$(get mode)" == existing ]]; then
      add_groups "$user"
      if has_systemd && systemctl cat fhem.service >/dev/null 2>&1; then
        [[ -e /etc/systemd/system/fhem.service.d/fhempy.conf ]] || put restart_later 1
        allow_bluetooth_capabilities
        systemctl daemon-reload
      fi
    fi
    progress 15 "$(t "Bereite sichere System-Updates vor ..." "Preparing safe system updates ...")"
    install_update_helper "$user"
  fi

  name=$(get fhempy_name)
  if [[ "$(get mode)" == existing ]]; then
    note "$(t "Bluetooth, System-Updates" "Bluetooth, system updates")"
    if [[ -e "$WORK/want_fresh_ui" ]]; then
      # fhempy was there before, then nobody has looked for unsaved changes yet
      [[ -e "$WORK/unsaved" ]] || put unsaved "$(fhem_cmd '{int(@main::structChangeHist)}' | head -n1)"
      if switch_on_fresh_ui 30 90; then
        put fresh_ui_on 1
        note "$(t "Fresh UI, Bluetooth, System-Updates" "Fresh UI, Bluetooth, system updates")"
      else
        touch "$WORK/warning"
      fi
    fi
    fresh_ui_missing && put offer_fresh_ui 1
    if [[ -n "$name" ]] && [[ "$(get unsaved)" == 0 ]]; then
      fhem_cmd save
    elif [[ -n "$(get unsaved)" ]]; then
      put save_later 1
    fi
    return 0
  fi

  [[ "$UI_LANG" == de ]] && fhem_cmd 'attr global language DE'
  # the checklist for everything else: rooms, devices, dashboard, backup
  fhem_cmd 'define fhempy_start fhempy getting_started'
  # fhempy creates it itself after a minute, but then it isn't saved
  fhem_cmd 'define fhempy_discovery fhempy autodiscovery'
  switch_on_fresh_ui 30 80 || touch "$WORK/warning"

  # an allowed device is only there if somebody protected this FHEM already
  if [[ -z "$NO_PASSWORD" ]] &&
    [[ "$(fhem_cmd '{scalar(grep { $defs{$_}{TYPE} eq "allowed" } keys %defs)}' | head -n1)" == 0 ]]; then
    progress 85 "$(t "Setze ein Passwort ..." "Setting a password ...")"
    password=$(new_password)
    fhem_cmd 'define allowed_WEB allowed'
    fhem_cmd 'attr allowed_WEB validFor WEB'
    # keep people logged in for a year, the browser would ask again after every start
    fhem_cmd 'attr allowed_WEB basicAuthExpiry 365'
    fhem_cmd "set allowed_WEB basicAuth fhem $password" >/dev/null
    put login "fhem:$password"
    if [[ "$(curl -s --noproxy '*' -m 20 -o /dev/null -w '%{http_code}' "$(get url)")" == 401 ]] &&
      [[ "$(fhem_cmd '{"fhem"."py"}')" == fhempy* ]]; then
      put password "$password"
    else
      echo "The password doesn't work, removing it again"
      rm -f "$WORK/login"
      touch "$WORK/warning" "$WORK/no_password"
      fhem_cmd 'delete allowed_WEB'
    fi
  fi
  # it sets its attributes when its libraries are installed, save them too
  progress 90 "$(t "Suche Geräte in deinem Zuhause ..." "Looking for devices in your home ...")"
  end=$((SECONDS + 180))
  until [[ -n "$(fhem_cmd '{AttrVal("fhempy_discovery", "icon", "")}' | head -n1)" ]] || ((SECONDS >= end)); do
    sleep 1
  done
  progress 95 "$(t "Speichere die Einstellungen ..." "Saving the settings ...")"
  fhem_cmd save
  rm -f "$STATE_DIR/new"
  if [[ -e "$WORK/password" ]]; then
    note "$(t "Fresh UI, Passwort, Bluetooth, Updates" "Fresh UI, password, Bluetooth, updates")"
  else
    note "$(t "Fresh UI, Bluetooth, Updates" "Fresh UI, Bluetooth, updates")"
  fi
}

# ---------------------------------------------------------------- the end

frame_line() {
  # $1 text, $2 color
  local pad
  printf -v pad '%*s' $((FRAME - ${#1} - 2 > 0 ? FRAME - ${#1} - 2 : 0)) ""
  if [[ "$UI_UTF8" == 1 ]]; then
    printf '  %s│%s  %s%s%s%s%s│%s\n' "$YELLOW" "$OFF" "$2" "$1" "$OFF" "$pad" "$YELLOW" "$OFF"
  else
    printf '    %s%s%s\n' "$2" "$1" "$OFF"
  fi
}

frame_edge() {
  local bar
  printf -v bar '%*s' "$FRAME" ""
  if [[ "$UI_UTF8" == 1 ]]; then
    printf '  %s%s%s%s%s\n' "$YELLOW" "$1" "${bar// /─}" "$2" "$OFF"
  else
    echo
  fi
}

show_done() {
  local url ip host password address
  clock "$SECONDS"
  url=$(get url)
  ip=$(hostname -I 2>/dev/null | awk '{print $1}')
  address=${url/127.0.0.1/${ip:-localhost}}
  host=""
  # http://<name>.local works with avahi, Raspberry Pi OS has it
  if has_systemd && systemctl is-active -q avahi-daemon; then
    host=${url/127.0.0.1/$(hostname).local}
  fi
  password=$(get password)
  FRAME=$((WIDTH - 6 > 62 ? 62 : WIDTH - 6))

  # only the result stays: the finished steps, the address and what's next
  if [[ "$TTY" == 1 ]]; then
    clear_screen
    banner
  fi
  local i pad
  for ((i = 0; i < STEP_COUNT; i++)); do
    [[ "$TTY" == 1 ]] || break
    # a small terminal keeps its lines for the address and the password
    ((ROWS >= 36)) || [[ "${STEP_STATUS[$i]}" == warn ]] || continue
    printf -v pad '%*s' $((24 - ${#STEP_TITLE[i]} > 1 ? 24 - ${#STEP_TITLE[i]} : 1)) ""
    cut_text "${STEP_NOTE[$i]}" $((WIDTH - 30))
    if [[ "${STEP_STATUS[$i]}" == warn ]]; then
      printf '  %s%s%s ' "$YELLOW" "$S_WARN" "$OFF"
    else
      printf '  %s%s%s ' "$GREEN" "$S_OK" "$OFF"
    fi
    printf '%s%s%s%s%s\n' "${STEP_TITLE[$i]}" "$pad" "$DIM" "$CUT" "$OFF"
  done
  echo

  if [[ -e "$WORK/need_login" ]]; then
    printf '  %s%s%s\n' "$BOLD" "$(t "Fast fertig, ein Schritt fehlt noch." "Almost done, one step is left.")" "$OFF"
    printf '  %s\n\n    %s\n\n' "$(t "Dein FHEM ist mit einem Passwort geschützt. Füge diese Zeile in das Befehlsfeld von FHEM ein:" \
      "Your FHEM is protected by a password. Paste this line into the command field of FHEM:")" "$BLUE$FHEMPY_LINE$OFF"
    return
  fi

  frame_edge "╭" "╮"
  if [[ "$(get mode)" == new ]]; then
    frame_line "$S_STAR $(t "Willkommen zuhause! Dein Smart Home ist bereit." "Welcome home! Your smart home is ready.")" "$BOLD"
  elif [[ -e "$WORK/already_there" ]]; then
    frame_line "$S_STAR $(t "Alles eingerichtet, fhempy läuft in deinem FHEM." "All set, fhempy runs in your FHEM.")" "$BOLD"
  else
    frame_line "$S_STAR $(t "Geschafft! Dein FHEM hat jetzt fhempy." "Done! Your FHEM now has fhempy.")" "$BOLD"
  fi
  frame_line "" ""
  frame_line "$(t "Öffne im Browser, am Computer oder am Handy:" "Open in your browser, on the computer or the phone:")" ""
  frame_line "$address" "$BLUE$BOLD"
  [[ -n "$host" ]] && frame_line "$host" "$BLUE"
  if [[ -n "$password" ]]; then
    frame_line "" ""
    frame_line "$(t "Benutzer   fhem" "User       fhem")" ""
    frame_line "$(t "Passwort   " "Password   ")$password" "$BOLD"
    frame_line "$(t "Bitte notieren, es wird nur hier angezeigt." "Please write it down, it's only shown here.")" "$DIM"
  fi
  frame_edge "╰" "╯"
  echo
  if [[ -e "$WORK/no_password" ]]; then
    printf '  %s%s %s%s\n\n' "$YELLOW" "$S_WARN" "$(t "Das Passwort konnte nicht gesetzt werden, FHEM ist im Heimnetz offen." \
      "The password couldn't be set, FHEM is open in your home network.")" "$OFF"
  fi

  line "$BOLD$(t "So geht es weiter" "What's next")$OFF"
  if [[ "$(get mode)" == new ]]; then
    next_line "$(t "„Erste Schritte“ führt dich durch Räume, Geräte und Backup:" \
      "\"Getting started\" leads you through rooms, devices and backup:")"
    printf '    %s%s?detail=fhempy_start%s\n' "$BLUE" "$address" "$OFF"
    next_line "$(t "Gefundene Geräte legst du mit einem Klick an" "Create the devices it found with one click")"
  else
    [[ -e "$WORK/save_later" ]] && next_line "$(t "In FHEM „Save config“ drücken, es gab schon ungespeicherte Änderungen" \
      "Press \"Save config\" in FHEM, there were unsaved changes before")"
    [[ -e "$WORK/fresh_ui_on" ]] && next_line "$(t "Bisherige Ansicht zurückholen: set fresh_ui disable WEB" \
      "Bring the previous look back: set fresh_ui disable WEB")"
    [[ -e "$WORK/offer_fresh_ui" ]] && next_line "$(t "Neue Oberfläche einschalten:" "Switch on the new look:") define fresh_ui fhempy fresh_ui"
    next_line "$(t "Module installieren: „+ Install modules“ im Raum fhempy" \
      "Install modules: \"+ Install modules\" in the room fhempy")"
    [[ -e "$WORK/restart_later" ]] && next_line "$(t "Bluetooth-Rechte gelten nach dem nächsten Neustart von FHEM" \
      "Bluetooth permissions apply after the next restart of FHEM")"
  fi
  next_line "$(t "Fragen und Antworten: forum.fhem.de" "Questions and answers: forum.fhem.de")"
  next_line "$(t "Fehler auf GitHub melden:" "Report bugs on GitHub:") $BLUE$ISSUES$OFF"
  printf '\n  %s%s%s' "$BOLD" "$(t "Viel Freude mit deinem Smart Home!" "Enjoy your smart home!")" "$OFF"
  printf '\n  %s%s%s\n\n' "$DIM" "$(t "Installiert in $CLOCK Minuten $S_DOT Protokoll: $LOG" \
    "Installed in $CLOCK minutes $S_DOT log: $LOG")" "$OFF"
}

next_line() { printf '  %s%s%s %s\n' "$BLUE" "$S_ARROW" "$OFF" "$1"; }

# ---------------------------------------------------------------- start

usage() {
  cat <<EOF
Installs FHEM and fhempy on Raspberry Pi OS, Debian and Ubuntu.
An existing FHEM stays as it is, only fhempy is added.

  $INSTALL_LINE
  $INSTALL_LINE -s -- [options]

  --lang de|en     language of the installer and of a new FHEM
  --no-password    a new FHEM gets no password
  --help           this text
EOF
}

# starts this script again as root. It has no file when it's piped into bash.
become_root() {
  local script
  if ! have sudo; then
    printf '  %s\n\n    %s\n    %s\n\n' \
      "$(t "Bitte als root starten, sudo ist hier nicht installiert:" "Please start it as root, sudo isn't installed here:")" \
      "su -" "$INSTALL_LINE"
    exit 1
  fi
  if ! sudo -n true 2>/dev/null; then
    line "$(t "Für Systempakete und Rechte braucht der Installer dein Passwort für sudo." \
      "The installer needs your sudo password for system packages and permissions.")"
    printf '  %s%s%s\n\n' "$DIM" "$(t "Die Frage kommt von sudo, der Installer sieht dein Passwort nicht." \
      "sudo itself asks for it, the installer doesn't see your password.")" "$OFF"
  fi
  script=$(mktemp) || exit 1
  {
    declare -p REPO_RAW FHEM_DEBIAN FHEMPY_LINE INSTALL_LINE ISSUES LOG STATE_DIR MIN_FREE_MB LOCAL_NAME \
      APT_HINT_DE APT_HINT_EN STEP_COUNT STEP_TITLE STEP_STATUS STEP_NOTE STEP_TIME STEP_WEIGHT UI_LINES TICK TIP
    declare -f
    echo 'main "$@"'
  } >"$script"
  sudo env "TERM=$TERM" "COLORTERM=$COLORTERM" "NO_COLOR=$NO_COLOR" "UI_UTF8=$UI_UTF8" \
    "UI_LANG=$UI_LANG" "NO_PASSWORD=$NO_PASSWORD" "WELCOMED=1" bash "$script"
  local ret=$?
  rm -f "$script"
  exit "$ret"
}

main() {
  while (($# > 0)); do
    case "$1" in
      --lang)
        UI_LANG=$2
        shift
        [[ "$UI_LANG" == de || "$UI_LANG" == en ]] || { usage && exit 2; }
        ;;
      --no-password) NO_PASSWORD=1 ;;
      --help | -h) usage && exit 0 ;;
      *) usage && exit 2 ;;
    esac
    shift
  done
  choose_language
  setup_look
  update_width
  # as root again: takes the question for the sudo password off the screen
  [[ -n "$WELCOMED" ]] && [[ "$TTY" != 1 ]] || welcome
  [[ "$(id -u)" == 0 ]] || become_root

  SECONDS=0
  umask 022
  WORK=$(mktemp -d /run/fhempy-install.XXXXXX 2>/dev/null || mktemp -d) || exit 1
  trap cleanup EXIT
  trap on_interrupt INT TERM
  # goes on if the SSH connection breaks, starting it again shows the result
  trap '' HUP
  exec 9>/run/fhempy-install.lock
  if have flock && ! flock -n 9; then
    printf '  %s %s\n\n' "$(t "Der Installer läuft schon. Protokoll:" "The installer is already running. Log:")" "$LOG"
    exit 1
  fi
  printf '\n########## %s fhempy installer\n' "$(date '+%F %T')" >>"$LOG" || exit 1
  chmod 0644 "$LOG"

  tips
  trap 'update_width; RESIZED=1' WINCH
  TIP=$((RANDOM % ${#TIPS[@]}))
  STEP_TITLE=(
    "$(t "System prüfen" "Check the system")"
    "$(t "Systempakete" "System packages")"
    "FHEM"
    "fhempy"
    "$(t "Rechte und Oberfläche" "Permissions and look")"
  )
  [[ "$TTY" == 1 ]] && printf '\e[?25l'
  run_step 0 step_check
  ask_login
  ask_fresh_ui
  run_step 1 step_packages
  run_step 2 step_fhem
  ask_login
  ask_fresh_ui
  run_step 3 step_fhempy
  run_step 4 step_finish
  show_done
}

# everything is read before anything runs, also when it's piped into bash
main "$@"
