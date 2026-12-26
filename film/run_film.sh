#!/bin/zsh
# after the stills and colour line-up: every film shot, in cut order
cd "$(dirname "$0")"
while ! grep -q WAYSDONE ../render/out/ways.log 2>/dev/null; do sleep 20; done
for s in f_finale f_explode f_roll_in f_tread f_park f_open f_head f_walk f_walk_low f_fold f_roll_out f_hero; do
  /opt/homebrew/bin/blender -b ../vertle_anim.blend -P scene.py -- $s 2>&1 | grep -E "DONE|rror"
done
echo FILMDONE
