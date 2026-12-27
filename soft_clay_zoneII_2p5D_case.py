"""Replay the four-model Optum GX export and optionally write result checks as CSV."""

import argparse
import csv
from pathlib import Path
import sys


CLAY = "Soft Clay - Paper"
LINING = "Concrete lining (G2)"
INITIAL = "intial stresses"  # Name in the GX export, including the spelling.
EXCAVATION = "Excavation"
TBM_ORIGINAL = "TBM 10m 2p5D Zone II"
TBM_INTERMEDIATE = "TBM 10m 2p5D"
TBM = "TBM 10m 2.5D"
ZONE2 = "TBM 10m 2.5D Zone2"
FINAL_MODELS = (INITIAL, EXCAVATION, TBM, ZONE2)

DOMAIN = (
    ([90.0, 0.0], [0.0, 0.0]),
    ([0.0, 0.0], [0.0, 60.0]),
    ([0.0, 60.0], [90.0, 60.0]),
    ([90.0, 60.0], [90.0, 0.0]),
)
LOWER_EXCAVATION_EDGES = ([27.0, 28.5], [33.0, 28.5], [30.0, 27.0])
LOWER_TBM_EDGES = (
    [27.0, 28.5], [33.0, 28.5],
    [[29.739528, 27.022788], [30.260472, 27.022788], [28.5, 27.0], [31.5, 27.0]],
)

# Keep the recorded pick coordinates, order, and grouping for each plate call.
EXCAVATION_CROWN = [
    [32.977212, 30.260472], [32.886751, 30.773502], [30.773502, 32.886751],
    [32.708577, 31.26303], [32.448105, 31.714181], [32.113248, 32.113248],
    [31.714181, 32.448105], [31.26303, 32.708577], [30.260472, 32.977212],
    [29.739528, 32.977212], [29.226498, 32.886751], [28.73697, 32.708577],
    [28.285819, 32.448105], [27.886752, 32.113248], [27.551895, 31.714181],
    [27.291423, 31.26303], [27.113249, 30.773502], [27.022788, 30.260472],
]
TBM_CROWN = [
    [32.977212, 30.260472], [32.708577, 31.26303], [27.551895, 31.714181],
    [28.73697, 32.708577], [30.773502, 32.886751], [29.226498, 32.886751],
    [32.886751, 30.773502], [31.26303, 32.708577], [32.448105, 31.714181],
    [32.113248, 32.113248], [31.714181, 32.448105], [30.260472, 32.977212],
    [29.739528, 32.977212], [28.285819, 32.448105], [27.886752, 32.113248],
    [27.291423, 31.26303], [27.113249, 30.773502], [27.022788, 30.260472],
]
TBM_CIRCLE_LINING = [
    [59.962019, 30.43412], [59.080175, 32.856969], [57.856969, 34.080175],
    [59.811251, 31.289171], [58.52208, 26.47792], [59.514295, 32.10505],
    [58.52208, 33.52208], [57.10505, 34.514295], [56.289171, 34.811251],
    [55.43412, 34.962019], [54.56588, 34.962019], [53.710829, 34.811251],
    [52.89495, 34.514295], [52.143031, 34.080175], [51.47792, 33.52208],
    [50.919825, 32.856969], [50.485705, 32.10505], [52.89495, 25.485705],
    [59.080175, 27.143031], [50.188749, 31.289171], [50.037981, 30.43412],
    [50.037981, 29.56588], [50.188749, 28.710829], [50.485705, 27.89495],
    [50.919825, 27.143031], [51.47792, 26.47792], [52.143031, 25.919825],
    [53.710829, 25.188749], [54.56588, 25.037981], [55.43412, 25.037981],
    [56.289171, 25.188749], [57.10505, 25.485705], [57.856969, 25.919825],
    [59.514295, 27.89495], [59.811251, 28.710829], [59.962019, 29.56588],
]


def add_domain(model, *, excavation_order=False):
    edges = DOMAIN[-1:] + DOMAIN[:-1] if excavation_order else DOMAIN
    for start, end in edges:
        model.add_line(start, end)


def assign_soil(model, point, clay):
    model.set_solid(model.select(point, types="face"), clay)


def cut_existing_opening(model, lower_face_pick):
    model.add_circle([30.0, 30.0], 3.0, 36)
    model.add_line([27.0, 30.0], [33.0, 30.0])
    model.delete_shapes(model.select(lower_face_pick, types="face"))
    model.delete_shapes(model.select([30.0, 30.0], types="edge"))


def add_lower_lining(model, lining, edge_picks):
    model.add_line([27.0, 30.0], [27.0, 27.0])
    model.add_line([33.0, 27.0], [33.0, 30.0])
    model.add_line([27.0, 27.0], [33.0, 27.0])
    for picks in edge_picks:
        plate = model.set_plate(model.select(picks, types="edge"), lining)
        plate.interface_plus.material = CLAY


def configure_analysis(model, lining_edges=None):
    for point, support_type in (
        ([45.0, 0.0], "full"), ([0.0, 30.0], "normal"), ([90.0, 30.0], "normal"),
    ):
        model.set_support(shapes=model.select(point, types="edge"), type=support_type)

    if lining_edges is not None:
        for picks in lining_edges:
            model.set_mesh_size(shapes=model.select(picks, types="edge"), mesh_size=0.7)
        model.reset_displacements = False
        model.time_scope = "long_term"

    model.design_approach = "Unity"
    model.effective_stress_type = "terzaghi"
    model.element_type = "mixed"
    model.analysis_type = "initial_stress" if lining_edges is None else "deformation"
    if lining_edges is not None:
        model.deformation_analysis_type = "elastoplastic"
    model.mesh_option = "coarse"
    model.no_of_elements = 1000
    if lining_edges is not None:
        model.mesh_adaptivity = False


