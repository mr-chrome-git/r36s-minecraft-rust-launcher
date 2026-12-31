#!/bin/bash
# Horizon graphics check for Chrome - writes horizon-check.txt next to this script
DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
OUT="$DIR/horizon-check.txt"
{
echo "=== Horizon check $(date) ==="
uname -a
cat /etc/os-release 2>/dev/null
echo "--- glibc ---"; ldd --version 2>&1 | head -2
echo "--- user/groups ---"; id
echo "--- /dev/dri ---"; ls -l /dev/dri/ 2>&1
echo "--- ldconfig graphics libs ---"
ldconfig -p 2>/dev/null | grep -i -E 'EGL|GLES|vulkan|gbm|drm|mali|panfrost' 
echo "--- lib files ---"
ls -l /usr/lib/aarch64-linux-gnu/libEGL* /usr/lib/aarch64-linux-gnu/libGLES* /usr/lib/aarch64-linux-gnu/libvulkan* /usr/lib/aarch64-linux-gnu/libgbm* /usr/lib/aarch64-linux-gnu/libMali* /usr/lib/libEGL* /usr/lib/libMali* 2>&1
ls /usr/lib/aarch64-linux-gnu/dri/ 2>&1 | head -30
echo "--- ldd horizon-official ---"
ldd "$DIR/horizon/horizon-official" 2>&1 | head -60
echo "--- eglinfo ---"
command -v eglinfo && eglinfo 2>&1 | head -80 || echo "no eglinfo"
echo "--- python pygame ---"
python3 -c "import pygame; print(pygame.version.ver)" 2>&1
echo "--- env ---"
env | grep -i -E 'egl|mesa|sdl|display|wayland' 
echo "=== done ==="
} > "$OUT" 2>&1
sync
# show a message on screen if dialog exists
printf "\033c" > /dev/tty1 2>/dev/null
echo "Horizon check done! Put the card back in the PC." > /dev/tty1 2>/dev/null
sleep 3
