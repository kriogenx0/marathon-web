# AI texture upscaling test

Experiment: run Marathon Infinity's 8-bit textures through a Real-ESRGAN-family
upscaler and load them as an Aleph One high-res texture plugin.

Replacement textures are used only by the **OpenGL renderer** (desktop builds).
The web build uses the software renderer, which ignores them, so a plugin made
this way has no effect in the browser until the port gets a WebGL renderer.

```sh
python3 -m venv venv && venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
venv/bin/pip install spandrel pillow numpy
curl -LO https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth
venv/bin/python extract_shapes.py "data/Scenarios/Marathon Infinity/Shapes.shpA" orig 20      # collection 20 = level 1 walls
venv/bin/python upscale.py realesr-general-x4v3.pth up orig/c20_*.png                           # ~40 s on 4 CPU cores
```

Then make a plugin folder with `Plugin.xml` and an MML file containing one
`<texture coll="20" bitmap="N" normal_image="textures/c20_bNNN.png"/>` per
bitmap inside `<marathon><opengl>…</opengl></marathon>`, and drop it in
`~/.alephone/Plugins/`.

Size: collection 20 is 0.4 MB of 8-bit data and 9.2 MB as 4x PNGs (about 22x).
