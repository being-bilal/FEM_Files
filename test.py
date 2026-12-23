# Cleaned OptumGX script
# Retained models: intial stresses and Excavation only

from OptumGX import *

gx = GX()
project = gx.create_project(name='initial_soft_clay_stage')

# Remove the default empty model created by GX.
model = project.get_model('Model A')
model.delete()

# -----------------------------------------------------------------------------
# Model 1: Initial stresses
# -----------------------------------------------------------------------------
model = project.create_model(name='intial stresses', model_type='plane_strain')
model.add_line([90.0, 0.0], [0.0, 0.0])
model.add_line([0.0, 0.0], [0.0, 60.0])
model.add_line([0.0, 60.0], [90.0, 60.0])
model.add_line([90.0, 60.0], [90.0, 0.0])

shapes = model.select([30.0, 20.0], types='face')
material = project.get_material('Soft Ground (G2)')
model.set_solid(shapes, material)

shapes = model.select([45.0, 0.0], types='edge')
model.set_support(shapes=shapes, type='full')

shapes = model.select([0.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

shapes = model.select([90.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

model.design_approach = 'Unity'
model.effective_stress_type = 'terzaghi'
model.element_type = 'mixed'
model.analysis_type = 'initial_stress'
model.mesh_option = 'user'
model.no_of_elements = 1000
model.zoom_all()

# -----------------------------------------------------------------------------
# Model 2: Existing horseshoe-tunnel excavation
# -----------------------------------------------------------------------------
model = project.create_model(name='Excavation', model_type='plane_strain')
model.add_circle([30.0, 30.0], 3.0, 36)
model.add_line([27.0, 30.0], [33.0, 30.0])

shapes = model.select([27.194282, 29.15798], types='face')
model.delete_shapes(shapes)

shapes = model.select([30.0, 30.0], types='edge')
model.delete_shapes(shapes)

model.add_line([90.0, 60.0], [90.0, 0.0])
model.add_line([90.0, 0.0], [0.0, 0.0])
model.add_line([0.0, 0.0], [0.0, 60.0])
model.add_line([0.0, 60.0], [90.0, 60.0])

shapes = model.select([9.0, 30.0], types='face')
material = project.get_material('Soft Ground (G2)')
model.set_solid(shapes, material)

model.add_line([27.0, 30.0], [33.0, 30.0])

material = project.get_material('Concrete lining (G2)')

shapes = model.select([30.0, 30.0], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_minus.material = 'Soft Ground (G2)'

model.add_line([27.0, 30.0], [27.0, 27.0])
shapes = model.select([27.0, 28.5], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Ground (G2)'

model.add_line([33.0, 27.0], [33.0, 30.0])
shapes = model.select([33.0, 28.5], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Ground (G2)'

model.add_line([27.0, 27.0], [33.0, 27.0])
shapes = model.select([30.0, 27.0], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Ground (G2)'

shapes = model.select([45.0, 0.0], types='edge')
model.set_support(shapes=shapes, type='full')

shapes = model.select([0.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

shapes = model.select([90.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

shapes = model.select([30.0, 30.0], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([27.0, 28.5], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([33.0, 28.5], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([30.0, 27.0], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([27.0, 27.0], types='vertex')
model.set_mesh_fan(shapes=shapes, fan_angle=30.0)

shapes = model.select([33.0, 27.0], types='vertex')
model.set_mesh_fan(shapes=shapes, fan_angle=30.0)

model.reset_displacements = False
model.time_scope = 'long_term'
model.design_approach = 'Unity'
model.effective_stress_type = 'terzaghi'
model.element_type = 'mixed'
model.analysis_type = 'deformation'
model.deformation_analysis_type = 'elastoplastic'
model.mesh_option = 'user'
model.no_of_elements = 1000
model.mesh_adaptivity = True
model.adaptivity_iterations = 3
model.adaptivity_frequency = 3
model.start_elements = 1000
model.adaptivity_control = 'shear_dissipation'
model.zoom_all()

# Run only the two retained models.
model = project.get_model('intial stresses')
model.set_run_flag('run')

model = project.get_model('Excavation')
model.set_run_flag('run')

project.run_analysis()
