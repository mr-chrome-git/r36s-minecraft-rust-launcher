#!/bin/bash
# =============================================================================
#  Minecraft Rust Edition - launcher v1.1 Fast & Smooth (R36S Ports menu)
#
#  This is ONLY a launcher. No Minecraft/Horizon game files are inside it.
#  Play starts the Horizon R36S port (ports/Horizon.sh) if you installed it
#  by converting your OWN Minecraft Java 26.3 on your PC. See
#  README-CHROME.txt for the setup steps. Do not share the converted
#  horizon/resources folder - it is made from your game.
#
#  Install: copy the whole "ports" folder contents into roms/ports on the
#  card (EASYROMS/roms/ports). Then: Ports > Minecraft Rust Edition.
#  Controls: D-pad = move, A = choose, B = back.
#  In game: SELECT+START = quit, X = crafting, Y = classic inventory.
#  Log: roms/minecraft-rust-launcher.log   Made for R36S / dArkOSRE.
# =============================================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
ACTION_FILE="${MC_RUST_ACTION_FILE:-/tmp/minecraft-rust-action.txt}"
export MC_RUST_ACTION_FILE="$ACTION_FILE"

# Ports folders to search (colon list; MC_RUST_SEARCH_ROOTS is for tests).
SEARCH_ROOTS="${MC_RUST_SEARCH_ROOTS:-/roms/ports:/roms2/ports}"
IFS=':' read -r -a ROOTS <<< "$SEARCH_ROOTS"

LOG="${MC_RUST_LOG:-/roms/minecraft-rust-launcher.log}"
if ! touch "$LOG" 2>/dev/null; then LOG="/tmp/minecraft-rust-launcher.log"; touch "$LOG" 2>/dev/null; fi
export MC_RUST_LOG="$LOG"
Log() { echo "[$(date '+%H:%M:%S')] $*" >> "$LOG" 2>/dev/null; }

# --- Horizon discovery (same rules as ui.py) ---------------------------------
H_ROOT=""; H_SH=""; H_BIN=""; H_RES=""; H_GAME=""
H_HAS_SH=0; H_HAS_BIN=0; H_RES_COUNT=0; H_READY=0; H_MISSING=""

CountFiles() { # $1 = dir -> number of files under it (0 if missing)
  if [ -d "$1" ]; then
    find "$1" -type f 2>/dev/null | wc -l | tr -d ' '
  else
    echo 0
  fi
}

FindHorizon() {
  local root sh bin res game has_sh has_bin res_count score
  local best_score=-1
  H_ROOT=""; H_READY=0; H_HAS_SH=0; H_HAS_BIN=0; H_RES_COUNT=0
  for root in "${ROOTS[@]}"; do
    [ -n "$root" ] || continue
    sh="$root/Horizon.sh"; bin="$root/horizon/horizon-official"
    res="$root/horizon/resources"; game="$root/horizon/game"
    has_sh=0; has_bin=0
    [ -f "$sh" ] && has_sh=1
    [ -f "$bin" ] && has_bin=1
    res_count=$(CountFiles "$res")
    score=$((has_sh + has_bin))
    [ "$res_count" -gt 0 ] && score=$((score + 1))
    if [ "$score" -gt "$best_score" ]; then
      best_score=$score
      H_ROOT="$root"; H_SH="$sh"; H_BIN="$bin"; H_RES="$res"; H_GAME="$game"
      H_HAS_SH=$has_sh; H_HAS_BIN=$has_bin; H_RES_COUNT=$res_count
    fi
    if [ "$has_sh" = 1 ] && [ "$has_bin" = 1 ] && [ "$res_count" -gt 0 ]; then
      H_ROOT="$root"; H_SH="$sh"; H_BIN="$bin"; H_RES="$res"; H_GAME="$game"
      H_HAS_SH=1; H_HAS_BIN=1; H_RES_COUNT=$res_count; H_READY=1
      break
    fi
  done
  [ -n "$H_ROOT" ] || H_ROOT="/roms/ports"
  H_SH="$H_ROOT/Horizon.sh"; H_BIN="$H_ROOT/horizon/horizon-official"
  H_RES="$H_ROOT/horizon/resources"; H_GAME="$H_ROOT/horizon/game"
  H_MISSING=""
  [ "$H_HAS_SH" = 1 ] || H_MISSING="${H_MISSING}Horizon.sh (in ports); "
  [ "$H_HAS_BIN" = 1 ] || H_MISSING="${H_MISSING}horizon/horizon-official (the game program); "
  [ "$H_RES_COUNT" -gt 0 ] || H_MISSING="${H_MISSING}horizon/resources (converted from your Minecraft 26.3); "
  H_MISSING="${H_MISSING%; }"
  Log "horizon root=$H_ROOT ready=$H_READY sh=$H_HAS_SH bin=$H_HAS_BIN resources=$H_RES_COUNT missing: ${H_MISSING:-none}"
}

