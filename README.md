# Minecraft Rust Edition Launcher for R36S

A friendly Ports-menu launcher for the unofficial Horizon R36S port
(Minecraft: Java Edition 26.3 rewritten in Rust), with a fix for
**dArkOSRE** handhelds where the game crashes with:

```
Horizon: No Vulkan or OpenGL graphics driver found
```

![Launcher preview](preview.png)

## Why the crash happens (dArkOSRE)

On dArkOSRE, `libEGL.so.1` is the glvnd/Mesa dispatcher, but the
Mali-G31 GPU needs the Mali driver (`libMali.so`) directly — the same
driver SDL uses via `SDL_VIDEO_EGL_DRIVER=libEGL.so`. The game asks
Mesa for a surface, Mesa has no working GBM backend for this kernel,
and it exits.

## The fix

Before starting the game, point EGL/GLES at Mali:

```sh
mkdir -p /tmp/horizon-eglfix
ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libEGL.so.1
ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libEGL.so
ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libGLESv2.so.2
ln -sf /usr/lib/aarch64-linux-gnu/libMali.so /tmp/horizon-eglfix/libGLESv2.so
export LD_LIBRARY_PATH="/tmp/horizon-eglfix${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export EGL_PLATFORM=gbm
```

This launcher does that automatically when you press **Play**.
Tested working on an R36S running dArkOSRE 03082026.

## Install

1. Install the Horizon R36S port first and convert your own
   Minecraft Java **26.3** copy with its converter:
   https://github.com/Herbeth-LKS/minecraft-java-r36s
2. Copy everything in this repo's `ports/` folder into `ports/`
   on your games card (EASYROMS / roms2).
3. On the handheld open **Ports → Minecraft Rust Edition → Play**.

First load takes about a minute. Quit with **SELECT + START**.
Crafting is **X**, classic inventory is **Y**.
Keep render distance at 3 chunks for a smooth 60 FPS.

## Launcher features

- Play / Settings / Controls / Check files / Backup worlds / Exit
- Fast & Smooth preset (FPS=60, smooth camera, protected graphics)
- FPS 30/60 toggle (30 = cooler, more battery)
- `Horizon Check.sh` writes `horizon-check.txt` with your graphics
  libraries, for debugging crashes

## Important

- This repo contains **no Minecraft files and no game files** —
  only the launcher. You must own Minecraft: Java Edition and
  convert your own copy. Never share the converted
  `horizon/resources` folder.
- Not an official Minecraft product. Not affiliated with Mojang,
  Microsoft, or the Horizon team.
- The Horizon R36S port is by Herbeth-LKS; this is just a launcher
  and a dArkOSRE graphics fix for it.

Made by mr-chrome-git.
