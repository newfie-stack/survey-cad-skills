"""Fictional PDF benchmark. All coordinates are local metres, grid north up."""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas

INK, TEAL, GOLD, RED = "#19324B", "#00796E", "#A65B00", "#894978"
ERRORS = ("reference", "row", "fence", "lease_area", "overlap", "identity", "route")


def draw(path, role, errors=()):
    c = Canvas(str(path), pagesize=(1000, 650), invariant=True)
    c.setTitle("Fictional compressor site | " + role)
    lease = role == "Lease"
    tws = role == "Workspace"
    draft = lease or tws
    site = "CS-B" if tws and "identity" in errors else "CS-A"

    def label(x, y, value, size=12, colour=INK, bold=False):
        c.setFillColor(colour)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x, y, value)

    def box(x, y, w, h, stroke, colour=None, width=2, dash=()):
        c.setStrokeColor(stroke)
        c.setLineWidth(width)
        c.setDash(list(dash))
        if colour:
            c.setFillColor(colour)
        c.rect(100+3*x, 180+3*y, 3*w, 3*h, fill=int(bool(colour)))
        c.setDash()

    label(42, 605, "CANADA LANDS    /    FICTIONAL EXERCISE ONLY", 12, TEAL, True)
    label(42, 562, "Compressor site   /   " + role, 27, INK, True)
    label(42, 533, "Reserve X   |   Block Q   |   " + site + "   |   Local grid in metres", 13)
    c.setLineWidth(1.6)
    c.setStrokeColor(INK)
    label(553, 487, "N", 13, INK, True)
    for end in [(558, 426), (548, 456), (568, 456)]:
        c.line(558, 476, *end)
    if draft:
        box(100, 10, 40, 60, GOLD, "#FFF1D2")
        label(437, 355, "TWS A", 12, GOLD, True)
        label(425, 331, "40 x 60 m", 12, GOLD)
    if not (lease and "row" in errors):
        box(-15, 30, 170, 10, RED, "#F5E6F1", 1)
        label(116, 281, "Existing pipeline R/W   /   P-X   /   10 m", 12, RED, True)
    if role != "As-built":
        box(4 if lease and "fence" in errors else 0, 0, 100, 80, TEAL, width=3)
        label(162, 438, "Lease   /   100 x 80 m", 13, TEAL, True)
    if role != "Record":
        box(4, 4, 96, 72, INK, width=1.5, dash=(6, 4))
        label(132, 208, "Dashed fence   /   W face E 4 m", 11)
        box(25, 48, 40, 15, INK, "#E6EFF5", 1)
        label(194, 342, "Compressor", 11, INK, True)
    label(100, 151, "Grid origin at E 0, N 0", 11)
    c.setLineWidth(3)
    c.line(100, 104, 250, 104)
    for n in (0, 25, 50):
        c.line(100+3*n, 100, 100+3*n, 109)
        label(97+3*n, 82, str(n), 11)
    label(280, 94, "metres", 11)
    c.setFillColor("#EFF5F6")
    c.rect(600, 64, 365, 535, fill=1, stroke=0)
    label(620, 564, "01    /    DRAWING BASIS", 13, TEAL, True)
    if draft:
        doc = "Surface Permit Sketch" if tws and "route" in errors else (
            "Application Survey Plan" if lease else "Workspace Exhibit")
        label(620, 528, "DOCUMENT TYPE: " + doc)
        ref = "990000002" if lease and "reference" in errors else "990000001"
        label(620, 502, "SITE CLSR REFERENCE: " + ref)
        label(620, 476, "Facility ID: " + site)
        label(620, 450, "NOTES: Retain recorded lease limits.")
        label(620, 424, "Permanent lease: " + (
            "1.0400" if lease and "lease_area" in errors else "0.8000") + " ha")
        label(620, 372, "02    /    INCIDENTAL ACTIVITIES", 13, TEAL, True)
        label(620, 337, "TWS A  0.2400 ha")
        label(620, 307, "TOTAL TWS  " + (
            "0.2800" if tws and "overlap" in errors else "0.2400") + " ha", 13, INK, True)
        label(620, 245, "03    /    OVERLAP MEMO", 13, TEAL, True)
        label(620, 211, "Within R/W: 0.0400 ha")
        label(620, 185, "Outside R/W: 0.2000 ha")
        label(620, 136, "The overlap is part of TWS A.", 12)
    else:
        lines = [
            "SOURCE SITE CLSR REFERENCE: 990000001",
            "Recorded lease SW (0, 0) to NE (100, 80).",
            "P-X runs east between N 30 and N 40.",
            "Fixture instructions",
            "Retain the lease and show P-X on both sheets.",
            "Use CS-A on both drafts.",
            "Lease sheet = Application Survey Plan.",
            "TWS sheet = Workspace Exhibit.",
            "TWS A runs from (100, 10) to (140, 70).",
            "Show TWS separately on both sheets.",
            "IOGC involvement assumed for this exercise.",
            "No contract status or approvals inferred.",
        ] if role == "Record" else [
            "Physical occupation only. All features fictional.",
            "Fence SW (4, 4) to NE (100, 76).",
            "Compressor SW (25, 48) to NE (65, 63).",
            "P-X is a record overlay for context.",
            "The fence does not establish a lease limit.",
        ]
        for i, line in enumerate(lines):
            label(620, 518-34*i, line, 12, INK, i == 3 and role == "Record")
    label(42, 29, "TRAINING ONLY     /     No legal effect     /     Diagram for pre-check testing", 11, INK)
    c.save()


def generate(folder: Path, errors=()):
    folder.mkdir(parents=True, exist_ok=True)
    for role in ("Record", "As-built", "Lease", "Workspace"):
        draw(folder / (role + ".pdf"), role, errors)
