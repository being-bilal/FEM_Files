"""Read existing OPTUM GX results at six horseshoe tunnel points.

Run in the Python environment that has OptumGX installed and is connected to GX:
    python export_results.py "C:\\path\\to\\solved_project.gxx"

Alternatively, open the solved GXX in GX and run this script without arguments,
or set PROJECT_FILE below to its full path. No analysis or project save is performed.
"""

import argparse
import csv
import re
from pathlib import Path
from itertools import combinations
from math import hypot, isfinite, fsum
from datetime import datetime

# Optional settings for running directly from the Optum script editor.
PROJECT_FILE = r""  # e.g. r"C:\Research\twin_tunnel_solved.gxx"
OUTPUT_DIR = r""    # blank = alongside the GXX, or the script when already open

MONITORING_POINTS = {
    "Invert": (30.0, 27.0),
    "Right Springer": (33.0, 30.0),
    "Left Springer": (27.0, 30.0),
    "Crown": (30.0, 33.0),
    "Left Knee": (27.0, 27.0),
    "Right Knee": (33.0, 27.0),
}
TOLERANCE = 1e-5  # metres; never substitute the nearest off-point node
SOURCES = (
    ("Solid", "solid_resultpoint", "solid"),
    ("Plate", "plate_resultpoint", "plate"),
    ("Interface", "interface_resultpoint", "interface"),
)


def read_property(obj, name, default=""):
    """Optional metadata is left blank when the installed GX cannot supply it."""
    try:
        value = getattr(obj, name)
        return default if value is None else value
    except Exception:
        return default


def result_fields(container, prefix="", ancestors=()):
    """Discover actual result fields and units supplied by the solved project."""
    if container is None or id(container) in ancestors:
        return
    # GX documents repr() as a way to discover available result properties.
    names = set(dir(container))
    names.update(re.findall(r"\b[A-Za-z_][A-Za-z_0-9]*\b", repr(container)))
    for name in sorted(n for n in names if not n.startswith("_")):
        try:
            child = getattr(container, name)
        except Exception:
            continue
        path = f"{prefix}.{name}" if prefix else name
        if type(child).__name__ == "PropertyContainer":
            yield from result_fields(child, path, ancestors + (id(container),))
            continue
        try:
            values, unit = child.value, child.unit
            if values is None:
                continue
            try:
                values = list(values)
            except TypeError:
                values = [values]
            yield f"{path} [{unit}]", values
        except (AttributeError, TypeError, KeyError):
            continue


def barycentric(a, b, c, p):
    den = (b[1] - c[1])*(a[0] - c[0]) + (c[0] - b[0])*(a[1] - c[1])
    if abs(den) < 1e-12:
        return None
    l1 = ((b[1] - c[1])*(p[0] - c[0]) + (c[0] - b[0])*(p[1] - c[1])) / den
    l2 = ((c[1] - a[1])*(p[0] - c[0]) + (a[0] - c[0])*(p[1] - c[1])) / den
    return (l1, l2, 1 - l1 - l2), den


