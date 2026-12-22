"""OPTUM GX starter model

Case: soft clay | Zone II | centre-to-centre spacing = 2.5D | TBM D = 10 m

This is a first-pass geometry/material script for checking in the GX GUI.
The horseshoe and circular boundaries are represented with polygonal curves so
that the geometry can be inspected and replaced by GX-generated code if needed.

The three initial soil stages are intentionally not created here.  This script
starts from a plain domain, builds the existing horseshoe tunnel, and creates
the selected interaction case.  Add the Zone II seismic setting in the GUI and
then use GX's Generate Project Python Code fedfature to replace the marked
seismic/plate lines with the exact API calls for your installed GX version.
"""

from OptumGX import *
import math
import os


# -----------------------------------------------------------------------------
# Case definition
# -----------------------------------------------------------------------------
PROJECT_NAME = "Stage_004_SoftClay_ZoneII_2p5D_D10"

DOMAIN_WIDTH = 90.0       # m
DOMAIN_HEIGHT = 60.0      # m

# Coordinates follow the reference paper: existing horseshoe centre at (30, 30)
# and crown at y = 33 m, i.e. 27 m below the 60 m ground surface.
HX = 30.0
HY = 30.0
HORSESHOE_W = 6.0         # m
HORSESHOE_H = 6.0         # m

TBM_D = 10.0              # m, reference-paper TBM diameter
SPACING_RATIO = 2.5
TBM_CENTRE_X = HX + SPACING_RATIO * TBM_D  # 55 m, to the right of horseshoe
TBM_CENTRE_Y = HY

SOIL = {
    "name": "Soft clay",
    "E": 30.0,             # MPa
    "nu": 0.25,
    "c": 15.0,             # kPa
    "phi": 24.0,           # degrees; reference-paper baseline
    "psi": 0.0,
    "gamma_dry": 18.0,     # kN/m3
    "gamma_sat": 20.0,     # kN/m3
    "K0": 0.50,
}

SEISMIC_ZONE = "Zone II"


# -----------------------------------------------------------------------------
# Geometry helpers
# -----------------------------------------------------------------------------
def horseshoe_points(cx, cy, radius=3.0, wall_bottom=27.0, n_arc=16):
    """Return a polygon for a 6 m wide x 6 m high horseshoe opening."""
    pts = [[cx - radius, wall_bottom], [cx - radius, cy]]
    for i in range(n_arc + 1):
        theta = math.pi - math.pi * i / n_arc
        pts.append([cx + radius * math.cos(theta),
                    cy + radius * math.sin(theta)])
    pts.extend([[cx + radius, wall_bottom], [cx - radius, wall_bottom]])
    return pts


def circle_points(cx, cy, radius, n=32):
    """Return a polygonal circle suitable for a first GUI check."""
    return [[cx + radius * math.cos(2 * math.pi * i / n),
             cy + radius * math.sin(2 * math.pi * i / n)]
            for i in range(n)]


# -----------------------------------------------------------------------------
# Application and project
# -----------------------------------------------------------------------------
gx = GX()
prj = gx.create_project(PROJECT_NAME)

# Remove the default model and create a 2D plane-strain model.
try:
    prj.get_current_model().delete()
except Exception:
    pass

model = prj.create_model("Soft clay - Zone II - 2.5D - D10",
                         model_type="plane_strain")

# The model is deliberately split into two calculation stages:
#   stage_1: initial stress + existing horseshoe construction
#   stage_2: TBM construction + final Zone II loading/results
stage_1 = model.create_stage("Stage 004A - initial stress + horseshoe")
stage_2 = model.create_stage("Stage 004B - TBM 2.5D D10 + Zone II")


# -----------------------------------------------------------------------------
# Soil material
# -----------------------------------------------------------------------------
soft_clay = prj.MohrCoulomb(
    name="Soft clay - paper baseline",
    color=rgb(185, 137, 129),
    E=SOIL["E"],
    nu=SOIL["nu"],
    c=SOIL["c"],
    phi=SOIL["phi"],
    psi=SOIL["psi"],
    gamma_dry=SOIL["gamma_dry"],
    gamma_sat=SOIL["gamma_sat"],
    K0=SOIL["K0"],
    # Keep this as a drained/undrained GUI-check setting until the intended
    # total-stress treatment is confirmed for the final study.
    drainage="drained_undrained",
)


