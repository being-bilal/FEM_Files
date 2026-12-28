"""Twin Tunnel Journal | OPTUM GX parametric pseudo-static analysis.

Current study: soft ground, D = 10 m, spacing = 1.0D / 1.5D / 2.0D / 2.5D,
seismic zones II / III / IV / V. All cases use a common 90 m x 60 m domain.

Run using Optum GX's configured Python interpreter (OptumGX package).
    python twin_tunnel_seismic_stages.py --build-only
    python twin_tunnel_seismic_stages.py --output twin_tunnel_solved.gxx
    python twin_tunnel_seismic_stages.py --baseline-only --build-only

The first command creates the full project without solving; inspect it in GX.
Run the inspected project directly in GX, or use the second command to build
and solve all 22 linked models in a separate file.
Use --output PATH to choose a different .gxx output file.
A pre-existing output file is deliberately not overwritten.

Material source: the original horseshe_tunnel.g2x project in this repository,
materials "Soft Ground" and "Concrete lining" (IDs 22 and 23).
Seismic source: IS 1893 (Part 1):2016, Table 3, clause 6.4.2.
For this parametric study kx = Z (not the code's design coefficient Ah).
This is a pseudo-static sensitivity study, not a dynamic seismic analysis or
a demonstration of tunnel-design code compliance.

Optum GX uses models with implicit stages, as in the user's recorded script.
The actual GX geometry, material values and FE results must be verified in GX.
"""

import argparse
from math import cos, sin, tau, isclose
from pathlib import Path


# ---------------------------------------------------------------------------
# STUDY PARAMETERS (only spacing and horizontal acceleration are varied)
# ---------------------------------------------------------------------------
WIDTH = 90.0
HEIGHT = 60.0
HX, HY = 30.0, 30.0
HORSESHOE_RADIUS = 3.0
INVERT_Y = HY - 3.0
TBM_DIAMETER = 10.0
CIRCLE_SEGMENTS = 36
SPACINGS = (2.5, 2.0, 1.5, 1.0)
ZONE_FACTORS = {"II": 0.10, "III": 0.16, "IV": 0.24, "V": 0.36}
SEISMIC_KY = 0.0
MESH_ELEMENTS = 1000
LOCAL_MESH_SIZE = 0.7

INITIAL_NAME = "Initial stresses"
EXCAVATION_NAME = "Excavation"
SOIL_NAME = "Soft Clay - Paper"
LINING_NAME = "Concrete lining - Paper"

# Matches the original recorded GX script: explicit soil interface and
# local mesh size on straight horseshoe edges only; the arch and TBM
# use the GX defaults. Do not change these independently between cases.
# The geometry is a clean closed horseshoe without leftover lower arc edges.
STRAIGHT_HORSESHOE_EDGE_POINTS = [
    [HX - HORSESHOE_RADIUS, (HY + INVERT_Y) / 2],
    [HX + HORSESHOE_RADIUS, (HY + INVERT_Y) / 2],
    [HX, INVERT_Y],
]
SOIL_FACE_POINT = [9.0, 30.0]


def create_materials(project):
    """Define new project materials without requiring any imported library."""
    # Exact values from the old G2 material. GX E is in MPa, c is in kPa,
    # and hydraulic conductivities are in m/day. Hydraulic Ky is NOT the
    # vertical seismic coefficient; keep the original soil permeability.
    soil = project.MohrCoulomb(
        name=SOIL_NAME,
        parameter_set="A",
        E=30.0,
        nu=0.25,
        c=15.0,
        phi=24.0,
        flow_rule="associated",
        psi=0.0,  # Stored in G2; not an independent angle for associated flow.
        gamma_dry=18.0,
        gamma_sat=20.0,
        K0=0.50,
        drainage="drained_undrained",
        cavitation_cutoff="no",
        dilation_cap="no",
        tension_cutoff="no",
        softening=False,
        hydraulic_conductivity_option="isotropic",
        K=1.0e-5,
        hydraulic_model="basic",
    )

    # GX GeneralPlate accepts the same EA/EI/capacities as G2 plate material.
    # The original G2 lining was a nominal 0.30 m thick plate.
    # Use its actual stored stiffness rather than rounded paper values.
    # G2 plate weight: 12 kg/m/m. GX uses kN/m², so convert mass to force.
    lining = project.GeneralPlate(
        name=LINING_NAME,
        model="isotropic",
        EA=9486600.0,
        EI=71100.0,
        n_p=5000.0,
        m_p=800.0,
        yield_condition="square",
        weight=12.0 * 9.81 / 1000.0,
        permeable="no",
        reducible_strength="no",
    )
    return soil, lining


