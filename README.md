# vertle.

A 253 mm ball robot that rolls as a whole, then stops, opens four petals into legs, puts out a turtle head made of two
halves, and walks. "Vertle" = vertical turtle. Line: "fast, for a turtle." (top speed 0.36 m/s).
Status: design model, simulation, renders and page. Nothing built. STLs are drafts (see Known gaps).

Page with the digital twin, parts list and films: https://benergy80.github.io/vertle/

Step by step build guide with every servo, the controller, the accelerometer and every wire: https://benergy80.github.io/vertle/web/build.html

STL files for every printed and cut part, with a component table, Amazon links for the bought parts and the fastener list: [stl/README.md](stl/README.md)

The idea started from a small print-in-place toy, "Orbot Remake: Transforming Sphere". None of that model's files are here: everything in this repo was modelled from scratch at five times the size, around real servos.

## Layout
- Body frame: X forward, Y axle, Z up. Sphere radius 125 mm, shell 2.4 mm, tyre crowns 126.5 mm, 32 mm apart.
- **Rolling (pendulum drive):** the ball is two halves. Each half = fender + belly skin + tyre ring + tread band + two legs + half a head,
  and turns about the axle. The core (spine plate, battery, controller, two drive servos, 184 g steel keel) hangs from the axle on 8 bearings
  in the tyre-ring grooves. Each drive servo (ST3215-HS, wheel mode) turns one half through a 40-tooth pinion on a 154-tooth internal ring.
  Same speed = roll, different = steer, opposite = spin on the spot. Power and servo bus reach each half through a slip ring on the axle line.
- **Tread:** a 1 mm grey TPU band with 45 degree slots cut through it, so the black ring shows. Left and right are mirror images (a chevron):
  you can see which half is turning which way.
- **Legs (x4):** yaw servo fixed in the half (vertical axis) -> yoke -> lift servo -> spar -> petal. The petal turns 103 degrees outward about a low hinge
  and the robot stands on the petal rims. Petal/belly split is a surface of revolution about the lift hinge, so the gap stays constant.
- **Head:** half a head in each half, on an MG90S-class micro servo. Each swings 210 degrees round the front on a dog-leg neck arm and they close on the
  centre plane, in front of the tread. The back of the head is scooped to the wheel. Stows above the yaw servos. Only swings with petals at least 40 degrees open.
  A 24 g steel tail weight in each half balances it for rolling.
- **Armour (body panels, all moving with their parts):** leaf-shaped pauldron on each yoke, hub cap on the hip pivot, thigh cowl stepping over a knee plate,
  paddle-shaped shin running past the ankle, cowl over each head servo, sternum strip on each inner face. Yokes and spars are dark body colour.
- **Markings:** stencilled "VERTLE // SN: 0001" and a dot-matrix block on the front-left and rear-right petals.
- **Colours:** olive (hero), white and orange, orange/red/yellow, white and orange with cyan half shells.

## Joints
| Joint | Range | Hard stop | Notes |
|---|---|---|---|
| Lift | 0 to 106 deg | petal on fender face (closed); spar neck on yoke stop bar (open) | stand 103, swing 84, spread 79 |
| Yaw | 0 to 48 deg | yoke tab in pylon slot, both ends | locked mechanically when the petal is closed |
| Head swing | 0 to 210 deg | none modelled yet | firmware: only with lift >= 40 deg |
| Drive | continuous | none | holds the halves at a whole turn when walking |

Firmware interlock (minimum lift before a yaw angle is allowed): 0:0, 6:27, 12:27, 18:33, 24:45, 30:51, 36:57, 42:66, 48:78 deg (`sim_report.json`).

