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


# ---------------------------------------------------------------------------
# POST-PROCESSING ONLY: original FE models and materials are left untouched.
# ---------------------------------------------------------------------------
import csv
import re
from itertools import combinations
from math import hypot, isfinite, fsum

MONITORING_POINTS = {
    "Crown": (30.0, 33.0),
    "Right Springline": (33.0, 30.0),
    "Left Springline": (27.0, 30.0),
    "Invert": (30.0, 27.0),
    "Left Knee": (27.0, 27.0),
    "Right Knee": (33.0, 27.0),
}
RESULT_TOLERANCE = 1e-5  # m
RESULT_SOURCES = (
    ("Solid", "solid_resultpoint", "solid"),
    ("Plate", "plate_resultpoint", "plate"),
    ("Interface", "interface_resultpoint", "interface"),
)


def result_fields(container, prefix="", seen=None):
    """Read GX result paths dynamically, preserving their actual units."""
    if container is None:
        return
    if seen is None:
        seen = set()
    if id(container) in seen:
        return
    seen.add(id(container))
    try:
        # GX documents repr() as a way to discover dynamic result attributes.
        names = set(dir(container))
        names.update(re.findall(r"\b[A-Za-z_][A-Za-z_0-9]*\b", repr(container)))
        for name in sorted(n for n in names if not n.startswith("_")):
            try:
                child = getattr(container, name)
            except (AttributeError, KeyError, TypeError):
                continue
            path = f"{prefix}.{name}" if prefix else name
            if hasattr(child, "unit") and hasattr(child, "value"):
                raw = child.value
                if raw is None:
                    continue
                try:
                    values = list(raw)
                except TypeError:
                    values = [raw]
                yield f"{path} [{child.unit}]", values
            elif type(child).__name__ == "PropertyContainer":
                yield from result_fields(child, path, seen)
    finally:
        seen.remove(id(container))


def barycentric(a, b, c, p):
    """Barycentric coordinates and twice the signed area of a triangle."""
    den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(den) < 1e-12:
        return None
    l1 = ((b[1] - c[1]) * (p[0] - c[0]) + (c[0] - b[0]) * (p[1] - c[1])) / den
    l2 = ((c[1] - a[1]) * (p[0] - c[0]) + (a[0] - c[0]) * (p[1] - c[1])) / den
    return (l1, l2, 1.0 - l1 - l2), den


def sampling_weights(coords, point, kind, geometry_interpolation=True):
    """Yield (method, weights) at an exact node or within a supported element.

    No nearest-node substitution. Non-nodal fields and unsupported elements
    are not interpolated. For triangles, infer corner/mid-edge ordering from
    the coordinates so the result is independent of GX's node ordering.
    """
    tol = RESULT_TOLERANCE
    n = len(coords)
    if not n:
        return
    px, py = point
    if not (min(x for x, _ in coords) - tol <= px <= max(x for x, _ in coords) + tol
            and min(y for _, y in coords) - tol <= py <= max(y for _, y in coords) + tol):
        return
    exact = [i for i, (x, y) in enumerate(coords) if hypot(x - px, y - py) <= tol]
    if exact:
        for i in exact:
            yield "Exact node", {i: 1.0}
        return
    if not geometry_interpolation:
        return

    if kind == "Solid" and n in (3, 6):
        # Straight-sided linear or quadratic triangular FE.
        corners = max(combinations(range(n), 3), key=lambda ijk: abs(
            (coords[ijk[1]][0] - coords[ijk[0]][0]) *
            (coords[ijk[2]][1] - coords[ijk[0]][1]) -
            (coords[ijk[1]][1] - coords[ijk[0]][1]) *
            (coords[ijk[2]][0] - coords[ijk[0]][0])))
        a, b, c = (coords[i] for i in corners)
        bary = barycentric(a, b, c, point)
        if bary is None:
            return
        L, den = bary
        longest = max(hypot(a[0]-b[0], a[1]-b[1]), hypot(b[0]-c[0], b[1]-c[1]),
                      hypot(c[0]-a[0], c[1]-a[1]))
        eps = tol * longest / abs(den)
        if min(L) < -eps or max(L) > 1.0 + eps:
            return
        # Project tiny edge round-off onto the triangle, then normalize.
        L = [min(1.0, max(0.0, v)) for v in L]
        L = [v / sum(L) for v in L]
        if n == 3:
            yield "Linear triangular interpolation", dict(zip(corners, L))
            return
        weights = {i: l * (2.0*l - 1.0) for i, l in zip(corners, L)}
        remaining = set(range(n)) - set(corners)
        for j, k in ((0, 1), (1, 2), (2, 0)):
            u, v = coords[corners[j]], coords[corners[k]]
            mid = ((u[0]+v[0])/2, (u[1]+v[1])/2)
            matches = [i for i in remaining
                       if hypot(coords[i][0]-mid[0], coords[i][1]-mid[1]) <= tol]
            if len(matches) != 1:
                return
            i = matches[0]
            remaining.remove(i)
            weights[i] = 4.0 * L[j] * L[k]
        yield "Quadratic triangular interpolation", weights
        return

    if kind == "Plate" and n in (2, 3):
        # Linear or quadratic straight plate edge, only when the point lies
        # on the segment. Do not interpolate across an interface or a void.
        i, j = max(combinations(range(n), 2), key=lambda pair:
                   hypot(coords[pair[0]][0]-coords[pair[1]][0],
                         coords[pair[0]][1]-coords[pair[1]][1]))
        a, b = coords[i], coords[j]
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = hypot(dx, dy)
        if length <= tol:
            return
        t = ((px-a[0])*dx + (py-a[1])*dy) / length**2
        if t < -tol/length or t > 1.0 + tol/length:
            return
        if hypot(px-a[0]-t*dx, py-a[1]-t*dy) > tol:
            return
        t = min(1.0, max(0.0, t))
        if n == 2:
            yield "Linear plate interpolation", {i: 1-t, j: t}
        else:
            k = next(iter(set(range(n)) - {i, j}))
            if hypot(coords[k][0]-(a[0]+b[0])/2, coords[k][1]-(a[1]+b[1])/2) <= tol:
                yield "Quadratic plate interpolation", {
                    i: (1-t)*(1-2*t), j: t*(2*t-1), k: 4*t*(1-t)
                }


