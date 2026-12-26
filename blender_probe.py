"""Generate native fixtures and verify channel-identity comparison."""
import bpy
import subprocess
import tempfile
from pathlib import Path
import json
import sys

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.resolution_x = scene.render.resolution_y = 16
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
scene.render.image_settings.color_depth = '32'
scene.render.image_settings.exr_codec = 'ZIP'
layer = scene.view_layers[0]
layer.use_pass_z = True
layer.use_pass_normal = True
with tempfile.TemporaryDirectory() as directory:
    p=Path(directory)
    for name, normal, depth in [('approved', True, '32'), ('same', True, '32'), ('missing', False, '32'), ('half', True, '16')]:
        scene.render.image_settings.color_depth = depth
        layer.use_pass_normal=normal
        scene.render.filepath=str(p/(name+'.exr'))
        bpy.ops.render.render(write_still=True)
    import os
    # Use the system Python from PATH, not Blender's embedded interpreter.
    py = os.environ.get("EXR_CONTRACT_PYTHON", "python3")
    tool = Path(__file__).resolve().with_name("exr_channel_contract.py")
    result = subprocess.run([py,str(tool),str(p/'approved.exr'),str(p/'same.exr'),str(p/'missing.exr'),str(p/'half.exr')],capture_output=True,text=True)
    assert result.returncode==1, result.stdout+result.stderr
    data=json.loads(result.stdout)
    same, missing, half=data['candidates']
    assert not any(same[key] for key in ('missing','extra','changed'))
    assert len(missing['missing'])==3 and all('.Normal.' in c for c in missing['missing']), data
    assert not missing['extra'] and not missing['changed']
    assert not half['missing'] and not half['extra'] and half['changed'], data
    assert all(c['expected']['type']=='FLOAT' and c['actual']['type']=='HALF' for c in half['changed'].values()), data
    print('NATIVE EXR CONTROL PASS', bpy.app.version_string, json.dumps(data,sort_keys=True))
