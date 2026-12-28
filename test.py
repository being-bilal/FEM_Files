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