def sampled_fields(fields, coords, weights):
    """Sample only field arrays with a verified one-to-one node count."""
    result = {}
    n = len(coords)
    for name, vals in fields:
        if len(vals) != n:
            # A single-point result mesh may provide multiple samples. Keep
            # all of them distinctly labelled, but do not extrapolate them.
            if n == 1:
                for i, value in enumerate(vals):
                    try:
                        number = float(value)
                        if isfinite(number):
                            result[f"{name} (sample {i+1})"] = number
                    except (TypeError, ValueError):
                        pass
            continue
        try:
            terms = [weight * float(vals[i]) for i, weight in weights.items()
                     if abs(weight) > 1e-14]
            if terms and all(isfinite(v) for v in terms):
                result[name] = fsum(terms)
        except (TypeError, ValueError):
            continue
    return result


def collect_samples(out, kind, result_group, mesh_group):
    """Prefer registered result points; otherwise read the existing FE mesh."""
    by_point = {name: [] for name in MONITORING_POINTS}
    errors = []
    for group_name in (result_group, mesh_group):
        targets = {name: point for name, point in MONITORING_POINTS.items()
                   if group_name == result_group or not by_point[name]}
        if not targets:
            break
        try:
            group = getattr(out, group_name, None)
            if group is None:
                continue
            count = len(group)
        except Exception as exc:
            errors.append(f"{group_name}: {exc}")
            continue
        for index in range(count):
            try:
                element = group[index]
                if element is None:
                    continue
                topology = element.topology
                coords = list(zip(topology.X, topology.Y))
                matches = []
                for name, point in targets.items():
                    for method, weights in sampling_weights(
                        coords, point, kind,
                        geometry_interpolation=(group_name == mesh_group)
                    ):
                        matches.append((name, method, weights))
                if not matches:
                    continue
                fields = list(result_fields(element.results))
                general = element.general
                material = getattr(general, "material_name", "")
                shape_id = getattr(general, "shape_id", "")
                for name, method, weights in matches:
                    values = sampled_fields(fields, coords, weights)
                    if values:
                        by_point[name].append({
                            "Source": kind,
                            "Sampling_Method": "Recorded result point" if group_name == result_group else method,
                            "Element_Index": index,
                            "Shape_ID": shape_id,
                            "Material": material,
                            "Values": values,
                        })
            except Exception as exc:
                errors.append(f"{group_name}[{index}]: {exc}")
    return by_point, errors


def field_sort_key(name):
    """Put displacements, stresses, strains and forces first in the CSV."""
    lower = name.lower()
    priorities = ("displacement", "stress", "strain", "force", "moment",
                  "pressure", "state", "plastic")
    return (next((i for i, word in enumerate(priorities) if word in lower), len(priorities)), name)


def write_wide_csv(path, metadata, rows):
    fields = sorted({key for row in rows for key in row if key not in metadata},
                    key=field_sort_key)
    with Path(path).open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=metadata + fields)
        writer.writeheader()
        writer.writerows(rows)


