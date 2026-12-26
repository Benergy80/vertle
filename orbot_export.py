"""Export printable STLs (mm) and a GLB of the assembly.  blender -b orbot.blend --python orbot_export.py"""
import bpy, os
HERE = os.path.dirname(os.path.abspath(__file__)); out = os.path.join(HERE, 'stl'); os.makedirs(out, exist_ok=True)
n = 0
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o.get('kind') == 'print':
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.wm.stl_export(filepath=os.path.join(out, o.name + '.stl'), export_selected_objects=True, global_scale=1.0)
        n += 1
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, 'orbot_closed.glb'), export_format='GLB')
print('EXPORTED', n)
