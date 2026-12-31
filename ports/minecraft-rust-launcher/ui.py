#!/usr/bin/env python3
# Minecraft Rust Edition launcher UI v1.1 Fast & Smooth for R36S (640x480).
#
# Launcher only: no Minecraft/Horizon game files are bundled or downloaded.
# Play launches the separately installed Horizon R36S port
# (ports/Horizon.sh) if the user has converted their own Minecraft 26.3.
# Background is drawn procedurally (blocky dirt/grass style, no Mojang art).
#
# Renderer: pygame if importable, else /dev/fb0 framebuffer, else exit 3
# (the shell script then falls back to a dialog menu). Stdlib only otherwise.
# Static screens: redraw only when something changes (light, no lag).
#
# Exit codes: 0 quit, 10 play (Horizon.sh path in the action file),
#             3 graphical UI unavailable -> dialog fallback.
# Modes:  --preview [out.png] [screen]   render one screen to PNG, no R36S
#         --check                        print file check, exit 0 ready / 2 not
#         --fast-smooth / --toggle-fps   apply preset / toggle FPS (tests)
import os, sys, time, math, struct, zlib, base64, re, shutil, tarfile, select
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from fontdata import FONTDATA
except Exception:
    FONTDATA = {}

W, H = 640, 480
ACTION_FILE = os.environ.get("MC_RUST_ACTION_FILE", "/tmp/minecraft-rust-action.txt")

def _pick_log():
    env = os.environ.get("MC_RUST_LOG")
    if env:
        return env
    if os.path.isdir("/roms"):
        return "/roms/minecraft-rust-launcher.log"
    return "/tmp/minecraft-rust-launcher.log"
LOG = _pick_log()

_log_fh = None
def log(*a):
    global _log_fh
    try:
        if _log_fh is None:
            _log_fh = open(LOG, "a", buffering=8192)
        _log_fh.write("[ui %s] %s\n" % (time.strftime("%H:%M:%S"),
                                        " ".join(str(x) for x in a)))
        _log_fh.flush()
    except Exception:
        pass

# ---------------- Horizon install discovery / actions ----------------
def search_roots():
    """Ports folders to look in. MC_RUST_SEARCH_ROOTS (colon list) is for tests."""
    env = os.environ.get("MC_RUST_SEARCH_ROOTS")
    if env:
        return [p for p in env.split(":") if p]
    return ["/roms/ports", "/roms2/ports"]

def _count_files(path, cap=100000):
    n = 0
    try:
        for _root, _dirs, files in os.walk(path):
            n += len(files)
            if n >= cap:
                break
    except Exception:
        pass
    return n

def inspect_root(root):
    """What Horizon pieces exist under one ports folder."""
    sh = os.path.join(root, "Horizon.sh")
    binary = os.path.join(root, "horizon", "horizon-official")
    resources = os.path.join(root, "horizon", "resources")
    game = os.path.join(root, "horizon", "game")
    info = {
        "root": root, "sh": sh, "binary": binary,
        "resources": resources, "game": game,
        "has_sh": os.path.isfile(sh),
        "has_binary": os.path.isfile(binary),
        "resources_count": _count_files(resources) if os.path.isdir(resources) else 0,
        "has_game": os.path.isdir(game),
        "game_entries": 0,
    }
    if info["has_game"]:
        try:
            info["game_entries"] = len(os.listdir(game))
        except Exception:
            pass
    info["ready"] = bool(info["has_sh"] and info["has_binary"]
                         and info["resources_count"] > 0)
    info["score"] = (int(info["has_sh"]) + int(info["has_binary"])
                     + int(info["resources_count"] > 0))
    return info

def find_horizon(roots=None):
    """Best candidate: a ready install wins, else the most complete one,
    else the first ports folder that exists (for messages / backups)."""
    infos = [inspect_root(r) for r in (roots or search_roots())]
    for info in infos:
        if info["ready"]:
            return info
    best = max(infos, key=lambda i: i["score"]) if infos else None
    if best and best["score"] > 0:
        return best
    for info in infos:
        if os.path.isdir(info["root"]):
            return info
    return infos[0] if infos else inspect_root("/roms/ports")

def missing_pieces(info):
    missing = []
    if not info["has_sh"]:
        missing.append("Horizon.sh (in ports)")
    if not info["has_binary"]:
        missing.append("horizon/horizon-official (the game program)")
    if info["resources_count"] == 0:
        missing.append("horizon/resources (converted from your Minecraft 26.3)")
    return missing

