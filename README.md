# Ashgrave House (Sega Master System)

An original fixed-camera survival-horror game. Every room and actor is
prerendered 3D, made by the tools here and turned into Master System tiles.

## Controls
Up/Down walk forward/back · Left/Right turn (tank controls)
Button 1: take / examine / swing the poker · Button 2: inventory (use the brandy)

## Build
    python3 tools/render.py      # prerender rooms, actors, items, title (needs tools/raster)
    python3 tools/convert.py     # palettes, tiles, banks -> gen/
    make                         # SDCC + devkitSMS -> ashgrave.sms
    make playtest                # headless smstest walkthrough

gcc -O3 -o tools/raster tools/raster.c -lm builds the rasterizer.