CheckText() {
  FindHorizon
  local worlds="not made yet" free glibc
  if [ -d "$H_GAME" ]; then
    worlds="$(find "$H_GAME" -mindepth 1 -maxdepth 1 2>/dev/null | wc -l | tr -d ' ') item(s)"
  fi
  free=$(df -h "$H_ROOT" 2>/dev/null | awk 'NR==2 {print $4}')
  [ -n "$free" ] || free="unknown"
  glibc=$(ldd --version 2>/dev/null | head -1)
  [ -n "$glibc" ] || glibc="unknown"
  echo "Ports folder: $H_ROOT"
  if [ "$H_HAS_SH" = 1 ]; then echo "Horizon.sh: OK"; else echo "Horizon.sh: MISSING"; fi
  if [ "$H_HAS_BIN" = 1 ]; then echo "horizon-official: OK"; else echo "horizon-official: MISSING"; fi
  if [ "$H_RES_COUNT" -gt 0 ]; then echo "resources: OK ($H_RES_COUNT files)"; else echo "resources: MISSING or empty"; fi
  echo "worlds (horizon/game): $worlds"
  echo "Free space on card: $free"
  echo "glibc: $glibc"
  if [ "$H_READY" = 1 ]; then echo "Ready to play: YES"; else echo "Ready to play: NO"; echo "Missing: $H_MISSING"; fi
}

SetupText() {
  echo "Minecraft is not set up on this card yet."
  echo ""
  echo "Missing: $H_MISSING"
  echo ""
  echo "On your PC:"
  echo "1. Make + run Minecraft Java 26.3 once"
  echo "   (exactly 26.3, not 26.4)."
  echo "2. Download Horizon-R36H zip from"
  echo "   github.com/Herbeth-LKS/minecraft-java-r36s"
  echo "   (Releases page)."
  echo "3. Run CONVERT-WINDOWS.bat in that zip."
  echo "4. Copy everything in its sdcard/ports"
  echo "   into ports on this card."
  echo "5. Come back here and press Play."
  echo ""
  echo "Do not share the converted resources"
  echo "folder - it is made from your game."
}

# Settings lines in Horizon.sh. The port is tuned for 60 fps (3 chunks
# render distance, 55% resolution), so 60 = fast & smooth; 30 is only
# cooler / easier on battery. HORIZON_LOOK_EASE=1 = smooth camera,
# PROTECT_GRAPHICS=1 = keep the port's tuned graphics settings.
GetSetting() { # $1 = key -> value (last assignment wins, like sourcing)
  local v=""
  [ -f "$H_SH" ] && v=$(grep -E "^[[:space:]]*$1[[:space:]]*=" "$H_SH" 2>/dev/null | tail -1 \
    | sed -E "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*\"?([0-9]+)\"?.*/\1/")
  echo "$v"
}
GetFPS() { GetSetting FPS; }

PresetStatus() { # echoes ON or OFF
  if [ "$(GetSetting FPS)" = "60" ] && [ "$(GetSetting HORIZON_LOOK_EASE)" = "1" ] \
     && [ "$(GetSetting PROTECT_GRAPHICS)" = "1" ]; then
    echo "ON"
  else
    echo "OFF"
  fi
}