def glibc_version():
    try:
        import ctypes
        libc = ctypes.CDLL("libc.so.6")
        libc.gnu_get_libc_version.restype = ctypes.c_char_p
        v = libc.gnu_get_libc_version()
        if v:
            return v.decode("ascii", "ignore")
    except Exception:
        pass
    try:
        import platform
        name, ver = platform.libc_ver()
        if ver:
            return "%s %s" % (name or "glibc", ver)
    except Exception:
        pass
    return "unknown"

def check_lines(info=None):
    info = info or find_horizon()
    lines = []
    lines.append("Ports folder: %s" % info["root"])
    lines.append("Horizon.sh: %s" % ("OK" if info["has_sh"] else "MISSING"))
    lines.append("horizon-official: %s" % ("OK" if info["has_binary"] else "MISSING"))
    if info["resources_count"] > 0:
        lines.append("resources: OK (%d files)" % info["resources_count"])
    else:
        lines.append("resources: MISSING or empty")
    if info["has_game"]:
        lines.append("worlds (horizon/game): %d item(s)" % info["game_entries"])
    else:
        lines.append("worlds (horizon/game): not made yet")
    try:
        free = shutil.disk_usage(info["root"] if os.path.isdir(info["root"]) else "/").free
        lines.append("Free space on card: %.1f GB" % (free / 1e9))
    except Exception:
        lines.append("Free space on card: unknown")
    lines.append("glibc: %s" % glibc_version())
    lines.append("Ready to play: %s" % ("YES" if info["ready"] else "NO - see Setup"))
    return lines

# Settings lines in Horizon.sh. The port is tuned for 60 fps (3 chunks
# render distance, 55% resolution), so 60 = fast & smooth; 30 is only
# cooler / easier on battery. HORIZON_LOOK_EASE=1 = smooth camera,
# PROTECT_GRAPHICS=1 = keep the port's tuned graphics settings.
FAST_SMOOTH_PRESET = {"FPS": 60, "HORIZON_LOOK_EASE": 1,
                      "PROTECT_GRAPHICS": 1}
SETTING_RE = re.compile(
    r"^\s*(FPS|HORIZON_LOOK_EASE|PROTECT_GRAPHICS)\s*=\s*\"?(\d+)\"?\s*(#.*)?$")
FPS_RE = re.compile(r"^(\s*FPS\s*=\s*)\"?(\d+)\"?\s*(#.*)?$")

def get_settings(sh_path):
    """Current FPS / HORIZON_LOOK_EASE / PROTECT_GRAPHICS values (or None).
    Last assignment wins, like the shell sourcing Horizon.sh."""
    values = dict.fromkeys(FAST_SMOOTH_PRESET)
    try:
        for line in open(sh_path, "r", errors="ignore"):
            m = SETTING_RE.match(line.rstrip("\n"))
            if m:
                values[m.group(1)] = int(m.group(2))
    except Exception:
        pass
    return values

def get_fps(sh_path):
    return get_settings(sh_path)["FPS"]

def preset_is_on(values):
    return all(values.get(k) == v for k, v in FAST_SMOOTH_PRESET.items())

def apply_settings(sh_path, wanted):
    """Set KEY=value lines in Horizon.sh: replace every existing line for
    each key, add missing keys after the shebang. One-time backup
    (Horizon.sh.bak-minecraft-rust), never deletes anything.
    Returns (ok, message). Idempotent."""
    if not os.path.isfile(sh_path):
        return False, "Horizon.sh is not installed yet."
    try:
        with open(sh_path, "r", errors="ignore") as f:
            lines = f.readlines()
    except Exception as e:
        return False, "Could not read Horizon.sh: %s" % e
    backup = sh_path + ".bak-minecraft-rust"
    try:
        if not os.path.exists(backup):
            shutil.copyfile(sh_path, backup)
            log("settings backup made:", backup)
    except Exception as e:
        log("settings backup failed", e)
    seen = set()
    for i, line in enumerate(lines):
        m = SETTING_RE.match(line.rstrip("\n"))
        if m and m.group(1) in wanted:
            lines[i] = "%s=%d\n" % (m.group(1), wanted[m.group(1)])
            seen.add(m.group(1))
    missing = ["%s=%d\n" % (k, wanted[k]) for k in wanted if k not in seen]
    if missing:
        at = 1 if lines and lines[0].startswith("#!") else 0
        lines[at:at] = missing
    tmp = sh_path + ".tmp-minecraft-rust"
    try:
        with open(tmp, "w") as f:
            f.writelines(lines)
        os.replace(tmp, sh_path)
    except Exception as e:
        try:
            os.remove(tmp)
        except Exception:
            pass
        return False, "Could not save Horizon.sh: %s" % e
    log("settings set", wanted, "in", sh_path)
    return True, "Saved."