# -----------------------------------------------------------------------------
# Domain and tunnel boundaries
# -----------------------------------------------------------------------------
model.add_rectangle([0.0, 0.0], [DOMAIN_WIDTH, DOMAIN_HEIGHT])

horseshoe = horseshoe_points(HX, HY)
tbm = circle_points(TBM_CENTRE_X, TBM_CENTRE_Y, TBM_D / 2.0)

# Add tunnel outlines.  In the GUI, delete the enclosed soil faces to create
# the openings, then assign the lining plate to the boundary edges.
model.add_polygon(points=horseshoe)
model.add_polygon(points=tbm)

# Assign soil to the surrounding domain.  The point is outside both openings.
soil_face = model.select(p0=[5.0, 5.0], types="face")
model.set_solid(shapes=soil_face, material=soft_clay)


# -----------------------------------------------------------------------------
# Tunnel lining placeholder
# -----------------------------------------------------------------------------
# The reference paper models both linings as concrete plate elements, thickness
# 0.30 m, with E = 3.16e7 kPa, normal stiffness 9.5e6 kN/m, and bending
# stiffness 7.1e4 kNm2/m.  Use GX's GUI to create the concrete plate material
# and assign it to both tunnel boundaries, then generate the Python code.
#
# Example of the assignment once the exact generated material object is known:
#     model.set_plate(horseshoe_edges, lining_material)
#     model.set_plate(tbm_edges, lining_material)
#
# Do not substitute RigidPlate for the final study unless that is intentionally
# part of the modelling assumption.


# -----------------------------------------------------------------------------
# Supports and stage activation
# -----------------------------------------------------------------------------
model.set_standard_fixities()

# The two polygonal faces are currently geometry helpers.  In the GUI, delete
# the enclosed faces (or convert them to voids) and use the generated activation
# commands so that:
#   - stage_1 has the horseshoe opening and lining active;
#   - stage_2 additionally has the TBM opening and lining active.
#
# The exact feature handles depend on the selections made in the GUI, so this
# is intentionally left for GX's code generator after visual verification.


# -----------------------------------------------------------------------------
# Analysis settings
# -----------------------------------------------------------------------------
stage_1.set_analysis_properties(
    analysis_type="initial_stress",
    element_type="mixed",
    # License limit: maximum 1,000 elements (coarse mesh).
    no_of_elements=1000,
    mesh_adaptivity="no",
    initial_stresses="automatic",
    initial_stress_type="elastoplastic",
)

stage_2.set_analysis_properties(
    analysis_type="deformation",
    element_type="mixed",
    # License limit: maximum 1,000 elements (coarse mesh).
    no_of_elements=1000,
    mesh_adaptivity="no",
    from_stage=stage_1,
    initial_stresses="automatic",
    reset_displacements="no",
    time_scope="short_term",
    deformation_target="time",
    deformation_time=1.0,
    deformation_no_of_steps=1,
    deformation_time_step_variation="linear",
)

# Zone II seismic loading is deliberately not hard-coded here.  Configure the
# seismic acceleration/multiplier in the GX GUI first, verify the direction and
# code value, then replace this comment block with the code generated by GX.
# The current GX documentation identifies seismic multiplier settings for
# eligible seismic limit-analysis models; confirm that the selected analysis
# type is appropriate for the intended IS-code pseudo-static study.


# -----------------------------------------------------------------------------
# Run and basic output
# -----------------------------------------------------------------------------
# Uncomment only after the geometry, tunnel voids, lining, activation, and
# Zone II seismic setting have been verified in the GX GUI.
#
# prj.run_analysis()
# out = stage_2.output       # Extract once, then query the Python object.
# print("Case:", PROJECT_NAME)
# print("Maximum displacement:", out.global_results.max_displacement)
# print("Critical response:", repr(out.critical_results))

# Save a GX project for GUI checking.
save_project = True
if save_project:
    out_dir = os.getcwd()
    gx.save_project(file_path=os.path.join(out_dir, PROJECT_NAME + ".gxx"))