# Set KEY=value lines in Horizon.sh. Args: KEY=value [KEY=value ...]
# Replaces every existing line for each key, adds missing keys after the
# shebang. One-time backup, never deletes anything. Idempotent.
ApplySettings() {
  FindHorizon
  if [ "$H_HAS_SH" != 1 ]; then
    echo "Horizon.sh is not installed yet. Do the Setup first (press Play)."
    return 1
  fi
  local backup tmp ins pair key val
  backup="$H_SH.bak-minecraft-rust"
  if [ ! -e "$backup" ]; then cp "$H_SH" "$backup" 2>>"$LOG" && Log "settings backup made: $backup"; fi
  tmp="$H_SH.tmp-minecraft-rust"
  ins="$H_SH.ins-minecraft-rust"
  : > "$ins"
  for pair in "$@"; do
    key="${pair%%=*}"
    grep -qE "^[[:space:]]*$key[[:space:]]*=" "$H_SH" 2>/dev/null || echo "$pair" >> "$ins"
  done
  # Replace existing lines for the wanted keys (all occurrences).
  awk -v pairs="$*" '
    BEGIN { n = split(pairs, a, " "); for (i = 1; i <= n; i++) {
              split(a[i], kv, "="); want[kv[1]] = kv[2] } }
    {
      line = $0
      if (match(line, /^[[:space:]]*(FPS|HORIZON_LOOK_EASE|PROTECT_GRAPHICS)[[:space:]]*=/)) {
        k = substr(line, RSTART, RLENGTH)
        gsub(/[[:space:]=]/, "", k)
        if (k in want) { print k "=" want[k]; next }
      }
      print line
    }' "$H_SH" > "$tmp" 2>>"$LOG"
  if [ ! -s "$tmp" ]; then
    rm -f "$tmp" "$ins"
    echo "Could not save Horizon.sh. Your old file was not changed."
    return 1
  fi
  # Add missing keys after the shebang (or at the top if there is none).
  if [ -s "$ins" ]; then
    if head -1 "$tmp" | grep -q '^#!'; then
      awk -v ins="$ins" 'NR == 1 { print; while ((getline l < ins) > 0) print l; next } { print }' \
        "$tmp" > "$tmp.2" 2>>"$LOG" && mv "$tmp.2" "$tmp"
    else
      cat "$ins" "$tmp" > "$tmp.2" 2>>"$LOG" && mv "$tmp.2" "$tmp"
    fi
  fi
  rm -f "$ins"
  if [ -s "$tmp" ] && mv "$tmp" "$H_SH" 2>>"$LOG"; then
    Log "settings set $* in $H_SH"
    return 0
  fi
  rm -f "$tmp"
  echo "Could not save Horizon.sh. Your old file was not changed."
  return 1
}

ToggleFPS() { # echoes a result message; edits only the FPS= line
  FindHorizon
  if [ "$H_HAS_SH" != 1 ]; then echo "Horizon.sh is not installed yet. Do the Setup first (press Play)."; return 1; fi
  local cur new
  cur=$(GetFPS)
  if [ "$cur" = "30" ]; then new=60; else new=30; fi
  if ApplySettings "FPS=$new" >/dev/null; then
    Log "fps ${cur:-unset} -> $new in $H_SH"
    echo "FPS set to $new. (60 = fast & smooth, best on R36S. 30 = cooler, more battery. Keep render distance at 3 chunks - raising it drops FPS.)"
    return 0
  fi
  echo "Could not save Horizon.sh. Your old file was not changed."
  return 1
}

ApplyFastSmooth() { # Fast & Smooth preset; echoes a result message
  FindHorizon
  if [ "$H_HAS_SH" != 1 ]; then echo "Horizon.sh is not installed yet. Do the Setup first (press Play)."; return 1; fi
  if ApplySettings "FPS=60" "HORIZON_LOOK_EASE=1" "PROTECT_GRAPHICS=1" >/dev/null; then
    Log "fast & smooth preset applied in $H_SH"
    echo "Fast & Smooth preset ON! FPS 60, smooth camera, tuned graphics protected. Keep render distance at 3 chunks - raising it drops FPS."
    return 0
  fi
  echo "Could not save Horizon.sh. Your old file was not changed."
  return 1
}

BackupWorlds() { # echoes a result message; never deletes anything
  FindHorizon
  local count dest_dir name dest
  count=0
  [ -d "$H_GAME" ] && count=$(find "$H_GAME" -mindepth 1 -maxdepth 1 2>/dev/null | wc -l | tr -d ' ')
  if [ "$count" -eq 0 ]; then
    echo "No worlds yet, Chrome. Play once and make a world, then Backup worlds will save it in ports/minecraft-rust-backups/."
    return 1
  fi
  dest_dir="$H_ROOT/minecraft-rust-backups"
  mkdir -p "$dest_dir" 2>>"$LOG" || { echo "Could not make ports/minecraft-rust-backups/."; return 1; }
  name="worlds-$(date '+%Y%m%d-%H%M%S').tar.gz"
  dest="$dest_dir/$name"
  [ -e "$dest" ] && dest="$dest_dir/worlds-$(date '+%Y%m%d-%H%M%S')-$$.tar.gz" && name="$(basename "$dest")"
  if tar -czf "$dest" -C "$H_ROOT/horizon" game >>"$LOG" 2>&1; then
    Log "backup done: $dest"
    echo "Worlds backed up! $name in ports/minecraft-rust-backups/. Nothing was deleted."
    return 0
  fi
  echo "Backup failed. Your worlds were not changed. Log: roms/minecraft-rust-launcher.log"
  return 1
}

