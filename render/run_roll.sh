#!/bin/zsh
# after the stills: the roll scenario film (fast, brake, pirouette, unfold) in the workshop
cd "$(dirname "$0")"
while ! grep -q ALLDONE out/run.log 2>/dev/null; do sleep 20; done
/opt/homebrew/bin/blender -b ../vertle_anim.blend -P scene.py -- roll_film anim 2>&1 | grep -E "DONE|rror"
ffmpeg -v error -y -framerate 24 -i out/roll_film/%04d.png -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -movflags +faststart out/roll_film.mp4 && echo ROLLDONE