def matching_samples(coords, point, kind, interpolate):
    """Exact coordinates first, otherwise supported straight-sided FE interpolation."""
    if not coords:
        return
    x, y = point
    tol = TOLERANCE
    if not (min(v[0] for v in coords)-tol <= x <= max(v[0] for v in coords)+tol
            and min(v[1] for v in coords)-tol <= y <= max(v[1] for v in coords)+tol):
        return
    exact = [i for i, (a, b) in enumerate(coords) if hypot(a-x, b-y) <= tol]
    if exact:
        for i in exact:
            yield "Exact node", {i: 1.0}
        return
    if not interpolate:
        return
    n = len(coords)
    if kind == "Solid" and n in (3, 6):
        # Identify triangle corners without assuming GX's node order.
        corners = max(combinations(range(n), 3), key=lambda ijk: abs(
            (coords[ijk[1]][0]-coords[ijk[0]][0])*(coords[ijk[2]][1]-coords[ijk[0]][1])
            - (coords[ijk[1]][1]-coords[ijk[0]][1])*(coords[ijk[2]][0]-coords[ijk[0]][0])))
        a, b, c = (coords[i] for i in corners)
        result = barycentric(a, b, c, point)
        if result is None:
            return
        L, den = result
        longest = max(hypot(a[0]-b[0], a[1]-b[1]), hypot(b[0]-c[0], b[1]-c[1]),
                      hypot(c[0]-a[0], c[1]-a[1]))
        eps = tol * longest / abs(den)
        if min(L) < -eps or max(L) > 1 + eps:
            return
        L = [max(0.0, min(1.0, v)) for v in L]
        L = [v/sum(L) for v in L]
        if n == 3:
            yield "Linear triangle interpolation", dict(zip(corners, L))
            return
        weights = {i: l*(2*l-1) for i, l in zip(corners, L)}
        remaining = set(range(n)) - set(corners)
        for j, k in ((0, 1), (1, 2), (2, 0)):
            a, b = coords[corners[j]], coords[corners[k]]
            mid = ((a[0]+b[0])/2, (a[1]+b[1])/2)
            matches = [i for i in remaining if hypot(coords[i][0]-mid[0], coords[i][1]-mid[1]) <= tol]
            if len(matches) != 1:
                return
            i = matches[0]
            remaining.remove(i)
            weights[i] = 4*L[j]*L[k]
        yield "Quadratic triangle interpolation", weights
    elif kind == "Plate" and n in (2, 3):
        i, j = max(combinations(range(n), 2), key=lambda pair: hypot(
            coords[pair[0]][0]-coords[pair[1]][0], coords[pair[0]][1]-coords[pair[1]][1]))
        a, b = coords[i], coords[j]
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = hypot(dx, dy)
        if length <= tol:
            return
        t = ((x-a[0])*dx+(y-a[1])*dy)/length**2
        if not -tol/length <= t <= 1+tol/length or hypot(x-a[0]-t*dx, y-a[1]-t*dy) > tol:
            return
        t = max(0.0, min(1.0, t))
        if n == 2:
            yield "Linear plate interpolation", {i: 1-t, j: t}
        else:
            k = next(iter(set(range(n)) - {i, j}))
            if hypot(coords[k][0]-(a[0]+b[0])/2, coords[k][1]-(a[1]+b[1])/2) <= tol:
                yield "Quadratic plate interpolation", {i: (1-t)*(1-2*t), j: t*(2*t-1), k: 4*t*(1-t)}
    # Interface topology can contain coincident nodes on opposite sides.
    # Without its interpolation convention, export exact interface nodes only.


def continuous_field(field):
    lower = field.lower()
    return (any(word in lower for word in ("displacement", "stress", "strain", "force", "moment", "pressure", "rotation"))
            and not any(word in lower for word in ("status", "flag", "indicator", "state", "classification")))


def sample_values(fields, coords, weights, method):
    """Keep all finite nodal fields; never guess unmatched result-array positions."""
    values = {}
    interpolated = "interpolation" in method
    for field, raw in fields:
        # Do not interpolate unknown flags, IDs or state classifications.
        if interpolated and not continuous_field(field):
            continue
        if len(raw) != len(coords):
            # At a stored, single-coordinate result point, preserve multiple
            # values separately (e.g. separate sides) without guessing their meaning.
            if len(coords) == 1 and not interpolated:
                for i, v in enumerate(raw):
                    try:
                        if isfinite(float(v)):
                            values[f"{field} (sample {i+1})"] = float(v)
                    except (ValueError, TypeError):
                        pass
            continue
        try:
            terms = [float(raw[i])*w for i, w in weights.items() if abs(w) > 1e-14]
            if terms and all(isfinite(v) for v in terms):
                values[field] = fsum(terms)
        except (ValueError, TypeError, OverflowError):
            pass
    return values