def require_material(project, name):
    message = (
        f"Could not load material {name!r}. The export contains no material parameters. "
        "Use the exact original material in GX or prepare a material-bearing blank template."
    )
    try:
        material = project.get_material(name)
    except Exception as exc:
        raise RuntimeError(message) from exc
    if material is None:
        raise RuntimeError(message)
    return material


def set_run_flags(project, model_names, flag):
    for name in model_names:
        project.get_model(name).set_run_flag(flag)


def replay(project):
    """Use a fresh project, or a disposable blank project with the original materials."""
    clay = require_material(project, CLAY)
    lining = require_material(project, LINING)
    project.get_model("Model A").delete()

    initial = project.create_model(name=INITIAL, model_type="plane_strain")
    add_domain(initial)
    assign_soil(initial, [30.0, 20.0], clay)
    configure_analysis(initial)

    excavation = project.create_model(name=EXCAVATION, model_type="plane_strain")
    cut_existing_opening(excavation, [27.194282, 29.15798])
    add_domain(excavation, excavation_order=True)
    assign_soil(excavation, [9.0, 30.0], clay)
    add_lower_lining(excavation, lining, LOWER_EXCAVATION_EDGES)
    configure_analysis(excavation, LOWER_EXCAVATION_EDGES)

    tbm = project.create_model(name=TBM_ORIGINAL, model_type="plane_strain")
    add_domain(tbm)
    assign_soil(tbm, [30.0, 20.0], clay)
    cut_existing_opening(tbm, [30.515668, 27.0755])
    add_lower_lining(tbm, lining, LOWER_TBM_EDGES)
    tbm.add_circle([55.0, 30.0], 5.0, 36)
    tbm.add_line([50.0, 30.0], [60.0, 30.0])
    tbm.delete_shapes(tbm.select([[51.651978, 26.44655], [50.248611, 31.122747]], types="face"))
    configure_analysis(tbm, LOWER_TBM_EDGES)

    # Preserve all five analyses and the surrounding edits from the export.
    set_run_flags(project, (INITIAL, EXCAVATION, TBM_ORIGINAL), "run")
    project.run_analysis()

    excavation = project.get_model(EXCAVATION)
    excavation.set_plate(excavation.select(EXCAVATION_CROWN, types="edge"), lining)
    tbm = project.get_model(TBM_ORIGINAL)
    tbm.set_plate(tbm.select(TBM_CROWN, types="edge"), lining)
    tbm.set_plate(tbm.select(TBM_CIRCLE_LINING, types="edge"), lining)
    tbm.name = TBM_INTERMEDIATE
    project.run_analysis()

    zone2 = tbm.clone("Model A")
    zone2.name = ZONE2
    tbm = project.get_model(TBM_INTERMEDIATE)
    tbm.name = TBM
    project.get_model(EXCAVATION).from_model = INITIAL
    project.get_model(TBM).from_model = EXCAVATION
    zone2 = project.get_model(ZONE2)
    zone2.from_model = EXCAVATION
    project.run_analysis()

    zone2.seismic_accelerations = "Yes"
    zone2.seismic_ky = 0.0
    zone2.seismic_kx = 0.1
    project.run_analysis()

    set_run_flags(project, FINAL_MODELS, "none")
    set_run_flags(project, FINAL_MODELS, "run")
    project.get_model(EXCAVATION)
    project.run_analysis()


CHECK_FIELDS = (
    "u_solid_norm_max", "u_solid_x_min", "u_solid_x_max", "u_solid_y_min", "u_solid_y_max",
    "du_solid_norm_max", "sx_effective_min", "sx_effective_max", "sy_effective_min",
    "sy_effective_max", "moment_plate2d_min", "moment_plate2d_max",
    "normal_force_plate2d_min", "normal_force_plate2d_max",
)


def export_checks(project, path):
    rows = []
    for name in FINAL_MODELS:
        try:
            output = project.get_model(name).output
            solid_elements = len(output.solid)
            if not solid_elements:
                raise ValueError("No solid elements in the result mesh")
            critical = output.critical_results
            values = [getattr(critical, field, None) for field in CHECK_FIELDS]
            if all(value is None for value in values):
                raise ValueError("No requested result fields available")
        except Exception as exc:
            raise RuntimeError(f"Could not read completed output for {name!r}: {exc}") from exc
        rows.append([name, solid_elements, len(output.plate), *values])

    # Exclusive creation protects the original comparison file from overwrites.
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("model", "solid_elements", "plate_elements", *CHECK_FIELDS))
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--reference", action="store_true", help="Export the active solved GX project")
    modes.add_argument("--template", action="store_true", help="Build in the active disposable blank GX project")
    parser.add_argument("--report", type=Path, help="Write stage checks to a new CSV file")
    args = parser.parse_args()
    if args.reference and args.report is None:
        parser.error("--reference requires --report")
    if args.report is not None and args.report.exists():
        parser.error(f"The report already exists: {args.report}")

    from OptumGX import GX

    gx = GX()
    if args.reference or args.template:
        project = gx.get_current_project()
    else:
        project = gx.create_project(name="initial_soft_clay_TBM_10m_2p5D_zoneII_replay.gxx")

    if args.template and [item.name for item in project.get_models_and_stages()] != ["Model A"]:
        parser.error("The active template must contain only the disposable blank Model A.")
    if not args.reference:
        replay(project)
    if args.report is not None:
        export_checks(project, args.report)
        print(f"Wrote {args.report}", file=sys.stderr)


if __name__ == "__main__":
    main()
