"""Clean Optum GX model with the horseshoe lining on the curved arch.

Retained models:
    1. intial stresses
    2. Excavation

The horseshoe springline connector is used only temporarily to form the
opening and is not assigned a plate. The concrete lining is assigned to the
curved arch, side walls, and invert.
"""

from OptumGX import *
import math


gx = GX()
project = gx.create_project(name='initial_soft_clay_stage')

SOIL_NAME = 'Soft Clay - Paper'

# Paper soil properties: Mohr-Coulomb, E = 30 MPa, nu = 0.25,
# c = 15 kPa, phi = 24 deg, gamma_dry = 18 kN/m3,
# gamma_sat = 20 kN/m3, and K0 = 0.50.
soil_material = project.MohrCoulomb(
    name=SOIL_NAME,
    color=rgb(185, 137, 129),
    E=30.0,
    nu=0.25,
    c=15.0,
    phi=24.0,
    psi=0.0,
    gamma_dry=18.0,
    gamma_sat=20.0,
    K0=0.50,
    drainage='drained_undrained',
)

# The paper's lining is a General Plate. The material must be created or
# edited in the GX GUI with these Table 2 values before running this script:
#   normal stiffness = 9.5e6 kN/m
#   bending stiffness = 7.1e4 kN m^2/m
#   yield force = 5.0e3 kN/m
#   yield moment = 8.0e2 kN m/m
#   weight = 0.11772 kN/m^2
#
# GX does not expose the XML names EAx, EIx, Npx, Mpx, and Weight as writable
# Python properties. Therefore this script retrieves the verified material;
# it does not replace it with RigidPlate or silently change its properties.
try:
    lining_material = project.get_material('Concrete lining (G2)')
except Exception as exc:
    raise RuntimeError(
        "Create a General Plate material named 'Concrete lining (G2)' in GX "
        "with the paper's Table 2 properties, then run this script again."
    ) from exc


def select_upper_horseshoe_arc(model):
    """Select all 18 edges in the upper semicircular horseshoe arch."""
    points = []
    for i in range(18):
        theta = math.pi - (i + 0.5) * math.pi / 18.0
        points.append([
            30.0 + 3.0 * math.cos(theta),
            30.0 + 3.0 * math.sin(theta),
        ])
    return model.select(points, types='edge')


def select_tbm_boundary(model):
    """Select all 24 edges of the circular TBM boundary."""
    points = []
    for i in range(24):
        theta = 2.0 * math.pi * (i + 0.5) / 24.0
        points.append([
            55.0 + 5.0 * math.cos(theta),
            30.0 + 5.0 * math.sin(theta),
        ])
    return model.select(points, types='edge')


# Remove GX's default empty model.
model = project.get_model('Model A')
model.delete()


# -----------------------------------------------------------------------------
# Model 1: initial stresses
# -----------------------------------------------------------------------------
model = project.create_model(name='intial stresses', model_type='plane_strain')
model.add_line([90.0, 0.0], [0.0, 0.0])
model.add_line([0.0, 0.0], [0.0, 60.0])
model.add_line([0.0, 60.0], [90.0, 60.0])
model.add_line([90.0, 60.0], [90.0, 0.0])

model.set_solid(model.select([30.0, 20.0], types='face'), soil_material)
model.set_support(model.select([45.0, 0.0], types='edge'), type='full')
model.set_support(model.select([0.0, 30.0], types='edge'), type='normal')
model.set_support(model.select([90.0, 30.0], types='edge'), type='normal')

model.design_approach = 'Unity'
model.effective_stress_type = 'terzaghi'
model.element_type = 'mixed'
model.analysis_type = 'initial_stress'
model.mesh_option = 'coarse'
model.no_of_elements = 1000
model.zoom_all()


# -----------------------------------------------------------------------------
# Model 2: existing horseshoe tunnel excavation
# -----------------------------------------------------------------------------
model = project.create_model(name='Excavation', model_type='plane_strain')

# Create the circular construction geometry and split it at the springline.
model.add_circle([30.0, 30.0], 3.0, 36)
model.add_line([27.0, 30.0], [33.0, 30.0])

# Delete the lower circular soil face and then remove the temporary springline
# edge. The springline edge must not receive a plate.
model.delete_shapes(model.select([27.194282, 29.15798], types='face'))
model.delete_shapes(model.select([30.0, 30.0], types='edge'))

# Outer domain.
model.add_line([90.0, 60.0], [90.0, 0.0])
model.add_line([90.0, 0.0], [0.0, 0.0])
model.add_line([0.0, 0.0], [0.0, 60.0])
model.add_line([0.0, 60.0], [90.0, 60.0])

model.set_solid(model.select([9.0, 30.0], types='face'), soil_material)

# Horseshoe lining: curved arch only. There is deliberately no set_plate call
# on the line joining the two springlines.
arc_edges = select_upper_horseshoe_arc(model)
arc_plate = model.set_plate(arc_edges, lining_material)
arc_plate.interface_plus.material = SOIL_NAME

# Left side wall.
model.add_line([27.0, 30.0], [27.0, 27.0])
left_edges = model.select([27.0, 28.5], types='edge')
left_plate = model.set_plate(left_edges, lining_material)
left_plate.interface_plus.material = SOIL_NAME

# Right side wall.
model.add_line([33.0, 27.0], [33.0, 30.0])
right_edges = model.select([33.0, 28.5], types='edge')
right_plate = model.set_plate(right_edges, lining_material)
right_plate.interface_plus.material = SOIL_NAME

# Flat invert.
model.add_line([27.0, 27.0], [33.0, 27.0])
invert_edges = model.select([30.0, 27.0], types='edge')
invert_plate = model.set_plate(invert_edges, lining_material)
invert_plate.interface_plus.material = SOIL_NAME

model.set_support(model.select([45.0, 0.0], types='edge'), type='full')
model.set_support(model.select([0.0, 30.0], types='edge'), type='normal')
model.set_support(model.select([90.0, 30.0], types='edge'), type='normal')

# Refine the curved arch and the straight lining segments.
model.set_mesh_size(select_upper_horseshoe_arc(model), mesh_size=0.7)
model.set_mesh_size(model.select([27.0, 28.5], types='edge'), mesh_size=0.7)
model.set_mesh_size(model.select([33.0, 28.5], types='edge'), mesh_size=0.7)
model.set_mesh_size(model.select([30.0, 27.0], types='edge'), mesh_size=0.7)

model.set_mesh_fan(model.select([27.0, 27.0], types='vertex'), fan_angle=30.0)
model.set_mesh_fan(model.select([33.0, 27.0], types='vertex'), fan_angle=30.0)

model.reset_displacements = False
model.time_scope = 'long_term'
model.design_approach = 'Unity'
model.effective_stress_type = 'terzaghi'
model.element_type = 'mixed'
model.analysis_type = 'deformation'
model.deformation_analysis_type = 'elastoplastic'
model.mesh_option = 'coarse'
model.no_of_elements = 1000
model.mesh_adaptivity = False
model.zoom_all()


# Run the two retained models.
project.get_model('intial stresses').set_run_flag('run')
project.get_model('Excavation').set_run_flag('run')
project.run_analysis()
