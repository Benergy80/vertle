"""Export one STL per distinct printed or cut part into stl/ (current model, closed pose, millimetres).
  blender -b orbot.blend --python orbot_export.py      then      python3 stl_readme.py
Left/right and front/rear parts that are mirror images get their own files; identical copies are exported once."""
import bpy, os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = sys.argv[:1] + ['--', 'none']
sys.path.insert(0, HERE)
import orbot_build as ob
OUT = os.path.join(HERE, 'stl'); os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith('.stl'): os.remove(os.path.join(OUT, f))
ob.set_pose({k: (0, 0) for k in ob.LEGS}); ob.set_roll(0, 0)
# name -> how many of this exact shape the robot needs
PARTS = {
    'petal_FL': 2, 'petal_FR': 2, 'badge_FL': 2, 'badge_FR': 2, 'spar_FL': 2, 'spar_FR': 2, 'yoke_FL': 2, 'yoke_FR': 2,
    'spar_thigh_FL': 2, 'spar_thigh_FR': 2, 'spar_shin_FL': 2, 'spar_shin_FR': 2, 'shield_FL': 2, 'shield_FR': 2,
    'pod_L': 1, 'pod_R': 1, 'tire_L': 2, 'tread_L': 1, 'tread_R': 1, 'spine': 1, 'tray': 1, 'pinion_L': 2,
    'head_L': 1, 'head_R': 1, 'visor_L': 1, 'visor_R': 1, 'eye_L': 2, 'neck_L': 1, 'neck_R': 1,
    'head_mount_L': 1, 'head_mount_R': 1, 'head_cowl_L': 1, 'head_cowl_R': 1, 'sternum_L': 2,
    'keel_L': 2, 'tail_weight_L': 2,
    'axle_hub_L': 2, 'switch_tab': 1,
}
done = {}
for n, q in PARTS.items():
    o = bpy.data.objects[n]
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.wm.stl_export(filepath=os.path.join(OUT, n + '.stl'), export_selected_objects=True, global_scale=1.0)
    done[n] = dict(qty=q, mat=o.material_slots[0].material.name, kind=o['kind'])
json.dump(done, open(os.path.join(OUT, 'index.json'), 'w'), indent=1)
print('STL', len(done))