def collect(out, kind, point_group, mesh_group, warnings):
    """Prefer saved result points; use existing mesh results if they are absent."""
    samples = {name: [] for name in MONITORING_POINTS}
    for group_name in (point_group, mesh_group):
        targets = {name: point for name, point in MONITORING_POINTS.items() if not samples[name]}
        if not targets:
            break
        try:
            group = getattr(out, group_name, None)
            if group is None:
                continue
            count = len(group)
        except Exception as exc:
            warnings.append(f"{group_name}: {exc}")
            continue
        for index in range(count):
            try:
                el = group[index]
                if el is None:
                    continue
                topology = el.topology
                coords = list(zip(topology.X, topology.Y))
                matches = [(name, method, weight) for name, point in targets.items()
                           for method, weight in matching_samples(coords, point, kind, group_name == mesh_group)]
                if not matches:
                    continue
                fields = list(result_fields(el.results))
                for name, method, weight in matches:
                    if group_name == point_group:
                        method = "Saved result point"
                    vals = sample_values(fields, coords, weight, method)
                    if vals:
                        samples[name].append({
                            "Source": kind, "Method": method, "Element_Index": index,
                            "Mesh_ID": read_property(topology, "mesh_id"),
                            "Node_Indices": ";".join(str(topology.nodes[i]) for i in weight),
                            "Shape_ID": read_property(el.general, "shape_id"),
                            "Material": read_property(el.general, "material_name"),
                            "GX_Result_Point": read_property(el.general, "result_point_name"),
                            "Values": vals,
                        })
            except Exception as exc:
                warnings.append(f"{group_name}[{index}]: {exc}")
    return samples


def field_order(name):
    lower = name.lower()
    return (next((i for i, v in enumerate(("displacement", "stress", "strain", "force", "moment", "pressure"))
                  if v in lower), 6), name)


def write_csv(path, metadata, rows):
    fields = sorted({key for row in rows for key in row if key not in metadata}, key=field_order)
    # Excel-compatible encoding; existing output files are never overwritten.
    with path.open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=metadata+fields)
        writer.writeheader()
        writer.writerows(rows)


