# The pictures of the cards

The road and the training room are rendered with Blender's Python module (`bpy`), Pillow and NumPy. `render.sh` makes every picture, and `pack.py` puts them in `custom_components/pace_rider/frontend/pictures` with their places in `places.js`. Riders of the integration need none of this.

The rider's body is posed from the MakeHuman base mesh, skeleton and shapes in `body/makehuman`. They are CC0; the licence is beside them.
