#!/bin/zsh
# after the main renders: the four colour options, one frame each, for the line-up on the page
cd "$(dirname "$0")"
while ! grep -q ALLDONE out/run.log 2>/dev/null; do sleep 20; done
for c in droid olive armour cyan; do
  ORB_FAST=1 ORB_COLOR=$c ORB_OUT=ways/$c /opt/homebrew/bin/blender -b ../vertle_anim.blend -P scene.py -- roll_close still 2>&1 | grep -E "DONE|rror"
  ORB_FAST=1 ORB_COLOR=$c ORB_OUT=ways/$c /opt/homebrew/bin/blender -b ../vertle_anim.blend -P scene.py -- walk_stand still 2>&1 | grep -E "DONE|rror"
done
echo WAYSDONE
