#!/bin/zsh
# all stills (full + product pass), then the two scenario films
cd "$(dirname "$0")"
B=/opt/homebrew/bin/blender
for s in walk_front walk_stand walk_neck roll_hero walk_head walk_leg roll_close walk_step walk_bloom roll_top; do
  [ -f out/${s}_product.png ] || $B -b ../vertle_anim.blend -P scene.py -- $s still 2>&1 | grep -E "DONE|rror"
done
echo ALLDONE
