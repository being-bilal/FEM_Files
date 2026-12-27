# Direct replay of the supplied Optum GX export.
from OptumGX import *

gx = GX()
project = gx.create_project(name='initial_soft_clay_TBM_10m_2p5D_zoneII.gxx')

model = project.get_model('Model A')
model.delete()

model = project.create_model(name='intial stresses', model_type='plane_strain')
model.add_line([90.0, 0.0], [0.0, 0.0])
model.add_line([0.0, 0.0], [0.0, 60.0])
model.add_line([0.0, 60.0], [90.0, 60.0])
model.add_line([90.0, 60.0], [90.0, 0.0])

shapes = model.select([30.0, 20.0], types='face')
material = project.get_material('Soft Clay - Paper')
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
model.mesh_option = 'coarse'
model.no_of_elements = 1000
model.zoom_all()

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
material = project.get_material('Soft Clay - Paper')
model.set_solid(shapes, material)

model.add_line([27.0, 30.0], [27.0, 27.0])
model.add_line([33.0, 27.0], [33.0, 30.0])
model.add_line([27.0, 27.0], [33.0, 27.0])

shapes = model.select([27.0, 28.5], types='edge')
material = project.get_material('Concrete lining (G2)')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Clay - Paper'

shapes = model.select([33.0, 28.5], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Clay - Paper'

shapes = model.select([30.0, 27.0], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Clay - Paper'

shapes = model.select([45.0, 0.0], types='edge')
model.set_support(shapes=shapes, type='full')

shapes = model.select([0.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

shapes = model.select([90.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

shapes = model.select([27.0, 28.5], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([33.0, 28.5], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([30.0, 27.0], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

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

model = project.create_model(name='TBM 10m 2p5D Zone II', model_type='plane_strain')
model.add_line([90.0, 0.0], [0.0, 0.0])
model.add_line([0.0, 0.0], [0.0, 60.0])
model.add_line([0.0, 60.0], [90.0, 60.0])
model.add_line([90.0, 60.0], [90.0, 0.0])

shapes = model.select([30.0, 20.0], types='face')
material = project.get_material('Soft Clay - Paper')
model.set_solid(shapes, material)

model.add_circle([30.0, 30.0], 3.0, 36)
model.add_line([27.0, 30.0], [33.0, 30.0])

shapes = model.select([30.515668, 27.0755], types='face')
model.delete_shapes(shapes)

shapes = model.select([30.0, 30.0], types='edge')
model.delete_shapes(shapes)
model.add_line([27.0, 30.0], [27.0, 27.0])
model.add_line([33.0, 27.0], [33.0, 30.0])
model.add_line([27.0, 27.0], [33.0, 27.0])

shapes = model.select([27.0, 28.5], types='edge')
material = project.get_material('Concrete lining (G2)')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Clay - Paper'

shapes = model.select([33.0, 28.5], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Clay - Paper'

shapes = model.select([
    [29.739528, 27.022788],
    [30.260472, 27.022788],
    [28.5, 27.0],
    [31.5, 27.0]
    ], types='edge')
plate = model.set_plate(shapes, material)
plate.interface_plus.material = 'Soft Clay - Paper'

model.add_circle([55.0, 30.0], 5.0, 36)
model.add_line([50.0, 30.0], [60.0, 30.0])

shapes = model.select([
    [51.651978, 26.44655],
    [50.248611, 31.122747]
    ], types='face')
model.delete_shapes(shapes)

shapes = model.select([45.0, 0.0], types='edge')
model.set_support(shapes=shapes, type='full')

shapes = model.select([0.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

shapes = model.select([90.0, 30.0], types='edge')
model.set_support(shapes=shapes, type='normal')

shapes = model.select([27.0, 28.5], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([33.0, 28.5], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

shapes = model.select([
    [29.739528, 27.022788],
    [30.260472, 27.022788],
    [28.5, 27.0],
    [31.5, 27.0]
    ], types='edge')
model.set_mesh_size(shapes=shapes, mesh_size=0.7)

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

model = project.get_model('intial stresses')
model.set_run_flag('run')

model = project.get_model('Excavation')
model.set_run_flag('run')

model = project.get_model('TBM 10m 2p5D Zone II')
model.set_run_flag('run')
project.run_analysis()

model = project.get_model('Excavation')

shapes = model.select([
    [32.977212, 30.260472],
    [32.886751, 30.773502],
    [30.773502, 32.886751],
    [32.708577, 31.26303],
    [32.448105, 31.714181],
    [32.113248, 32.113248],
    [31.714181, 32.448105],
    [31.26303, 32.708577],
    [30.260472, 32.977212],
    [29.739528, 32.977212],
    [29.226498, 32.886751],
    [28.73697, 32.708577],
    [28.285819, 32.448105],
    [27.886752, 32.113248],
    [27.551895, 31.714181],
    [27.291423, 31.26303],
    [27.113249, 30.773502],
    [27.022788, 30.260472]
    ], types='edge')
material = project.get_material('Concrete lining (G2)')
plate = model.set_plate(shapes, material)

model = project.get_model('TBM 10m 2p5D Zone II')

shapes = model.select([
    [32.977212, 30.260472],
    [32.708577, 31.26303],
    [27.551895, 31.714181],
    [28.73697, 32.708577],
    [30.773502, 32.886751],
    [29.226498, 32.886751],
    [32.886751, 30.773502],
    [31.26303, 32.708577],
    [32.448105, 31.714181],
    [32.113248, 32.113248],
    [31.714181, 32.448105],
    [30.260472, 32.977212],
    [29.739528, 32.977212],
    [28.285819, 32.448105],
    [27.886752, 32.113248],
    [27.291423, 31.26303],
    [27.113249, 30.773502],
    [27.022788, 30.260472]
    ], types='edge')
material = project.get_material('Concrete lining (G2)')
plate = model.set_plate(shapes, material)

shapes = model.select([
    [59.962019, 30.43412],
    [59.080175, 32.856969],
    [57.856969, 34.080175],
    [59.811251, 31.289171],
    [58.52208, 26.47792],
    [59.514295, 32.10505],
    [58.52208, 33.52208],
    [57.10505, 34.514295],
    [56.289171, 34.811251],
    [55.43412, 34.962019],
    [54.56588, 34.962019],
    [53.710829, 34.811251],
    [52.89495, 34.514295],
    [52.143031, 34.080175],
    [51.47792, 33.52208],
    [50.919825, 32.856969],
    [50.485705, 32.10505],
    [52.89495, 25.485705],
    [59.080175, 27.143031],
    [50.188749, 31.289171],
    [50.037981, 30.43412],
    [50.037981, 29.56588],
    [50.188749, 28.710829],
    [50.485705, 27.89495],
    [50.919825, 27.143031],
    [51.47792, 26.47792],
    [52.143031, 25.919825],
    [53.710829, 25.188749],
    [54.56588, 25.037981],
    [55.43412, 25.037981],
    [56.289171, 25.188749],
    [57.10505, 25.485705],
    [57.856969, 25.919825],
    [59.514295, 27.89495],
    [59.811251, 28.710829],
    [59.962019, 29.56588]
    ], types='edge')
plate = model.set_plate(shapes, material)

model.name = 'TBM 10m 2p5D'
project.run_analysis()

model = model.clone('Model A')
model.name = 'TBM 10m 2.5D Zone2'

model = project.get_model('TBM 10m 2p5D')
model.name = 'TBM 10m 2.5D'

model = project.get_model('Excavation')
model.from_model = 'intial stresses'

model = project.get_model('TBM 10m 2.5D')
model.from_model = 'Excavation'

model = project.get_model('TBM 10m 2.5D Zone2')
model.from_model = 'Excavation'
project.run_analysis()

model.seismic_accelerations = 'Yes'
model.seismic_ky = 0.0
model.seismic_kx = 0.1
project.run_analysis()

model = project.get_model('intial stresses')
model.set_run_flag('none')

model = project.get_model('Excavation')
model.set_run_flag('none')

model = project.get_model('TBM 10m 2.5D')
model.set_run_flag('none')

model = project.get_model('TBM 10m 2.5D Zone2')
model.set_run_flag('none')

model = project.get_model('intial stresses')
model.set_run_flag('run')

model = project.get_model('Excavation')
model.set_run_flag('run')

model = project.get_model('TBM 10m 2.5D')
model.set_run_flag('run')

model = project.get_model('TBM 10m 2.5D Zone2')
model.set_run_flag('run')

model = project.get_model('Excavation')
project.run_analysis()
