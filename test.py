"""Twin Tunnel Journal | OPTUM GX parametric pseudo-static analysis.

Current study: soft ground, D = 10 m, spacing = 1.0D / 1.5D / 2.0D / 2.5D,
seismic zones II / III / IV / V. All cases use a common 90 m x 60 m domain.

Run using Optum GX's configured Python interpreter (OptumGX package).
    python twin_tunnel_seismic_stages.py --build-only
    python twin_tunnel_seismic_stages.py --output twin_tunnel_solved.gxx
    python twin_tunnel_seismic_stages.py --baseline-only --build-only
    python twin_tunnel_seismic_stages.py --export-only --output twin_tunnel_solved.gxx

The first command creates the full project without solving; inspect it in GX.
Run the inspected project directly in GX, or use the second command to build
and solve all 22 linked models in a separate file.
Use --output PATH to choose a different .gxx output file.
A pre-existing output file is deliberately not overwritten.
After solving, the script exports all available result-point fields and a
coverage report into CSV files next to the project. --export-only reads a
previously solved project (with these same result points) without solving again.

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
import csv
import re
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
    [HX - HORSESHOE_RADIUS / 2, INVERT_Y],
    [HX + HORSESHOE_RADIUS / 2, INVERT_Y],
]
SOIL_FACE_POINT = [9.0, 30.0]

HORSESHOE_POINTS = {
    "Crown": [HX, HY + HORSESHOE_RADIUS],
    "Right Springline": [HX + HORSESHOE_RADIUS, HY],
    "Left Springline": [HX - HORSESHOE_RADIUS, HY],
    "Invert": [HX, INVERT_Y],
    "Left Knee": [HX - HORSESHOE_RADIUS, INVERT_Y],
    "Right Knee": [HX + HORSESHOE_RADIUS, INVERT_Y],
}
RESULT_GROUPS = (
    "solid_resultpoint",
    "plate_resultpoint",
    "interface_resultpoint",
    "control_resultpoint",
)
POINT_TOLERANCE = 1e-4  # m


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

    # Preserve the straight segments' direction. Split the invert at its
    # midpoint BEFORE assigning the lining, interfaces and mesh sizes.
    model.add_line([27.0, 30.0], [27.0, 27.0])
    model.add_line([33.0, 27.0], [33.0, 30.0])
    model.add_line([27.0, 27.0], [HX, INVERT_Y])
    model.add_line([HX, INVERT_Y], [33.0, 27.0])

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


def add_horseshoe_result_points(model, initial=False):
    """Register only the six requested monitoring coordinates."""
    for name, point in HORSESHOE_POINTS.items():
        # The initial domain has no opening or boundary vertices yet.
        # All six vertices already exist in the excavated horseshoe.
        if initial:
            model.add_vertex(point)
        model.set_result_point(model.select(point, types="vertex"))
        print(f"{model.name}: result point {name} at {point}")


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
    add_horseshoe_result_points(initial, initial=True)
    initial_settings(initial)
    models.append(initial)

    # 02: COMMON HORSESHOE EXCAVATION
    # Fresh model with the same domain, then the horseshoe excavation.
    horse = project.create_model(
        name=EXCAVATION_NAME, model_type="plane_strain"
    )
    build_domain(horse, soil)
    excavate_horseshoe(horse, lining)
    add_horseshoe_result_points(horse)
    deformation_settings(horse, INITIAL_NAME)
    models.append(horse)

    spacings = (2.5,) if baseline_only else SPACINGS
    zones = {"II": ZONE_FACTORS["II"]} if baseline_only else ZONE_FACTORS

    # Each static branch has Excavation as its parent, not another spacing.
    # Clone preserves exactly the same horseshoe, interfaces, soil, and
    # boundary conditions and six result points instead of redrawing them.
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


# ---------------------------------------------------------------------------
# CSV EXPORT -- only the six monitored coordinates, all result-point fields
# ---------------------------------------------------------------------------
def field_names(container):
    """GX exposes dynamic result names through repr(); also check dir()."""
    names = set(dir(container))
    # Some API versions expose dynamic fields only through __getattr__.
    names.update(re.findall(r"\b[A-Za-z_][A-Za-z_0-9]*\b", repr(container)))
    return sorted(name for name in names if not name.startswith("_"))


def flatten_results(container, prefix="", active=None):
    """Yield complete result-field paths, units and raw arrays of values."""
    if container is None:
        return
    if active is None:
        active = set()
    if id(container) in active:
        return
    if hasattr(container, "unit") and hasattr(container, "value"):
        yield prefix, str(container.unit), container.value
        return
    active.add(id(container))
    try:
        for name in field_names(container):
            try:
                child = getattr(container, name)
            except (AttributeError, KeyError, TypeError):
                continue
            path = f"{prefix}.{name}" if prefix else name
            if hasattr(child, "unit") and hasattr(child, "value"):
                yield path, str(child.unit), child.value
            elif type(child).__name__ == "PropertyContainer":
                yield from flatten_results(child, path, active)
    finally:
        active.remove(id(container))


def matching_points(topology):
    """Return exact monitored-coordinate matches, including node indices."""
    coords = list(zip(topology.X, topology.Y))
    matches = []
    for index, (x, y) in enumerate(coords):
        for name, (px, py) in HORSESHOE_POINTS.items():
            if abs(x - px) <= POINT_TOLERANCE and abs(y - py) <= POINT_TOLERANCE:
                matches.append((index, name, px, py))
    return coords, matches


def stage_metadata(name):
    """Spacing and seismic factors from the generated model names."""
    match = re.fullmatch(r"TBM [\d.]+m ([\d.]+)D(?: Zone (II|III|IV|V))?", name)
    if match:
        spacing, zone = match.groups()
        return (
            "Seismic" if zone else "Static TBM",
            float(spacing),
            float(spacing) * TBM_DIAMETER,
            zone or "",
            ZONE_FACTORS[zone] if zone else 0.0,
            SEISMIC_KY,
        )
    stage_type = "Initial stress" if name == INITIAL_NAME else "Horseshoe excavation"
    return stage_type, "", "", "", 0.0, 0.0


def as_values(values):
    """ElementResult.value is normally an array of floats."""
    if values is None:
        return []
    try:
        return list(values)
    except TypeError:
        return [values]


def values_at_points(coords, matches, values):
    """Yield only values attributable to monitored coordinates."""
    if len(coords) == 1:
        for node, name, x, y in matches:
            for index, value in enumerate(values):
                yield node, name, x, y, index, value
    elif len(values) == len(coords):
        for node, name, x, y in matches:
            yield node, name, x, y, node, values[node]
    elif len(matches) == len(coords) and len({m[1] for m in matches}) == 1:
        # Several coincident topology nodes at the same result point:
        # all values belong to that location, even if individual node IDs
        # cannot be resolved. Keep the original value-array indices.
        _, name, x, y = matches[0]
        for index, value in enumerate(values):
            yield "", name, x, y, index, value
    else:
        raise ValueError("value array cannot be matched to coordinates")


def export_horseshoe_csv(models, project_path):
    """Export available result-point groups and all available calculation steps."""
    project_path = Path(project_path)
    output_file = project_path.with_name(project_path.stem + "_horseshoe_results.csv")
    coverage_file = project_path.with_name(project_path.stem + "_horseshoe_coverage.csv")
    metadata_columns = [
        "Model", "Stage_Type", "Spacing_D", "Spacing_m", "Zone", "Kx", "Ky",
        "Step", "Final_Step", "Point", "X_m", "Y_m",
    ]
    result_columns = metadata_columns + [
        "Result_Group", "Result_Point_Index", "GX_Point_Name", "Shape_ID",
        "Mesh_ID", "Element_Index", "Node_Index", "Field", "Unit",
        "Value_Index", "Value",
    ]
    rows_written = 0
    incomplete = 0

    with output_file.open("w", newline="", encoding="utf-8") as data, \
            coverage_file.open("w", newline="", encoding="utf-8") as report:
        writer = csv.writer(data)
        coverage = csv.writer(report)
        writer.writerow(result_columns)
        coverage.writerow(metadata_columns + list(RESULT_GROUPS) + ["Status", "Notes"])

        for model in models:
            print(f"Exporting {model.name}")
            meta = [model.name, *stage_metadata(model.name)]
            try:
                out = model.output
                steps = list(getattr(out, "step", None) or [out])
            except Exception as exc:
                # Keep already exported results and explicitly report the failed model.
                print(f"WARNING: {model.name}: {exc}")
                for name, (x, y) in HORSESHOE_POINTS.items():
                    coverage.writerow(meta + ["", "", name, x, y] +
                                      [0] * len(RESULT_GROUPS) +
                                      ["NO_OUTPUT", str(exc)])
                    incomplete += 1
                continue

            for step_number, step in enumerate(steps, 1):
                step_meta = meta + [step_number, step_number == len(steps)]
                counts = {name: dict.fromkeys(RESULT_GROUPS, 0)
                          for name in HORSESHOE_POINTS}
                notes = []

                for group_name in RESULT_GROUPS:
                    try:
                        group = getattr(step, group_name, None)
                        if group is None:
                            continue
                        group_size = len(group)
                    except Exception as exc:
                        notes.append(f"{group_name}: {exc}")
                        continue
                    for element_index in range(group_size):
                        try:
                            element = group[element_index]
                            if element is None:
                                continue
                            topology = element.topology
                            coords, matches = matching_points(topology)
                            if not matches:
                                continue
                            general = element.general
                            found_field = False
                            for field, unit, raw in flatten_results(element.results):
                                found_field = True
                                values = as_values(raw)
                                if not values:
                                    notes.append(f"{group_name}[{element_index}].{field}: empty field")
                                    continue
                                try:
                                    matched = list(values_at_points(coords, matches, values))
                                except ValueError as exc:
                                    notes.append(f"{group_name}[{element_index}].{field}: {exc}")
                                    continue
                                for node, name, x, y, value_index, value in matched:
                                    writer.writerow(step_meta + [name, x, y, group_name,
                                        getattr(general, "result_point_index", ""),
                                        getattr(general, "result_point_name", ""),
                                        getattr(general, "shape_id", ""),
                                        getattr(topology, "mesh_id", ""),
                                        element_index, node, field, unit, value_index, value])
                                    rows_written += 1
                                    counts[name][group_name] += 1
                            if not found_field:
                                notes.append(f"{group_name}[{element_index}]: no readable fields")
                        except Exception as exc:
                            notes.append(f"{group_name}[{element_index}]: {exc}")

                # One coverage row per point and step, including missing results.
                # Keep warnings explicit; missing values are never replaced by zero.
                for name, (x, y) in HORSESHOE_POINTS.items():
                    point_counts = counts[name]
                    required = ["solid_resultpoint"]
                    if model.name != INITIAL_NAME:
                        required.append("plate_resultpoint")
                    missing = [group for group in required if not point_counts[group]]
                    status = "OK" if not missing and not notes else "CHECK"
                    if status != "OK":
                        incomplete += 1
                        print(f"WARNING: {model.name}, step {step_number}, {name}: "
                              f"missing {missing}; {len(notes)} extraction notices")
                    point_notes = (["Missing: " + ", ".join(missing)] if missing else [])
                    point_notes += list(dict.fromkeys(notes))
                    coverage.writerow(step_meta + [name, x, y] +
                                      [point_counts[g] for g in RESULT_GROUPS] +
                                      [status, " | ".join(point_notes)])

    print(f"Results CSV: {output_file} ({rows_written} value rows)")
    print(f"Coverage CSV: {coverage_file} ({incomplete} point/step checks)")
    if rows_written == 0:
        raise RuntimeError("No result-point values exported. See the coverage CSV.")
    return output_file, coverage_file


def check_geometry_parameters():
    """Standalone numerical consistency checks (no installed GX required)."""
    arch = horseshoe_arch_vertices()
    assert len(arch) == 19
    assert arch[0] == [33.0, 30.0] and arch[-1] == [27.0, 30.0]
    assert arch[9] == [30.0, 33.0]
    assert len(HORSESHOE_POINTS) == 6
    assert len({tuple(p) for p in HORSESHOE_POINTS.values()}) == 6
    assert HORSESHOE_POINTS["Invert"] == [30.0, 27.0]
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
    parser.add_argument("--export-only", action="store_true",
                        help="Read an existing solved project and export point CSVs.")
    parser.add_argument("--output", type=Path,
                        help="Project .gxx file (new, or existing with --export-only).")
    args = parser.parse_args()

    check_geometry_parameters()
    filename = ("twin_tunnel_soft_clay_D10_2p5D_zoneII.gxx" if args.baseline_only
                else "twin_tunnel_soft_clay_D10_all_spacings_zones.gxx")
    output = (args.output or Path(__file__).resolve().parent / filename).resolve()
    if output.suffix.lower() != ".gxx":
        parser.error("--output must end in .gxx")
    if args.export_only and args.build_only:
        parser.error("--export-only and --build-only cannot be combined.")
    if args.export_only and not output.is_file():
        parser.error(f"Solved project not found: {output}")
    if not args.export_only and output.exists():
        parser.error(f"Output already exists: {output}. Choose another --output.")
    if not output.parent.is_dir():
        parser.error(f"Output directory does not exist: {output.parent}")

    # Imported here so the pure-Python geometry checks can be run separately.
    from OptumGX import GX

    gx = GX()
    if args.export_only:
        gx.open_project(file_path=str(output))
        project = gx.get_current_project()
        export_horseshoe_csv(project.get_models_and_stages(), output)
        return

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
        export_horseshoe_csv(models, output)


if __name__ == "__main__":
    main()