## Verification
`blender -b orbot.blend --python orbot_sim.py -- all` and `-- roll`; rolling physics `python3 orbot_roll.py`.
- 721 fine-stepped frames of unfold, head out, two crawl cycles, head in, fold: 0 collisions (triangle-level, all parts, ground plane).
- 144 front/rear leg pose combinations: 0 collisions. Hard stops engage only past their limits.
- Core turned a full revolution inside the closed halves in 3 deg steps: 0 collisions, smallest gap 1.0 mm (spine rim to tyre lip, by design).
- Standing clearance 23.8 mm. Mass about 2.54 kg. Centre of mass 17 mm below centre when closed.
- Crawl gait keeps the centre of mass at least 7.7 mm inside the support triangle (it was 12 mm before the head and armour were added: thin).
- Peak lift-servo torque 0.96 N.m (33% of the ST3215's 30 kg.cm stall).
- Rolling model (fore-aft and yaw only): top speed 0.36 m/s, slopes to 7.6 deg, core swing peaks near 21 deg, tyre friction needed 0.13,
  parks legs-down within 0.1 deg about 6 s after braking. Lining the halves up means a pirouette of up to two turns.
- Not simulated: side-to-side lean, tyre slip, bumps, foot slip, gear backlash. What keeps it on its drive axis: the tyre bands stand 1.5 mm proud
  and the weight hangs below the centre, so it should right itself like a weighted toy; that is reasoning, not a simulation result.

## Controller plan
Waveshare ESP32 serial bus servo driver board in the core (one half-duplex bus for all ten ST3215), an IMU for swing damping, 3S LiPo.
Each half gets 12 V, ground, bus data and one PWM line through its slip ring, with a small 5 V regulator for the head micro servo and eye LED.

## Parts to buy
See `web/data/parts.csv` (generated). 8x ST3215, 2x ST3215-HS, 2x MG90S-class micro servo, ESP32 bus servo driver, IMU, 3S 2200 mAh LiPo,
8x 625-2RS bearings, 2x 12.5 mm 6-wire slip rings, 6x 3 mm steel keel plates, 2x steel tail weights, screws and nuts. No glue, no inserts.

## Known gaps
- STLs in `stl/`: all 38 files are closed meshes (checked by `stl_readme.py`, which also welds and repairs at export). None has been sliced or printed.
- With the added electronics the model weighs 2.66 kg and the core's centre of mass sits 46 mm below the axle (was 58): top speed is unchanged at 0.36 m/s, the steepest slope it can climb drops from 7.6 to 6.5 degrees (`roll_report_new_mass.json`; the small boards are counted at 25 g each, which is high). Full collision check on this model: 721 frames, 144 pose pairs and the 360 degree roll sweep, 0 collisions.
- Designed on Dec 25 for the build guide, none of it tested: involute teeth on the tyre rings (154) and pinions (40); a twist-lock lip on each tyre ring with four gaps that meet the four bearings at one angle only (bearings at 45, 135, 232, 308 degrees); axle hubs that hold the slip rings; a slide switch with a finger tab in the gap between the tyres, driving an electronic switch board; a 3S protection board; a charge socket in the left half (charging current runs back through the slip ring: check with a meter that the driver board and switch board pass it); 5 V regulators on the fenders; cable path up the pylon back wall.
- Each half is carried only by 4 bearings in its tyre-ring groove; stiffness when walking is not worked out. The twist-lock releases at one angle per turn: firmware must never park there.
- Stability margin is down to 7.7 mm with the head forward: heavier tail weights or a body shift tweak are worth doing before a build.
- Amazon lists both servos and the driver board (links in `stl/README.md`); prices and stock not checked.

## Files
- Model and checks: `orbot_build.py`, `orbot_sim.py`, `orbot_roll.py`, `orbot_plot.py`, `fasteners.json`, `sim_report.json`, `roll_report.json`
- Animation and explainer: `orbot_anim.py`, `orbot_video.py` -> `orbot_anim.blend`, `orbot_simulation.mp4`
- Page (local, not published): `web/` (index.html, launch.css, twin.js, data/, models/, media/), built by `orbot_web.py`; serve with `python3 -m http.server 8797` from `web/`
- Room renders: `render/scene.py` (Cycles; shots by name; `ORB_COLOR`), `render/run_all.sh`, `render/publish.py`; Vectary rooms in `render/vectary/` (`fetch.sh`, `compose.py`)
- Demo film: `film/scene.py`, `film/run_film.sh`, `film/make_audio.py`, `film/build.py` -> `film/vertle.mp4`
- Brand: `brand/` (Vectary brand sheets, `vertle_logo.svg`, `vertle_mark.svg`)
- Earlier version (tyres spinning round a fixed body): `v1_tyre_drive/`. Working pictures: `progress/`