# --- test / dry-run modes (not used by the Ports menu) -----------------------
case "${1:-}" in
  --check)
    CheckText
    [ "$H_READY" = 1 ] && exit 0 || exit 2
    ;;
  --fast-smooth)
    ApplyFastSmooth && exit 0 || exit 2
    ;;
  --toggle-fps)
    ToggleFPS && exit 0 || exit 2
    ;;
  --dry-play)
    FindHorizon
    if [ "$H_READY" = 1 ]; then
      echo "WOULD EXEC: bash \"$H_SH\""
      exit 0
    fi
    SetupText
    exit 2
    ;;
esac

# --- R36S screen / input setup (proven pattern) ------------------------------
cd /tmp || exit 1
CURR_TTY="/dev/tty1"
sudo chmod 666 "$CURR_TTY" 2>/dev/null
reset
printf "\e[?25l" > "$CURR_TTY"
export TERM=linux
export XDG_RUNTIME_DIR="/run/user/$UID/"

if [[ ! -e "/dev/input/by-path/platform-odroidgo2-joypad-event-joystick" ]]; then
  sudo setfont /usr/share/consolefonts/Lat7-TerminusBold22x11.psf.gz 2>/dev/null
else
  sudo setfont /usr/share/consolefonts/Lat7-Terminus16.psf.gz 2>/dev/null
fi

BACKTITLE="Minecraft Rust Edition v1.1 - R36S"
width=46

Cleanup() {
  pgrep -f gptokeyb | sudo xargs kill -9 2>/dev/null
  printf "\033c" > "$CURR_TTY" 2>/dev/null
  if [[ ! -e "/dev/input/by-path/platform-odroidgo2-joypad-event-joystick" ]]; then
    sudo setfont /usr/share/consolefonts/Lat7-Terminus20x10.psf.gz 2>/dev/null
  fi
}
trap Cleanup EXIT

StartGptokeyb() {
  sudo chmod 666 /dev/uinput 2>/dev/null
  export SDL_GAMECONTROLLERCONFIG_FILE="/opt/inttools/gamecontrollerdb.txt"
  pgrep -f gptokeyb | sudo xargs kill -9 2>/dev/null
  if [ -x /opt/inttools/gptokeyb ]; then
    /opt/inttools/gptokeyb -1 "Minecraft Rust Edition.sh" -c "/opt/inttools/keys.gptk" > /dev/null 2>&1 &
  fi
}
StopGptokeyb() { pgrep -f gptokeyb | sudo xargs kill -9 2>/dev/null; }

Msg() {
  dialog --backtitle "$BACKTITLE" --timeout 120 --msgbox "$1" "${2:-14}" $width > "$CURR_TTY"
}

PlayHorizon() { # $1 = Horizon.sh path; cleans up input/tty, then execs it
  local sh="$1" dir
  dir="$(dirname "$sh")"
  Log "launching Horizon: $sh"
  StopGptokeyb
  printf "\033c" > "$CURR_TTY" 2>/dev/null
  trap - EXIT
  # dArkOSRE fix: libEGL.so.1 is glvnd/Mesa, GPU needs Mali directly.
  if [ -e /usr/lib/aarch64-linux-gnu/libMali.so ]; then
    mkdir -p /tmp/horizon-eglfix
    ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libEGL.so.1
    ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libEGL.so
    ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libGLESv2.so.2
    ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libGLESv2.so
    export LD_LIBRARY_PATH="/tmp/horizon-eglfix${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export EGL_PLATFORM=gbm
  fi
  cd "$dir" || cd /tmp
  # bash (not direct exec): the FAT card may not keep the +x bit.
  exec bash "$sh"
}

DialogPlay() {
  FindHorizon
  if [ "$H_READY" = 1 ]; then
    PlayHorizon "$H_SH"
  else
    Msg "$(SetupText)" 24
  fi
}

