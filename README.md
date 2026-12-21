# Ashgrave House (Sega Master System)

An original fixed-camera survival-horror game. Every room and actor is
prerendered 3D, made by the tools here and turned into Master System tiles.

## Controls
Up/Down walk forward/back · Left/Right turn (tank controls)
Button 1: take / examine / attack with the held weapon · Button 2: inventory
(equip the poker or the revolver, drink brandy, read your keys)

## Route (spoilers)
Study (poker, brandy) → Dining room (Hollow, greenhouse key) → Kitchen (revolver,
cartridges, brandy) → Library (Hollow, brass key) → Conservatory (fast Hollow,
bone key) → Cellar (Hollow, cartridges) → Crypt (the Warden, gate key) → front door.

Optional upstairs wing: pry open the servants' stair in the kitchen with the poker →
Gallery (Hollow, three lamps) → Edmund's bedroom (Hollow, nursery key, letter,
cartridges) → Nursery (music box rhyme, brandy) → light the lamps in the right
order → Attic (the Husk, signet ring). Leave with the ring for the second ending.

Save by signing the guest book by the lamp in the foyer; choose 2 on the title
screen to continue (needs a cart or emulator with battery RAM).

## Build
    python3 tools/render.py      # prerender rooms, actors, items, title (needs tools/raster)
    python3 tools/convert.py     # palettes, tiles, banks -> gen/
    make                         # SDCC + devkitSMS -> ashgrave.sms
    make playtest                # headless smstest walkthrough

gcc -O3 -o tools/raster tools/raster.c -lm builds the rasterizer.
