#!/bin/zsh
# one queue, in order: colour line-up (quick), the roll scenario film, the stills (full + product), then the demo film shots
cd "$(dirname "$0")"
B=/opt/homebrew/bin/blender
for c in olive droid armour cyan; do
  ORB_FAST=1 ORB_COLOR=$c ORB_OUT=ways/$c $B -b ../vertle_anim.blend -P scene.py -- roll_close still 2>&1 | grep --line-buffered -E "DONE|rror"
done
python3 publish.py > /dev/null; echo WAYSDONE
$B -b ../vertle_anim.blend -P scene.py -- roll_film anim 2>&1 | grep --line-buffered -E "DONE|rror"
ffmpeg -v error -y -framerate 24 -i out/roll_film/%04d.png -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -movflags +faststart out/roll_film.mp4 && cp out/roll_film.mp4 ../web/media/roll.mp4 && echo ROLLDONE
for s in walk_front walk_stand walk_neck roll_hero walk_head walk_leg roll_close walk_step walk_bloom roll_top; do
  [ -f out/${s}_product.png ] || $B -b ../vertle_anim.blend -P scene.py -- $s still 2>&1 | grep --line-buffered -E "DONE|rror"
done
echo STILLSDONE
cd ../film
for s in f_finale f_explode f_roll_in f_tread f_park f_open f_head f_walk f_walk_low f_fold f_roll_out f_hero; do
  $B -b ../vertle_anim.blend -P scene.py -- $s 2>&1 | grep --line-buffered -E "DONE|rror"
done
echo FILMDONE
