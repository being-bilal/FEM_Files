"""Stage 3 addition for the working Optum GX project.

Case: soft clay | Zone II | centre-to-centre spacing = 2.5D | TBM D = 10 m.

Paste this block after the working initial-stress and horseshoe-excavation
models, and before project.run_analysis(). It assumes the converted project
already contains the materials named:
    Soft Ground (G2)
    Concrete lining (G2)
"""

import math


# -----------------------------------------------------------------------------
# Stage 3: new TBM tunnel at 2.5D spacing
# -----------------------------------------------------------------------------
# Existing horseshoe centre = (30, 30)
# TBM diameter = 10 m, radius = 5 m
# Centre-to-centre spacing = 2.5D = 25 m
# TBM centre = (30 + 25, 30) = (55, 30)
model = project.create_model(
    name="Stage 3 - Soft clay - Zone II - 2.5D",
    model_type="plane_strain",
)

# Existing horseshoe geometry
model.add_circle([30.0, 30.0], 3.0, 36)
model.add_line([27.0, 30.0], [33.0, 30.0])

shapes = model.select([27.194282, 29.15798], types="face")
model.delete_shapes(shapes)

shapes = model.select([30.0, 30.0], types="edge")
model.delete_shapes(shapes)

# Outer domain
model.add_line([90.0, 60.0], [90.0, 0.0])
model.add_line([90.0, 0.0], [0.0, 0.0])
model.add_line([0.0, 0.0], [0.0, 60.0])
model.add_line([0.0, 60.0], [90.0, 60.0])

# Surrounding soft clay
shapes = model.select([9.0, 30.0], types="face")
soil_material = project.get_material("Soft Ground (G2)")
solid = model.set_solid(shapes, soil_material)

# New TBM tunnel: centre (55,30), radius 5 m
model.add_circle([55.0, 30.0], 5.0, 24)

# Delete the TBM soil face to create the excavation void.
shapes = model.select([50.113581, 30.0], types="face")
model.delete_shapes(shapes)

# Concrete lining material from the converted G2 project.
# These are the paper's Table 2 properties represented by this material:
# EA = 9.5e6 kN/m, EI = 7.1e4 kN m^2/m, yield force = 5.0e3 kN/m,
# yield moment = 8.0e2 kN m/m, and weight = 0.11772 kN/m^2.
lining_material = project.get_material("Concrete lining (G2)")

# Existing horseshoe lining: curved crown only.
# The circle has 36 segments; its upper semicircle contains 18 segments.
horseshoe_arc_midpoints = []
for i in range(18):
    theta = math.pi - (i + 0.5) * math.pi / 18.0
    horseshoe_arc_midpoints.append([
        30.0 + 3.0 * math.cos(theta),
        30.0 + 3.0 * math.sin(theta),
    ])

shapes = model.select(horseshoe_arc_midpoints, types="edge")
plate = model.set_plate(shapes, lining_material)
plate.interface_plus.material = "Soft Ground (G2)"

model.add_line([27.0, 30.0], [27.0, 27.0])
shapes = model.select([27.0, 28.5], types="edge")
plate = model.set_plate(shapes, lining_material)
plate.interface_plus.material = "Soft Ground (G2)"

model.add_line([33.0, 27.0], [33.0, 30.0])
shapes = model.select([33.0, 28.5], types="edge")
plate = model.set_plate(shapes, lining_material)
plate.interface_plus.material = "Soft Ground (G2)"

model.add_line([27.0, 27.0], [33.0, 27.0])
shapes = model.select([30.0, 27.0], types="edge")
plate = model.set_plate(shapes, lining_material)
plate.interface_plus.material = "Soft Ground (G2)"

# TBM lining: select all 24 circular boundary segments.
tbm_edge_midpoints = []
for i in range(24):
    theta = 2.0 * math.pi * (i + 0.5) / 24.0
    tbm_edge_midpoints.append([
        55.0 + 5.0 * math.cos(theta),
        30.0 + 5.0 * math.sin(theta),
    ])

shapes = model.select(tbm_edge_midpoints, types="edge")
plate = model.set_plate(shapes, lining_material)
plate.interface_plus.material = "Soft Ground (G2)"

# Boundary conditions
shapes = model.select([45.0, 0.0], types="edge")
model.set_support(shapes=shapes, type="full")

shapes = model.select([0.0, 30.0], types="edge")
model.set_support(shapes=shapes, type="normal")

shapes = model.select([90.0, 30.0], types="edge")
model.set_support(shapes=shapes, type="normal")

# Local mesh controls around the existing horseshoe
for point in ([30.0, 30.0], [27.0, 28.5], [33.0, 28.5], [30.0, 27.0]):
    model.set_mesh_size(model.select(point, types="edge"), mesh_size=0.7)

for point in ([27.0, 30.0], [27.0, 27.0], [33.0, 27.0], [33.0, 30.0]):
    model.set_mesh_fan(model.select(point, types="vertex"), fan_angle=30.0)

# License-safe deformation analysis
model.reset_displacements = False
model.time_scope = "long_term"
model.design_approach = "Unity"
model.effective_stress_type = "terzaghi"
model.element_type = "mixed"
model.analysis_type = "deformation"
model.deformation_analysis_type = "elastoplastic"
model.mesh_option = "coarse"
model.no_of_elements = 1000
model.mesh_adaptivity = False
model.zoom_all()

# Apply the Zone II seismic setting in the GX GUI to this model before running
# the project. Then use Generate Project Python Code to capture that setting.

