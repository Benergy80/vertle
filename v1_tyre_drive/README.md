# Orbot Quadpod

A 253 mm ball that rolls on two driven tyre bands, then opens four petals and walks on them.
Design model built in Blender from `orbot_build.py`; verified by `orbot_sim.py`. Status: design draft, not print-ready.

## Layout
- Body frame: X forward, Y axle, Z up. Sphere radius 125 mm, shell 2.4 mm, tyres 1.5 mm proud.
- Rolling: two hubless tyre rings ride on 8 bearings on a centre spine; each is driven by a servo in wheel mode
  through a 40-tooth pinion on a 154-tooth internal ring gear (module 1.5). Battery sits low so the core hangs like a pendulum.
- Legs (x4): yaw servo fixed in the pod (vertical axis) -> yoke -> lift servo (axis along X when yaw = 0) -> spar -> petal.
  The petal rotates 103 deg outward about a low hinge and the robot stands on the petal rim near the old pole.
- Petal/belly split is a surface of revolution about the lift hinge, so the gap stays constant while a petal opens.

## Joints
| Joint | Range | Hard stop | Notes |
|---|---|---|---|
| Lift | 0 to 106 deg | petal on fender face (closed); spar neck on yoke stop bar (open) | stand 103, swing 84, spread 79 |
| Yaw | 0 to 48 deg | yoke tab in pylon slot, both ends | locked mechanically below about 26 deg lift (spar sits in the fender window) |

Firmware interlock (minimum lift before a yaw angle is allowed): see `interlock_min_lift_for_yaw` in `sim_report.json`
(0:0, 6:27, 12:27, 18:33, 24:45, 30:51, 36:57, 42:66, 48:72 deg).

## Verification (`blender -b orbot.blend --python orbot_sim.py -- all`)
- 273 frames of unfold, stand, two crawl cycles, fold: 0 collisions (triangle-level mesh intersection, all four legs, ground plane).
- 196 front/rear leg pose combinations: 0 collisions.
- Hard stops engage only past the limits.
- Standing clearance under the tyres 23.8 mm.
- Estimated mass 2.08 kg; centre of mass 17 mm below centre when closed.
- Crawl gait keeps the centre of mass at least 12 mm inside the support triangle; 59 mm advance per cycle; feet scrub up to 4.4 mm.
- Peak lift-servo torque 0.79 N.m (27% of the ST3215's 30 kg.cm stall at 12 V).

## Parts to buy
| Qty | Item |
|---|---|
| 10 | Waveshare ST3215 serial bus servo, 12 V 30 kg.cm (8 legs, 2 wheel drive) |
| 1 | Waveshare serial bus servo driver board with ESP32 |
| 1 | 3S LiPo 2200 mAh (about 105 x 34 x 24 mm) and XT60 lead |
| 1 | IMU module (MPU6050 or similar) |
| 8 | 625-2RS bearings (5 x 16 x 5) |
| 6 | M3 x 75 screws and nyloc nuts (clamp pod, spine, pod) |
| 4 | M5 x 30 screws and nyloc nuts (bearing axles) |
| 12 | M3 x 10 countersunk screws and M3 nuts (petal to spar) |
| 32 | M3 x 6 screws (servo horns) |
| 24 | M2 x 6/8 self-tapping screws (servo case bosses) |
All joints are screws, nuts and captive nuts; no glue or heat-set inserts.

## Known gaps
- STLs in `stl/`: yoke and petal meshes are not watertight and the tray shelf is a separate body. Fix before slicing.
- Ring gear teeth are not modelled (the tyre bore is a plain cylinder at the tooth tip radius).
- Mass uses assumed print fill fractions. No dynamics: rolling, pendulum swing and foot slip are not simulated.
- No wiring paths, battery door or charge port. ST3215 boss positions come from earlier notes, not a fresh drawing.
- ST3215 availability on Amazon was not confirmed by search; Waveshare, DFRobot and RobotShop list it at about $17 to $28.

## Files
`orbot_build.py` (model), `orbot_sim.py` (checks), `orbot_anim.py` (animation), `orbot_render.py`, `orbot_export.py`,
`orbot.blend`, `orbot_anim.blend`, `orbot_simulation.mp4`, `orbot_closed.glb`, `sim_report.json`, `stl/`, `progress/`.