def set_fps(sh_path, fps):
    """Edit only the FPS= line in Horizon.sh. Returns (ok, message)."""
    if fps not in (30, 60):
        return False, "FPS must be 30 or 60."
    ok, msg = apply_settings(sh_path, {"FPS": fps})
    return ok, ("FPS set to %d." % fps if ok else msg)

def apply_fast_smooth_preset(sh_path):
    """Fast & Smooth preset: FPS=60 + smooth camera + protected graphics.
    Returns (ok, message)."""
    ok, msg = apply_settings(sh_path, dict(FAST_SMOOTH_PRESET))
    if not ok:
        return ok, msg
    return True, ("Fast & Smooth preset ON: FPS 60, smooth camera, "
                  "tuned graphics protected. Keep render distance "
                  "at 3 chunks - raising it drops FPS.")

def backup_worlds(info=None):
    """tar.gz horizon/game into ports/minecraft-rust-backups/. Never deletes.
    Returns (ok, message lines)."""
    info = info or find_horizon()
    if not info["has_game"] or info["game_entries"] == 0:
        return False, ["No worlds yet, Chrome.",
                       "",
                       "Play once and make a world,",
                       "then Backup worlds will save it here:",
                       "ports/minecraft-rust-backups/"]
    dest_dir = os.path.join(info["root"], "minecraft-rust-backups")
    name = "worlds-%s.tar.gz" % time.strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(dest_dir, name)
    try:
        os.makedirs(dest_dir, exist_ok=True)
        if os.path.exists(dest):  # same second: do not overwrite an old backup
            dest = os.path.join(dest_dir, "worlds-%s-%d.tar.gz"
                                % (time.strftime("%Y%m%d-%H%M%S"), os.getpid()))
            name = os.path.basename(dest)
        with tarfile.open(dest, "w:gz") as tar:
            tar.add(info["game"], arcname="game")
        size = os.path.getsize(dest)
    except Exception as e:
        log("backup failed", e)
        return False, ["Backup failed:", str(e)[:60],
                       "", "Your worlds were not changed."]
    log("backup done:", dest, size)
    return True, ["Worlds backed up!",
                  "",
                  name,
                  "Size: %.1f MB" % (size / 1e6),
                  "Saved in ports/minecraft-rust-backups/",
                  "",
                  "Nothing was deleted."]

SETUP_LINES = [
    "Minecraft is not set up yet.",
    "",
    "On your PC:",
    "1. Run Minecraft Java 26.3 once",
    "   (exactly 26.3, not 26.4).",
    "2. Download Horizon-R36H zip:",
    "   github.com/Herbeth-LKS/",
    "   minecraft-java-r36s (Releases)",
    "3. Run CONVERT-WINDOWS.bat.",
    "4. Copy its sdcard/ports contents",
    "   into ports on this card.",
    "5. Come back and press Play.",
    "",
    "Do not share the converted",
    "resources folder - it is your game.",
]

def missing_short(info):
    out = []
    if not info["has_sh"]:
        out.append("Horizon.sh")
    if not info["has_binary"]:
        out.append("horizon-official")
    if info["resources_count"] == 0:
        out.append("resources")
    return out

CONTROLS_LINES = [
    "In the game:",
    "  SELECT + START = quit to menu",
    "  X = controller crafting",
    "  Y = classic inventory",
    "",
    "In crafting:",
    "  D-pad = move in the grid",
    "  A = pick up / put down",
    "  B = back / close",
    "",
    "In this launcher:",
    "  D-pad = move    A = choose",
    "  B = back",
]

# ---------------- canvas ----------------
_glyph_cache = {}
def _glyph(fn, ch):
    key = (fn, ch)
    if key in _glyph_cache:
        return _glyph_cache[key]
    f = FONTDATA.get(fn)
    g = (f["g"].get(ch) or f["g"].get("?")) if f else None
    if not g:
        _glyph_cache[key] = None
        return None
    adv, ox, oy, gw, gh, data = g
    raw = zlib.decompress(base64.b85decode(data))
    rows = []
    for yy in range(gh):
        base = yy * gw; runs = []; xx = 0
        while xx < gw:
            a = raw[base + xx]
            if a <= 24:
                xx += 1; continue
            if a >= 250:
                x0 = xx
                while xx < gw and raw[base + xx] >= 250:
                    xx += 1
                runs.append((x0, xx, 255))
            else:
                runs.append((xx, xx + 1, a)); xx += 1
        if runs:
            rows.append((yy, runs))
    out = (adv, ox, oy, rows)
    _glyph_cache[key] = out
    return out