def export_horseshoe_results(models, output):
    """Write one wide summary row per stage/point and all individual samples."""
    output = Path(output)
    summary_path = output.with_name(output.stem + "_horseshoe_results.csv")
    samples_path = output.with_name(output.stem + "_horseshoe_samples.csv")
    base_columns = ["Stage", "Spacing_D", "Zone", "Kx", "Ky", "Point", "X_m", "Y_m"]
    summary_columns = base_columns + [
        "Solid_Samples", "Plate_Samples", "Interface_Samples", "Sampling_Method", "Status"
    ]
    sample_columns = base_columns + [
        "Source", "Sampling_Method", "Element_Index", "Shape_ID", "Material"
    ]
    summary_rows, sample_rows = [], []
    for model in models:
        stage = model.name
        print(f"Exporting final-step values: {stage}")
        match = re.search(r"([\d.]+)D(?: Zone (II|III|IV|V))?$", stage)
        spacing, zone = match.groups() if match else ("", None)
        metadata = {
            "Stage": stage, "Spacing_D": spacing, "Zone": zone or "",
            "Kx": ZONE_FACTORS.get(zone, 0.0), "Ky": SEISMIC_KY,
        }
        errors = []
        collected = {kind: {name: [] for name in MONITORING_POINTS}
                     for kind, _, _ in RESULT_SOURCES}
        try:
            out = model.output  # GX returns the final calculation step.
            for kind, result_group, mesh_group in RESULT_SOURCES:
                collected[kind], notices = collect_samples(out, kind, result_group, mesh_group)
                errors.extend(notices)
        except Exception as exc:
            errors.append(str(exc))
        for name, (x, y) in MONITORING_POINTS.items():
            base = dict(metadata, Point=name, X_m=x, Y_m=y)
            samples = {kind: collected[kind][name] for kind, _, _ in RESULT_SOURCES}
            summary = dict(base, Solid_Samples=len(samples["Solid"]),
                           Plate_Samples=len(samples["Plate"]),
                           Interface_Samples=len(samples["Interface"]))
            methods = sorted({s["Sampling_Method"] for group in samples.values() for s in group})
            summary["Sampling_Method"] = "; ".join(methods)
            summary["Status"] = ("OK" if samples["Solid"] else "No usable solid result at coordinate")
            if errors:
                summary["Status"] += " | Extraction warnings: " + str(len(errors))
            for kind, group in samples.items():
                for sample_index, sample in enumerate(group, 1):
                    values = sample["Values"]
                    sample_rows.append(dict(base, **{k: v for k, v in sample.items()
                                                    if k != "Values"}, **values))
                    # Preserve plate/interface sides in separate columns.
                    if kind != "Solid":
                        for field, value in values.items():
                            summary[f"{kind}_{sample_index}.{field}"] = value
                if kind == "Solid":
                    # Numerical point summary: average all adjoining solid
                    # element values for each field; raw samples are retained
                    # in the companion CSV for verification.
                    field_values = {}
                    for sample in group:
                        for field, value in sample["Values"].items():
                            field_values.setdefault(field, []).append(value)
                    for field, values in field_values.items():
                        summary[f"Solid.{field}"] = fsum(values) / len(values)
            summary_rows.append(summary)
        if errors:
            print(f"WARNING: {stage}: " + " | ".join(errors[:5]))
    write_wide_csv(summary_path, summary_columns, summary_rows)
    write_wide_csv(samples_path, sample_columns, sample_rows)
    missing = sum(not row["Solid_Samples"] for row in summary_rows)
    print(f"Results CSV: {summary_path} ({len(summary_rows)} stage-point rows)")
    print(f"Individual samples CSV: {samples_path} ({len(sample_rows)} rows)")
    print(f"Stage-point rows without solid values: {missing}")
    if not sample_rows:
        print("WARNING: no usable point results were found. The solver may not expose nodal fields.")
    return summary_path, samples_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-only", action="store_true",
                        help="Create and save all stages without running FE analysis.")
    parser.add_argument("--baseline-only", action="store_true",
                        help="Build only the original four-stage 2.5D Zone II case.")
    parser.add_argument("--output", type=Path,
                        help="Output .gxx file (must not already exist).")
    parser.add_argument("--export-only", action="store_true",
                        help="Export the six point values from an existing solved .gxx file.")
    args = parser.parse_args()

    check_geometry_parameters()
    filename = ("twin_tunnel_soft_clay_D10_2p5D_zoneII.gxx" if args.baseline_only
                else "twin_tunnel_soft_clay_D10_all_spacings_zones.gxx")
    output = (args.output or Path(__file__).resolve().parent / filename).resolve()
    if output.suffix.lower() != ".gxx":
        parser.error("--output must end in .gxx")
    if args.export_only:
        if args.build_only:
            parser.error("--export-only and --build-only cannot be combined.")
        if not output.is_file():
            parser.error(f"Solved project not found: {output}")
        from OptumGX import GX
        gx = GX()
        gx.open_project(file_path=str(output))
        project = gx.get_current_project()
        export_horseshoe_results(project.get_models_and_stages(), output)
        return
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
        export_horseshoe_results(models, output)


if __name__ == "__main__":
    main()