DialogSettings() {
  while true; do
    FindHorizon
    local fps look protect preset choice
    fps=$(GetFPS); [ -n "$fps" ] || fps="not set"
    look=$(GetSetting HORIZON_LOOK_EASE); [ -n "$look" ] || look="-"
    protect=$(GetSetting PROTECT_GRAPHICS); [ -n "$protect" ] || protect="-"
    preset=$(PresetStatus)
    choice=$(dialog --backtitle "$BACKTITLE" \
      --title " Settings " --no-collapse --clear \
      --timeout 300 \
      --ok-label "CHOOSE" --cancel-label "BACK" \
      --menu "60 = fast & smooth (best on R36S).\n30 = cooler, more battery.\nKeep render distance 3 chunks -\nraising it drops FPS.\n\nNow: FPS=$fps smooth camera=$look\ngraphics protect=$protect" 20 $width 4 \
      preset "Fast & Smooth preset (now: $preset)" \
      fps    "FPS: $fps (A toggles 30/60)" \
      back   "Back" \
      2>&1 > "$CURR_TTY") || return 0
    case "$choice" in
      preset) Msg "$(ApplyFastSmooth)" 12 ;;
      fps)    Msg "$(ToggleFPS)" 12 ;;
      back|"") return 0 ;;
    esac
  done
}

DialogMenu() {
  StartGptokeyb
  printf "\033c" > "$CURR_TTY"
  dialog --clear 2>/dev/null
  while true; do
    FindHorizon
    local fps choice
    fps=$(GetFPS); [ -n "$fps" ] || fps="not set"
    choice=$(dialog --backtitle "$BACKTITLE" \
      --title " Minecraft Rust Edition " --no-collapse --clear \
      --timeout 300 \
      --ok-label "CHOOSE" --cancel-label "EXIT" \
      --menu "Now on R36S!\nA = choose, D-pad = move, B = exit" 18 $width 8 \
      play     "Play" \
      settings "Settings (FPS: $fps)" \
      controls "Controls" \
      check    "Check files" \
      backup   "Backup worlds" \
      exit     "Exit" \
      2>&1 > "$CURR_TTY") || exit 0
    case "$choice" in
      play)     DialogPlay ;;
      settings) DialogSettings ;;
      controls) Msg "In the game:\n  SELECT + START = quit\n  X = controller crafting\n  Y = classic inventory\n\nIn crafting:\n  D-pad = move in the grid\n  A = pick up / put down\n  B = back / close\n\nIn this launcher:\n  D-pad = move, A = choose, B = back" 18 ;;
      check)    Msg "$(CheckText)" 16 ;;
      backup)   Msg "$(BackupWorlds)" 12 ;;
      exit|"")  exit 0 ;;
    esac
  done
}

# --- start -------------------------------------------------------------------
{
  echo "=== Minecraft Rust Edition launcher $(date) ==="
  uname -a
} >> "$LOG" 2>&1
FindHorizon

UI_PY=""
for cand in "$SCRIPT_DIR/minecraft-rust-launcher/ui.py" \
            /roms/ports/minecraft-rust-launcher/ui.py \
            /roms2/ports/minecraft-rust-launcher/ui.py; do
  [ -f "$cand" ] && { UI_PY="$cand"; break; }
done
Log "ui.py: ${UI_PY:-NOT FOUND}"

if [ -n "$UI_PY" ] && command -v python3 >/dev/null 2>&1; then
  # Graphical UI reads buttons directly (evdev/pygame); gptokeyb would
  # double-input, so it stays off until/unless dialog fallback is needed.
  StopGptokeyb
  sudo chmod 666 /dev/fb0 /dev/input/event* 2>/dev/null
  rm -f "$ACTION_FILE"
  python3 "$UI_PY" >>"$LOG" 2>&1
  rc=$?
  Log "graphical UI exited rc=$rc"
  if [ $rc -eq 10 ] && [ -f "$ACTION_FILE" ]; then
    IFS=$'\t' read -r action horizon_sh < "$ACTION_FILE"
    rm -f "$ACTION_FILE"
    if [ "$action" = "play" ] && [ -n "$horizon_sh" ] && [ -f "$horizon_sh" ]; then
      PlayHorizon "$horizon_sh"
    fi
    Log "play action invalid: action=$action path=$horizon_sh"
    DialogMenu
  elif [ $rc -eq 0 ]; then
    exit 0
  else
    Log "graphical UI unavailable - dialog fallback"
    DialogMenu
  fi
else
  Log "no ui.py/python3 - dialog fallback"
  DialogMenu
fi