class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)
    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * W + x0) * 3
            self.buf[i:i + len(row)] = row
    def blend_rect(self, x, y, w, h, c, alpha):
        """alpha 0-255 of colour c over what is already there."""
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        inv = 255 - alpha
        for yy in range(y0, y1):
            i = (yy * W + x0) * 3
            for _xx in range(x0, x1):
                self.buf[i]     = (c[0] * alpha + self.buf[i] * inv) // 255
                self.buf[i + 1] = (c[1] * alpha + self.buf[i + 1] * inv) // 255
                self.buf[i + 2] = (c[2] * alpha + self.buf[i + 2] * inv) // 255
                i += 3
    def outline(self, x, y, w, h, c, t=2):
        self.rect(x, y, w, t, c); self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c); self.rect(x + w - t, y, t, h, c)
    def text_w(self, s, fn, scale=1):
        f = FONTDATA.get(fn)
        if not f:
            return len(s) * 8 * scale
        return sum(f["g"].get(ch, f["g"]["?"])[0] for ch in s) * scale
    def text(self, x, y, s, fn, c, scale=1):
        f = FONTDATA.get(fn)
        if not f:
            return x
        cx = x; col = bytes(c)
        for ch in s:
            g = _glyph(fn, ch)
            if not g:
                continue
            adv, ox, oy, rows = g
            for yy, runs in rows:
                py = y + (oy + yy) * scale
                if py + scale <= 0 or py >= H:
                    continue
                for x0, x1, alpha in runs:
                    px = cx + (ox + x0) * scale
                    pw = (x1 - x0) * scale
                    if scale == 1 and alpha < 250:
                        if 0 <= px < W and 0 <= py < H:
                            i = (py * W + px) * 3
                            for k in range(3):
                                self.buf[i + k] = (c[k] * alpha
                                                   + self.buf[i + k] * (255 - alpha)) // 255
                    elif alpha >= 110:
                        self.rect(px, py, pw, scale, c)
            cx += adv * scale
        return cx
    def text_shadow(self, x, y, s, fn, c, scale=1, shadow=(38, 38, 38)):
        off = max(2, scale)
        self.text(x + off, y + off, s, fn, shadow, scale)
        return self.text(x, y, s, fn, c, scale)
    def text_center(self, y, s, fn, c, scale=1, shadow=True):
        x = (W - self.text_w(s, fn, scale)) // 2
        if shadow:
            self.text_shadow(x, y, s, fn, c, scale)
        else:
            self.text(x, y, s, fn, c, scale)
        return x
    def save_png(self, path):
        raw = b"".join(b"\x00" + bytes(self.buf[y * W * 3:(y + 1) * W * 3])
                       for y in range(H))
        def chunk(t, d):
            cc = t + d
            return (struct.pack(">I", len(d)) + cc
                    + struct.pack(">I", zlib.crc32(cc) & 0xffffffff))
        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)

WHITE = (255, 255, 255); GREY = (205, 205, 205); YELLOW = (255, 255, 85)
GREEN_TXT = (120, 255, 120)

def _hash2(x, y):
    n = (x * 374761393 + y * 668265263) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return (n ^ (n >> 16)) & 0xff

DIRT = [(96, 68, 45), (86, 60, 39), (104, 74, 49), (78, 54, 36), (92, 64, 42)]
DIRT_DARK = (58, 40, 26); DIRT_LIGHT = (122, 90, 60)
GRASS = [(94, 157, 52), (84, 143, 46), (104, 168, 58), (76, 132, 42)]