# ---------------------------------------------------------------------------
# GEOMETRY
# ---------------------------------------------------------------------------
def circle_vertices(cx, cy, radius, segments=CIRCLE_SEGMENTS):
    """Polygon vertices in the same 10-degree increments as the GX recording."""
    return [
        [
            round(cx + radius * cos(tau * i / segments), 9),
            round(cy + radius * sin(tau * i / segments), 9),
        ]
        for i in range(segments)
    ]


def midpoint(a, b):
    return [round((a[0] + b[0]) / 2, 6), round((a[1] + b[1]) / 2, 6)]


def closed_edge_midpoints(vertices):
    return [
        midpoint(a, b)
        for a, b in zip(vertices, vertices[1:] + vertices[:1])
    ]


def horseshoe_arch_vertices():
    # Right springline -> crown -> left springline (18 straight facets).
    return circle_vertices(HX, HY, HORSESHOE_RADIUS)[: CIRCLE_SEGMENTS // 2 + 1]


def build_domain(model, soil):
    model.add_line([WIDTH, 0.0], [0.0, 0.0])
    model.add_line([0.0, 0.0], [0.0, HEIGHT])
    model.add_line([0.0, HEIGHT], [WIDTH, HEIGHT])
    model.add_line([WIDTH, HEIGHT], [WIDTH, 0.0])

    model.set_solid(model.select(SOIL_FACE_POINT, types="face"), soil)
    for point, support_type in [
        ([WIDTH / 2, 0.0], "full"),
        ([0.0, HEIGHT / 2], "normal"),
        ([WIDTH, HEIGHT / 2], "normal"),
    ]:
        model.set_support(
            shapes=model.select(point, types="edge"), type=support_type
        )


def excavate_horseshoe(model, lining):
    """Closed 6 x 6 m arch + straight walls + invert; no internal diameter."""
    arch = horseshoe_arch_vertices()
    for a, b in zip(arch, arch[1:]):
        model.add_line(a, b)

    # Preserve the direction of the three straight segments in the recording.
    model.add_line([27.0, 30.0], [27.0, 27.0])
    model.add_line([33.0, 27.0], [33.0, 30.0])
    model.add_line([27.0, 27.0], [33.0, 27.0])

    # Explicit void operation documented by GX: preserve the perimeter.
    void = model.select([HX, HY - 1.0], types="face")
    model.delete_interior(void)

    for point in STRAIGHT_HORSESHOE_EDGE_POINTS:
        edge = model.select(point, types="edge")
        plate = model.set_plate(edge, lining)
        plate.interface_plus.material = SOIL_NAME
        model.set_mesh_size(shapes=edge, mesh_size=LOCAL_MESH_SIZE)

    arch_points = [midpoint(a, b) for a, b in zip(arch, arch[1:])]
    model.set_plate(model.select(arch_points, types="edge"), lining)


def excavate_tbm(model, spacing, lining):
    """Add a circular 36-facet void and install its lining in the same stage."""
    cx = HX + spacing * TBM_DIAMETER
    cy = HY
    radius = TBM_DIAMETER / 2

    # Refuse overlaps or out-of-domain tunnel geometry.
    clear_gap = cx - radius - (HX + HORSESHOE_RADIUS)
    if clear_gap <= 0 or not (0 < cx - radius < cx + radius < WIDTH):
        raise ValueError(f"Invalid tunnel geometry at spacing {spacing}D.")
    if not (0 < cy - radius < cy + radius < HEIGHT):
        raise ValueError("TBM tunnel lies outside the model domain.")

    model.add_circle([cx, cy], radius, CIRCLE_SEGMENTS)
    model.delete_interior(model.select([cx, cy], types="face"))

    # Midpoints (not points on the ideal circular arc) select actual GX facets.
    perimeter = closed_edge_midpoints(circle_vertices(cx, cy, radius))
    model.set_plate(model.select(perimeter, types="edge"), lining)


# ---------------------------------------------------------------------------
# ANALYSIS SETTINGS -- copied from the user's OptumGX-generated prototype
# ---------------------------------------------------------------------------
def common_settings(model):
    model.design_approach = "Unity"
    model.effective_stress_type = "terzaghi"
    model.element_type = "mixed"
    model.mesh_option = "coarse"
    model.no_of_elements = MESH_ELEMENTS


def initial_settings(model):
    common_settings(model)
    model.analysis_type = "initial_stress"
    model.zoom_all()


def deformation_settings(model, parent):
    common_settings(model)
    model.analysis_type = "deformation"
    model.deformation_analysis_type = "elastoplastic"
    model.from_model = parent
    model.reset_displacements = False
    model.time_scope = "long_term"
    model.mesh_adaptivity = False
    model.zoom_all()


def stage_name(spacing):
    return f"TBM {TBM_DIAMETER:g}m {spacing:.1f}D"


# ---------------------------------------------------------------------------
# CREATE ONE SHARED BASELINE AND ALL INDEPENDENT BRANCHES
# ---------------------------------------------------------------------------
def build_project(gx, name, baseline_only=False):
    project = gx.create_project(name=name)
    project.get_model("Model A").delete()
    soil, lining = create_materials(project)
    models = []

    # 01: COMMON INITIAL STRESSES
    initial = project.create_model(name=INITIAL_NAME, model_type="plane_strain")
    build_domain(initial, soil)
    initial_settings(initial)
    models.append(initial)

    # 02: COMMON HORSESHOE EXCAVATION
    # Fresh model with the same domain, then the horseshoe excavation.
    horse = project.create_model(
        name=EXCAVATION_NAME, model_type="plane_strain"
    )
    build_domain(horse, soil)
    excavate_horseshoe(horse, lining)
    deformation_settings(horse, INITIAL_NAME)
    models.append(horse)

    spacings = (2.5,) if baseline_only else SPACINGS
    zones = {"II": ZONE_FACTORS["II"]} if baseline_only else ZONE_FACTORS

    # Each static branch has Excavation as its parent, not another spacing.
    # Clone preserves exactly the same horseshoe, interfaces, soil, and
    # boundary conditions instead of redrawing them for every spacing.
    for spacing in spacings:
        name_static = stage_name(spacing)
        static = horse.clone(name_static)
        static.name = name_static
        excavate_tbm(static, spacing, lining)
        deformation_settings(static, EXCAVATION_NAME)
        models.append(static)

        # The four seismic models are sibling clones of the STATIC model.
        # No seismic case inherits from a different zone.
        for zone, kx in zones.items():
            name_seismic = f"{name_static} Zone {zone}"
            seismic = static.clone(name_seismic)
            seismic.name = name_seismic
            deformation_settings(seismic, name_static)
            seismic.seismic_accelerations = "Yes"
            seismic.seismic_ky = SEISMIC_KY
            seismic.seismic_kx = kx
            models.append(seismic)

    expected_models = 2 + len(spacings) * (1 + len(zones))
    if len(models) != expected_models:
        raise RuntimeError("Incorrect number of study models.")

    for model in models:
        model.set_run_flag("run")

    return project, models


def check_geometry_parameters():
    """Standalone numerical consistency checks (no installed GX required)."""
    arch = horseshoe_arch_vertices()
    assert len(arch) == 19
    assert arch[0] == [33.0, 30.0] and arch[-1] == [27.0, 30.0]
    assert arch[9] == [30.0, 33.0]
    assert CIRCLE_SEGMENTS == 36 and SEISMIC_KY == 0.0
    assert list(ZONE_FACTORS.values()) == [0.10, 0.16, 0.24, 0.36]
    for spacing, expected_center, expected_gap in [
        (2.5, 55.0, 17.0),
        (2.0, 50.0, 12.0),
        (1.5, 45.0, 7.0),
        (1.0, 40.0, 2.0),
    ]:
        cx = HX + spacing * TBM_DIAMETER
        assert isclose(cx, expected_center)
        assert isclose(cx - TBM_DIAMETER / 2 - (HX + HORSESHOE_RADIUS),
                       expected_gap)
        assert len(closed_edge_midpoints(
            circle_vertices(cx, HY, TBM_DIAMETER / 2))) == CIRCLE_SEGMENTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-only", action="store_true",
                        help="Create and save all stages without running FE analysis.")
    parser.add_argument("--baseline-only", action="store_true",
                        help="Build only the original four-stage 2.5D Zone II case.")
    parser.add_argument("--output", type=Path,
                        help="Output .gxx file (must not already exist).")
    args = parser.parse_args()

    check_geometry_parameters()
    filename = ("twin_tunnel_soft_clay_D10_2p5D_zoneII.gxx" if args.baseline_only
                else "twin_tunnel_soft_clay_D10_all_spacings_zones.gxx")
    output = (args.output or Path(__file__).resolve().parent / filename).resolve()
    if output.suffix.lower() != ".gxx":
        parser.error("--output must end in .gxx")
    if output.exists():
        parser.error(f"Output already exists: {output}. Choose another --output.")
    if not output.parent.is_dir():
        parser.error(f"Output directory does not exist: {output.parent}")

    # Imported here so the pure-Python geometry checks can be run separately.
    from OptumGX import GX

    gx = GX()
    project, models = build_project(gx, output.stem, args.baseline_only)

    print(f"Created {len(models)} linked models:")
    for i, model in enumerate(models, 1):
        print(f"{i:02d}. {model.name}")

    # Save before solving so even a solver error leaves a reviewable project.
    gx.save_project(file_path=str(output))
    print(f"Saved project: {output}")
    if not args.build_only:
        project.run_analysis()
        gx.save_project(file_path=str(output))
        print(f"Finished analysis and saved project: {output}")


if __name__ == "__main__":
    main()