def export_project(project, directory, stem):
    summary, details, log = [], [], []
    stages = list(project.get_models_and_stages())
    if not stages:
        raise RuntimeError("The open project contains no calculation stages.")
    base_columns = ["Stage_No", "Stage", "Spacing_D", "Zone", "Seismic_Enabled", "Kx", "Ky", "Point", "X_m", "Y_m"]
    for stage_no, stage in enumerate(stages, 1):
        name = stage.name
        print(f"[{stage_no}/{len(stages)}] Reading saved results: {name}", flush=True)
        spacing = re.search(r"(\d+(?:[.p]\d+)?)\s*D\b", name, re.I)
        zone = re.search(r"\bZone\s*(II|III|IV|V|2|3|4|5)\b", name, re.I)
        # Only read kx/ky from GX. Do not assign a zone factor or otherwise guess.
        metadata = dict(Stage_No=stage_no, Stage=name,
                        Spacing_D=spacing.group(1).replace("p", ".") if spacing else "",
                        Zone=zone.group(1) if zone else "",
                        Seismic_Enabled=read_property(stage, "seismic_accelerations"),
                        Kx=read_property(stage, "seismic_kx"), Ky=read_property(stage, "seismic_ky"))
        warnings = []
        collected = {kind: {p: [] for p in MONITORING_POINTS} for kind, _, _ in SOURCES}
        try:
            out = stage.output  # documented: final saved calculation step
            if out is None:
                raise RuntimeError("No saved output")
            for kind, result_group, mesh_group in SOURCES:
                collected[kind] = collect(out, kind, result_group, mesh_group, warnings)
        except Exception as exc:
            warnings.append(str(exc))
        for point, (x, y) in MONITORING_POINTS.items():
            base = dict(metadata, Point=point, X_m=x, Y_m=y)
            row = dict(base)
            methods = set()
            for kind, _, _ in SOURCES:
                records = collected[kind][point]
                row[f"{kind}_Samples"] = len(records)
                by_field = {}
                for number, record in enumerate(records, 1):
                    methods.add(record["Method"])
                    vals = record["Values"]
                    details.append(dict(base, Sample_No=number,
                                        **{k: v for k, v in record.items() if k != "Values"}, **vals))
                    # Do not average plate orientations or interface sides.
                    for field, value in vals.items():
                        if kind == "Solid" and continuous_field(field):
                            by_field.setdefault(field, []).append(value)
                        else:
                            row[f"{kind}_{number}.{field}"] = value
                # Solid mesh values can be discontinuous between elements.
                # Clearly mark the arithmetic mean; original values are in samples.csv.
                for field, values in by_field.items():
                    row[f"Solid_mean.{field}"] = fsum(values)/len(values)
            row["Method"] = "; ".join(sorted(methods))
            row["Status"] = "OK" if row["Solid_Samples"] else "No usable solid result"
            if warnings:
                row["Status"] += f"; {len(warnings)} extraction warning(s)"
            summary.append(row)
        log.extend(f"{name}: {message}" for message in warnings)
        if not any(collected["Solid"].values()):
            print("  WARNING: no usable solid point results. See export log.")
            log.append(f"{name}: no usable solid point results at the six coordinates.")
    prefix = directory / (stem + "_horseshoe_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    summary_path = Path(str(prefix)+"_results.csv")
    detail_path = Path(str(prefix)+"_samples.csv")
    log_path = Path(str(prefix)+"_log.txt")
    write_csv(summary_path, base_columns + ["Solid_Samples", "Plate_Samples", "Interface_Samples", "Method", "Status"], summary)
    write_csv(detail_path, base_columns + ["Source", "Sample_No", "Method", "Element_Index", "Mesh_ID", "Node_Indices",
                                         "Shape_ID", "Material", "GX_Result_Point"], details)
    missing = sum(not r["Solid_Samples"] for r in summary)
    log_path.write_text("\n".join([f"Stages: {len(stages)}", f"Stage-point rows: {len(summary)}", f"Individual samples: {len(details)}",
                                  f"Rows without solid data: {missing}", "", *log])+"\n", encoding="utf-8")
    print(f"\nResults: {summary_path}\nIndividual samples: {detail_path}\nLog: {log_path}")
    print(f"Exported {len(summary)} stage-point rows; {missing} have no solid data.")
    if not details:
        raise RuntimeError("No numerical point results were extracted. Check the export log and the saved GX output.")
    return summary_path, detail_path, log_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gxx", nargs="?", default=PROJECT_FILE, help="Path to an already solved GXX file; omit to use the open project.")
    parser.add_argument("--output-dir", default=OUTPUT_DIR, help="Directory to write CSVs and the extraction log.")
    args = parser.parse_args()
    path = Path(args.gxx).expanduser().resolve() if args.gxx else None
    if path is not None and (path.suffix.lower() != ".gxx" or not path.is_file()):
        parser.error(f"Solved GXX file not found: {path}")
    directory = Path(args.output_dir).expanduser().resolve() if args.output_dir else (
        path.parent if path else Path(globals().get("__file__", "export_results.py")).resolve().parent)
    directory.mkdir(parents=True, exist_ok=True)
    from OptumGX import GX
    gx = GX()
    if path:
        print(f"Opening existing project: {path}", flush=True)
        gx.open_project(file_path=str(path))
    else:
        print("Using the currently open GX project.", flush=True)
    project = gx.get_current_project()
    if project is None:
        raise RuntimeError("Open the solved GXX in Optum GX, or specify its file path.")
    stem = path.stem if path else "current_project"
    export_project(project, directory, stem)


if __name__ == "__main__":
    main()