def draw_background(cv):
    """Procedural blocky dirt with grass strips top and bottom. No game art."""
    tile = 32; cell = 8
    for by in range(0, H, tile):
        for bx in range(0, W, tile):
            for cy in range(tile // cell):
                for cx in range(tile // cell):
                    x = bx + cx * cell; y = by + cy * cell
                    h = _hash2(x // cell, y // cell)
                    if y < 20 or y >= H - 20:      # grass top / bottom strip
                        c = GRASS[h % len(GRASS)]
                        if h > 225:
                            c = (130, 195, 80)
                    elif y < 36 or y >= H - 36:    # grass edge over dirt
                        c = GRASS[h % len(GRASS)] if h % 3 else DIRT[h % len(DIRT)]
                    else:
                        c = DIRT[h % len(DIRT)]
                        if h > 232:
                            c = DIRT_LIGHT
                        elif h < 18:
                            c = DIRT_DARK
                    cv.rect(x, y, cell, cell, c)
            cv.outline(bx, by, tile, tile, (52, 37, 25), 1)
    cv.blend_rect(0, 0, W, H, (0, 0, 0), 52)  # darken so text/buttons pop

def draw_button(cv, x, y, w, h, label, selected):
    base = (92, 114, 168) if selected else (108, 108, 108)
    cv.rect(x, y, w, h, (0, 0, 0))
    cv.rect(x + 2, y + 2, w - 4, h - 4, base)
    cv.rect(x + 2, y + 2, w - 4, 3, (196, 196, 196) if not selected else (180, 200, 235))
    cv.rect(x + 2, y + 2, 3, h - 4, (170, 170, 170) if not selected else (160, 185, 225))
    cv.rect(x + 2, y + h - 5, w - 4, 3, (62, 62, 62))
    cv.rect(x + w - 5, y + 2, 3, h - 4, (72, 72, 72))
    if selected:
        cv.outline(x - 2, y - 2, w + 4, h + 4, WHITE, 2)
    tw = cv.text_w(label, "mb")
    cv.text_shadow(x + (w - tw) // 2, y + (h - 18) // 2, label, "mb", WHITE)

# ---------------- app ----------------
MENU = ["Play", "Settings", "Controls", "Check files", "Backup worlds", "Exit"]

class App:
    def __init__(self):
        self.screen = "title"   # title|settings|controls|check|setup|message
        self.sel = 0
        self.set_sel = 0
        self.msg_title = ""
        self.msg_lines = []
        self.info = find_horizon()
        self._cv = None
        self.needs_redraw = False
    def refresh(self):
        self.info = find_horizon()
    # ---- drawing ----
    def draw(self):
        if self._cv is None:
            self._cv = Canvas()
        cv = self._cv
        draw_background(cv)
        if self.screen == "title":
            self.draw_title(cv)
        elif self.screen == "settings":
            self.draw_settings(cv)
        elif self.screen == "controls":
            self.draw_panel(cv, "Controls", CONTROLS_LINES)
        elif self.screen == "check":
            self.draw_panel(cv, "Check files", check_lines(self.info))
        elif self.screen == "setup":
            missing = missing_short(self.info)
            lines = (["Missing: " + ", ".join(missing), ""]
                     if missing else []) + SETUP_LINES
            self.draw_panel(cv, "Setup needed", lines, small=True)
        elif self.screen == "message":
            self.draw_panel(cv, self.msg_title, self.msg_lines)
        present(cv)
        self.needs_redraw = False
    def draw_title(self, cv):
        cv.text_center(30, "MINECRAFT", "xl", WHITE, scale=3)
        cv.text_center(122, "RUST EDITION", "xl", (225, 225, 225), scale=2)
        # yellow splash, stepped up like the classic angled splash text
        splash = "Now on R36S!"
        sx = 428; sy = 166
        for i, ch in enumerate(splash):
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)):
                cv.text(sx + dx, sy - i * 2 + dy, ch, "mb", (20, 20, 0))
            cv.text(sx, sy - i * 2, ch, "mb", YELLOW)
            sx += cv.text_w(ch, "mb")
        status = ("Horizon ready - press Play!" if self.info["ready"]
                  else "Horizon not set up yet - Play shows how")
        cv.text_center(186, status, "s",
                       GREEN_TXT if self.info["ready"] else (255, 210, 120))
        bw, bh, gap = 360, 34, 7
        x = (W - bw) // 2; y = 210
        for i, label in enumerate(MENU):
            draw_button(cv, x, y + i * (bh + gap), bw, bh, label, i == self.sel)
        cv.text_shadow(10, H - 28, "Minecraft Rust Edition launcher v1.1",
                       "s", GREY)
        hint = "D-pad move   A choose"
        cv.text_shadow(W - cv.text_w(hint, "s") - 10, H - 28, hint, "s", GREY)
    def draw_panel(self, cv, title, lines, small=False):
        cv.blend_rect(48, 28, W - 96, H - 64, (0, 0, 0), 168)
        cv.outline(48, 28, W - 96, H - 64, (0, 0, 0), 2)
        cv.text_center(40, title, "l", WHITE)
        fn = "s" if small or len(lines) > 13 else "m"
        step = 19 if fn == "s" else 24
        maxw = W - 96 - 56
        wrapped = []
        for line in lines:
            if not line or cv.text_w(line, fn) <= maxw:
                wrapped.append(line); continue
            cur = ""
            for word in line.split(" "):
                trial = (cur + " " + word).strip()
                if cv.text_w(trial, fn) <= maxw or not cur:
                    cur = trial
                else:
                    wrapped.append(cur); cur = word
            if cur:
                wrapped.append(cur)
        y = 84
        for line in wrapped:
            if y > H - 84:
                break
            if line:
                cv.text_shadow(76, y, line, fn, GREY)
            y += step
        cv.text_center(H - 66, "B = back", "mb", YELLOW)
    def draw_settings(self, cv):
        values = get_settings(self.info["sh"]) if self.info["has_sh"] else {}
        cv.blend_rect(48, 28, W - 96, H - 64, (0, 0, 0), 168)
        cv.outline(48, 28, W - 96, H - 64, (0, 0, 0), 2)
        cv.text_center(40, "Settings", "l", WHITE)
        if not self.info["has_sh"]:
            cv.text_center(120, "Horizon.sh is not installed yet.", "m", GREY)
            cv.text_center(148, "Do the Setup first (press Play).", "m", GREY)
            cv.text_center(196, "Fast & Smooth preset will be here:", "m", GREY)
            cv.text_center(224, "FPS 60 + smooth camera.", "m", GREY)
        else:
            fps = values.get("FPS")
            fps_txt = str(fps) if fps else "not set"
            preset_txt = "ON" if preset_is_on(values) else "OFF"
            draw_button(cv, 120, 88, 400, 38,
                        "Fast & Smooth preset: %s" % preset_txt,
                        self.set_sel == 0)
            draw_button(cv, 120, 134, 400, 38,
                        "FPS: %s  (A / Left / Right)" % fps_txt,
                        self.set_sel == 1)
            def _v(key):
                v = values.get(key)
                return str(v) if v is not None else "-"
            cv.text_center(184, "Now: FPS %s   smooth camera %s   "
                           "graphics protect %s"
                           % (_v("FPS"), _v("HORIZON_LOOK_EASE"),
                              _v("PROTECT_GRAPHICS")), "s", GREY)
            lines = ["60 = fast & smooth (best on R36S).",
                     "30 = cooler, more battery.",
                     "",
                     "Render distance: keep 3 chunks.",
                     "Raising it drops FPS and lags.",
                     "",
                     "Preset = FPS 60 + smooth camera +",
                     "keeps the tuned graphics settings.",
                     "A backup of Horizon.sh is kept."]
            y = 202
            for line in lines:
                if line:
                    cv.text_shadow(120, y, line, "m", GREY)
                y += 19
        draw_button(cv, 220, H - 102, 200, 36, "Back", self.set_sel == 2)
        cv.text_center(H - 56, "D-pad move   A choose   B back", "s", GREY)
    # ---- actions ----
    def show_message(self, title, lines):
        self.msg_title = title; self.msg_lines = lines
        self.screen = "message"; self.draw()
    def act(self, a):
        log("act", a, "screen", self.screen, "sel", self.sel)
        if self.screen == "title":
            if a == "up":
                self.sel = (self.sel - 1) % len(MENU)
            elif a == "down":
                self.sel = (self.sel + 1) % len(MENU)
            elif a == "a":
                return self.choose(MENU[self.sel])
            self.draw(); return None
        if self.screen == "settings":
            if a in ("up", "down"):
                if self.info["has_sh"]:
                    step = 1 if a == "down" else -1
                    self.set_sel = (self.set_sel + step) % 3
                else:
                    self.set_sel = 2
            elif a == "b":
                self.screen = "title"
            elif a in ("a", "left", "right"):
                if self.set_sel == 2:
                    self.screen = "title"
                elif self.info["has_sh"] and self.set_sel == 0:
                    ok, msg = apply_fast_smooth_preset(self.info["sh"])
                    log("settings fast&smooth preset", ok, msg)
                    if not ok:
                        self.show_message("Settings", [msg]); return None
                elif self.info["has_sh"]:
                    cur = get_fps(self.info["sh"])
                    new = 60 if cur == 30 else 30
                    ok, msg = set_fps(self.info["sh"], new)
                    log("settings fps", cur, "->", new, ok, msg)
                    if not ok:
                        self.show_message("Settings", [msg]); return None
            self.draw(); return None
        # panel screens
        if a in ("b", "a"):
            self.screen = "title"; self.refresh(); self.draw()
        return None
    def choose(self, label):
        self.refresh()
        if label == "Exit":
            return "quit"
        if label == "Play":
            if self.info["ready"]:
                try:
                    with open(ACTION_FILE, "w") as f:
                        f.write("play\t%s\n" % self.info["sh"])
                except Exception as e:
                    log("action file write failed", e)
                    self.show_message("Play", ["Could not start Horizon:",
                                               str(e)[:58]])
                    return None
                log("play ->", self.info["sh"])
                return "play"
            log("play pressed, missing:", missing_pieces(self.info))
            self.screen = "setup"; self.draw(); return None
        if label == "Settings":
            self.set_sel = 0 if self.info["has_sh"] else 2
            self.screen = "settings"
        elif label == "Controls":
            self.screen = "controls"
        elif label == "Check files":
            self.screen = "check"
        elif label == "Backup worlds":
            self.show_message("Backup worlds", ["Backing up worlds...",
                                                "", "Please wait."])
            ok, lines = backup_worlds(self.info)
            self.show_message("Backup worlds", lines)
            return None
        self.draw(); return None

# ---------------- presenters / input (proven R36S patterns) ----------------
_presenter = None
def present(cv):
    if _presenter:
        _presenter(cv)

def fb_presenter():
    try:
        vs = open("/sys/class/graphics/fb0/virtual_size").read().split(",")
        w, h = int(vs[0]), int(vs[1])
        bpp = int(open("/sys/class/graphics/fb0/bits_per_pixel").read())
        stride = int(open("/sys/class/graphics/fb0/stride").read())
    except Exception as e:
        log("fb info error", e); return None
    log("fb", w, h, bpp, stride)
    if w < W or h < H:
        return None
    try:
        fd = os.open("/dev/fb0", os.O_RDWR)
    except Exception as e:
        log("fb open error", e); return None
    prev = [None] * H
    conv_cache = {}
    def convert(row):
        o = conv_cache.get(row)
        if o is not None:
            return o
        if bpp == 32:
            b = bytearray(W * 4)
            b[0::4] = row[2::3]; b[1::4] = row[1::3]; b[2::4] = row[0::3]
            b[3::4] = b"\xff" * W
            o = bytes(b)
        elif bpp == 16:
            x = int.from_bytes(row, "little")
            m5 = int.from_bytes(b"\xf8\x00\x00" * W, "little")
            m6 = int.from_bytes(b"\x00\xfc\x00" * W, "little")
            m5b = int.from_bytes(b"\x00\x00\xf8" * W, "little")
            v = ((x & m5) << 8) | ((x & m6) >> 5) | ((x & m5b) >> 19)
            vb = v.to_bytes(W * 3, "little")
            b = bytearray(W * 2); b[0::2] = vb[0::3]; b[1::2] = vb[1::3]
            o = bytes(b)
        elif bpp == 24:
            o = row
        else:
            return None
        if len(conv_cache) > 4000:
            conv_cache.clear()
        conv_cache[row] = o
        return o
    def show(cv):
        buf = bytes(cv.buf); y = 0
        while y < H:
            row = buf[y * W * 3:(y + 1) * W * 3]
            if row == prev[y]:
                y += 1; continue
            band = []
            while y < H:
                row = buf[y * W * 3:(y + 1) * W * 3]
                if row == prev[y]:
                    break
                prev[y] = row; band.append(convert(row)); y += 1
            start = y - len(band)
            if None in band:
                return
            if stride == len(band[0]):
                os.pwrite(fd, b"".join(band), start * stride)
            else:
                for i, o in enumerate(band):
                    os.pwrite(fd, o, (start + i) * stride)
    return show

def pygame_presenter():
    try:
        import pygame
    except Exception as e:
        log("pygame not available", e); return None, None
    try:
        pygame.init(); pygame.joystick.init()
        screen = pygame.display.set_mode((W, H), pygame.FULLSCREEN)
        pygame.mouse.set_visible(False)
        log("pygame", pygame.version.ver, "driver", pygame.display.get_driver(),
            "joysticks", pygame.joystick.get_count())
        if pygame.joystick.get_count():
            joy = pygame.joystick.Joystick(0); joy.init()
            log("joystick", joy.get_name(), joy.get_numbuttons(), joy.get_numhats())
        prev = [None] * H
        def show(cv):
            buf = bytes(cv.buf); rects = []; y = 0
            img = pygame.image.frombuffer(buf, (W, H), "RGB")
            while y < H:
                if buf[y * W * 3:(y + 1) * W * 3] == prev[y]:
                    y += 1; continue
                y0 = y
                while y < H and buf[y * W * 3:(y + 1) * W * 3] != prev[y]:
                    prev[y] = buf[y * W * 3:(y + 1) * W * 3]; y += 1
                rects.append(pygame.Rect(0, y0, W, y - y0))
            if rects:
                for r in rects:
                    screen.blit(img, r.topleft, r)
                pygame.display.update(rects)
        return show, pygame
    except Exception as e:
        log("pygame init failed", e); return None, None

BTN = {304: "b", 305: "a", 306: "b", 307: "a", 308: "x", 309: "y",
       310: "l", 311: "r", 312: "l", 313: "r", 314: "start", 315: "start",
       544: "up", 545: "down", 546: "left", 547: "right"}

def evdev_loop(app):
    import glob
    fds = []
    for p in sorted(glob.glob("/dev/input/event*")):
        try:
            fds.append(os.open(p, os.O_RDONLY | os.O_NONBLOCK)); log("input", p)
        except Exception as e:
            log("input open fail", p, e)
    if not fds:
        return None
    fmt = "llHHi"; size = struct.calcsize(fmt); last = {}
    while True:
        r, _, _ = select.select(fds, [], [], 0.5)
        for fd in r:
            try:
                data = os.read(fd, size * 32)
            except Exception:
                continue
            for off in range(0, len(data) - size + 1, size):
                _, _, etype, code, val = struct.unpack(fmt, data[off:off + size])
                act = None
                if etype == 1 and val in (1, 2):
                    act = BTN.get(code)
                    if val == 2:  # held repeat: D-pad only, throttled
                        if act not in ("up", "down", "left", "right"):
                            act = None
                        elif time.time() - last.get("rep" + act, 0) < 0.16:
                            act = None
                        else:
                            last["rep" + act] = time.time()
                    if val == 1:
                        log("key code", code, "->", act)
                elif etype == 3 and code == 16 and val != 0:
                    act = "left" if val < 0 else "right"
                elif etype == 3 and code == 17 and val != 0:
                    act = "up" if val < 0 else "down"
                elif etype == 3 and code in (0, 1) and abs(val) > 20000:
                    act = (("left" if val < 0 else "right") if code == 0
                           else ("up" if val < 0 else "down"))
                    if time.time() - last.get(act, 0) < 0.25:
                        act = None
                    else:
                        last[act] = time.time()
                if act:
                    res = app.act(act)
                    if res:
                        return res
    return None

def pygame_loop(app, pygame):
    clock = pygame.time.Clock()
    while True:
        for e in pygame.event.get():
            act = None
            if e.type == pygame.QUIT:
                return "quit"
            elif e.type == pygame.KEYDOWN:
                act = {pygame.K_UP: "up", pygame.K_DOWN: "down",
                       pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
                       pygame.K_RETURN: "a", pygame.K_SPACE: "a",
                       pygame.K_ESCAPE: "b", pygame.K_BACKSPACE: "b"}.get(e.key)
            elif e.type == pygame.JOYBUTTONDOWN:
                log("joy button", e.button)
                act = {0: "b", 1: "a", 2: "x", 3: "y", 4: "l", 5: "r",
                       6: "l", 7: "r", 8: "start", 9: "start"}.get(e.button)
            elif e.type == pygame.JOYHATMOTION:
                x, y = e.value
                act = ("left" if x < 0 else "right" if x > 0
                       else "up" if y > 0 else "down" if y < 0 else None)
            if act:
                res = app.act(act)
                if res:
                    return res
        clock.tick(30)  # cap; redraw only on change

def main(argv):
    global _presenter
    if "--fast-smooth" in argv or "--toggle-fps" in argv:
        info = find_horizon()
        if "--fast-smooth" in argv:
            ok, msg = apply_fast_smooth_preset(info["sh"])
        else:
            cur = get_fps(info["sh"])
            ok, msg = set_fps(info["sh"], 60 if cur == 30 else 30)
        print(msg)
        print("settings now:", get_settings(info["sh"]),
              "preset on:", preset_is_on(get_settings(info["sh"])))
        return 0 if ok else 2
    if "--check" in argv:
        info = find_horizon()
        for line in check_lines(info):
            print(line)
        missing = missing_pieces(info)
        if missing:
            print("Missing: " + "; ".join(missing))
        return 0 if info["ready"] else 2
    if "--preview" in argv:
        i = argv.index("--preview")
        out = argv[i + 1] if i + 1 < len(argv) else "preview.png"
        screen = argv[i + 2] if i + 2 < len(argv) else "title"
        app = App()
        if screen in ("settings", "controls", "check", "setup"):
            app.screen = screen
            if screen == "settings" and not app.info["has_sh"]:
                app.set_sel = 2
        elif screen == "message":
            app.msg_title = "Backup worlds"
            app.msg_lines = ["No worlds yet, Chrome.", "",
                             "Play once and make a world first."]
            app.screen = "message"
        _presenter = lambda cv: cv.save_png(out)
        app.draw()
        print("preview written: %s (%dx%d, screen=%s)" % (out, W, H, app.screen))
        return 0
    log("ui start python", sys.version)
    app = App()
    show, pygame = pygame_presenter()
    if show:
        _presenter = show; app.draw()
        res = pygame_loop(app, pygame)
    else:
        show = fb_presenter()
        if not show:
            log("no pygame, no fb -> dialog fallback"); return 3
        _presenter = show; app.draw()
        res = evdev_loop(app)
        if res is None:
            return 3
    return 10 if res == "play" else 0

if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:
        log("ui crash", repr(e))
        if "--preview" in sys.argv or "--check" in sys.argv:
            raise
        sys.exit(3)
