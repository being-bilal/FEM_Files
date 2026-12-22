"""OPTUM GX diagnostic model: stable initial stress only.

Case basis: soft clay, Zone III project setup.

This script deliberately contains only the plain soil domain. It does not yet
include tunnel voids, tunnel linings, TBM geometry, or seismic loading. Run it
first to confirm that the geostatic initial stress state is stable. Add the
horseshoe excavation only after this script runs successfully.
"""

from OptumGX import *
import os


PROJECT_NAME = "SoftClay_ZoneIII_InitialStress_Test"
DOMAIN_WIDTH = 90.0       # m
DOMAIN_HEIGHT = 60.0      # m
ELEMENT_TARGET = 500      # below the 1,000-element license ceiling


# Start a new project and create a 2D plane-strain model.
gx = GX()
prj = gx.create_project(PROJECT_NAME)

try:
    prj.get_current_model().delete()
except Exception:
    pass

model = prj.create_model(
    "Plain soil - initial stress",
    model_type="plane_strain",
)
stage_initial = model.create_stage("Stage 0 - plain soil initial stress")


# Reference-paper soft-clay properties.
# Units: E in MPa, c in kPa, gamma in kN/m3, angles in degrees.
soft_clay = prj.MohrCoulomb(
    name="Soft clay - initial stress test",
    color=rgb(185, 137, 129),
    E=30.0,
    nu=0.25,
    c=15.0,
    phi=24.0,
    psi=0.0,
    gamma_dry=18.0,
    gamma_sat=20.0,
    K0=0.50,
    drainage="drained_undrained",
)


# Plain soil only: no tunnel polygons, voids, plates, loads, or seismic load.
model.add_rectangle([0.0, 0.0], [DOMAIN_WIDTH, DOMAIN_HEIGHT])
soil_face = model.select(p0=[5.0, 5.0], types="face")
model.set_solid(shapes=soil_face, material=soft_clay)


# Standard geotechnical boundaries:
# base fixed in x and y; side boundaries fixed in x; top boundary free.
model.set_standard_fixities()


# Use elastic initialization first. After this runs successfully, change
# initial_stress_type to "elastoplastic" and rerun as a second check.
stage_initial.set_analysis_properties(
    analysis_type="initial_stress",
    element_type="mixed",
    no_of_elements=ELEMENT_TARGET,
    mesh_adaptivity="no",
    initial_stresses="automatic",
    initial_stress_type="elastic",
)


RUN_ANALYSIS = True
if RUN_ANALYSIS:
    prj.run_analysis()
    out = stage_initial.output
    print("Initial stress analysis completed.")
    print("Maximum displacement:", out.global_results.max_displacement)
    print("Critical results:", repr(out.critical_results))


# Save the diagnostic project so it can be opened in GX.
gx.save_project(
    file_path=os.path.join(os.getcwd(), PROJECT_NAME + ".gxx")
)

