#!/bin/zsh
# the first two walking stills were rendered before the stencil was switched off for walking shots: replace them
cd "$(dirname "$0")"
until [ -f out/nomark/walk_stand_product.png ]; do sleep 15; done
sleep 5; cp out/nomark/walk_stand.png out/walk_stand.png; cp out/nomark/walk_stand_product.png out/walk_stand_product.png
/opt/homebrew/bin/blender -b ../vertle_anim.blend -P scene.py -- walk_front still 2>&1 | grep -E "DONE|rror"
echo MARKFIXDONE
