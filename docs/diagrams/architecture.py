#!/usr/bin/env python3
"""Draws the Cost Detective architecture diagram to architecture.png.

Usage:  pip install matplotlib && python architecture.py

No Graphviz or other system tools are needed; the diagram is drawn directly
with matplotlib so it can be regenerated anywhere Python runs. The PNG is
written next to this script.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).with_name("architecture.png")

# Palette: one hue per lane, plus neutrals.
INK = "#1f2933"
MUTED = "#52606d"
LINE = "#9aa5b1"
ACCOUNT_BG = "#f8fafc"
GOV = {"fill": "#e6f0ff", "edge": "#2f6fdb"}
AUDIT = {"fill": "#fff1e0", "edge": "#d9730d"}
OPT = {"fill": "#e3f7ec", "edge": "#1f9d55"}
WASTE = {"fill": "#fde8e8", "edge": "#d64545"}
NEUTRAL = {"fill": "#ffffff", "edge": "#7b8794"}

fig, ax = plt.subplots(figsize=(19, 12), dpi=150)
ax.set_xlim(0, 190)
ax.set_ylim(0, 120)
ax.axis("off")


def panel(x, y, w, h, title, style, bg=None):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5",
            linewidth=1.6, edgecolor=style["edge"], facecolor=bg or style["fill"] + "55",
        )
    )
    ax.text(x + 1.5, y + h - 2.2, title, fontsize=12, fontweight="bold",
            color=style["edge"], va="center", ha="left")


def box(x, y, w, h, text, style=NEUTRAL, size=9, bold_first=True):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=1.0",
            linewidth=1.3, edgecolor=style["edge"], facecolor=style["fill"],
        )
    )
    lines = text.split("\n")
    n = len(lines)
    step = 2.7
    top = y + h / 2 + (n - 1) * step / 2
    for i, line in enumerate(lines):
        ax.text(x + w / 2, top - i * step, line, ha="center", va="center", fontsize=size,
                color=INK, fontweight="bold" if (i == 0 and bold_first) else "normal")
    return (x, y, w, h)


def arrow(x1, y1, x2, y2, label=None, color=MUTED, style="-|>", lx=0, ly=0, ls="-", size=8):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle=style, color=color, lw=1.5, linestyle=ls,
                        shrinkA=0, shrinkB=0),
    )
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, fontsize=size, color=color,
                ha="center", va="center",
                bbox=dict(facecolor="white", edgecolor="none", pad=1.2, alpha=0.95))


# ---------------------------------------------------------------- title
ax.text(2, 117, "Cost Detective: FinOps audit and cost controls", fontsize=17,
        fontweight="bold", color=INK, va="center")
ax.text(2, 113.2,
        "Find the waste, put governance in place, run compute cost-aware. "
        "Terraform is written and validated, but not applied in this submission.",
        fontsize=10, color=MUTED, va="center")

# ---------------------------------------------------------------- operator
box(1.5, 52, 16, 22, "Operator\n\nterraform/\nscripts/\ndocs/", NEUTRAL, size=9.5)

# ---------------------------------------------------------------- account
ax.add_patch(
    FancyBboxPatch((27, 2), 161, 107, boxstyle="round,pad=0,rounding_size=2",
                   linewidth=2, edgecolor=INK, facecolor=ACCOUNT_BG, linestyle="--")
)
ax.text(29, 106.2,
        "Shared AWS account  |  every resource carries Project and CostCenter tags (provider default_tags)",
        fontsize=11, fontweight="bold", color=INK, va="center")

arrow(17.5, 63, 27, 63, "terraform\napply", color=INK, ly=4.2, size=8)

# ================================================================ lane 1: governance
panel(30, 69, 155, 34, "1  Governance: protect spending", GOV)

# budget chain
b = box(33, 74, 27, 20, "AWS Budget\nmonthly cost, $50\nFORECASTED > 100%\nACTUAL > 80% and > 100%\noptional Project tag filter", GOV, size=8.5)
s = box(68, 79, 16, 10, "SNS topic\n(Budgets may publish,\nthis account only)", GOV, size=7.5)
e = box(92, 79, 15, 10, "Email\nsubscriber\n(confirm link)", GOV, size=8)
arrow(60, 84, 68, 84)
arrow(84, 84, 92, 84)
ax.text(70.5, 72, "modules/budget", fontsize=8.5, color=GOV["edge"], style="italic", ha="center")

# tagging policy
ax.plot([112, 112], [71, 100], color=LINE, lw=1, ls=":")
ax.text(113.5, 97.5, "modules/tagging-policy:  Config detects, IAM prevents", fontsize=9,
        color=GOV["edge"], style="italic", ha="left")

box(114, 80, 20, 14, "IAM deny policy\nDeny RunInstances\nwithout CostCenter\n(and empty value)\nDeny DeleteTags", GOV, size=7.5)
box(140, 80, 20, 14, "Launcher role\nproject-owned\ntrusted principals only\nallow-listed types\nthis region only", GOV, size=7.5)
box(165, 80, 18, 14, "EC2\nRunInstances\n\nuntagged launch:\ndenied", NEUTRAL, size=7.8)
arrow(134, 87, 140, 87, "attached", ly=3)
arrow(160, 87, 165, 87)

box(114, 71.5, 27, 7.5, "Config rule: REQUIRED_TAGS\nCostCenter on EC2 (detects)", GOV, size=7.2, bold_first=False)
box(147, 71.5, 36, 7.5, "Config recorder (EC2 only)\n-> encrypted S3 bucket", GOV, size=7.2, bold_first=False)
arrow(141, 75.2, 147, 75.2, ls="--")

# ================================================================ lane 2: audit
panel(30, 36, 155, 30, "2  Audit: find and clean up zombie assets", AUDIT)

box(33, 40, 30, 20, "modules/zombie-assets\n(off by default)\n\n2 x unattached EBS volume\n2 x unassociated Elastic IP\n1 x idle m5.large", WASTE, size=8.5)

box(77, 52, 34, 9, "Detect\nCost Explorer, Trusted Advisor,\nCompute Optimizer, CLI", AUDIT, size=8)
arrow(63, 56.5, 77, 56.5, "findings", ly=2.6, color=AUDIT["edge"])
box(77, 38, 34, 7.5, "Evidence\ndocs/evidence/ (captured at the walkthrough)", AUDIT, size=7.2)

box(124, 40, 58, 21,
    "scripts/gc_ebs_volumes.py  (Python / Boto3)\n"
    "dry run by default, --delete to act\n"
    "acts only if Project AND CostCenter match\n"
    "refuses untagged and other teams' volumes\n"
    "prints the full plan, re-checks each volume\n"
    "27 unit tests, no AWS calls", AUDIT, size=8)
arrow(124, 48.8, 63, 48.8, "delete (tag-scoped)", color=WASTE["edge"], ly=1.9)

# ================================================================ lane 3: optimization
panel(30, 4, 155, 29, "3  Optimization: cost-aware compute on Spot", OPT)

box(33, 9, 24, 17, "Launch template\nAL2023, IMDSv2,\nencrypted volume,\ntags set at launch\n(ASG bypasses IAM deny)", OPT, size=7.8)
box(66, 9, 38, 17, "Auto Scaling Group\nMixed Instances Policy\nmin 1 / desired 3 / max 4\nprice-capacity-optimized, capacity rebalance\nt3.micro, t3a.micro, t3.small, t3a.small", OPT, size=7.8)
arrow(57, 17.5, 66, 17.5)
arrow(104, 17.5, 113, 17.5)

box(113, 17.5, 33, 8.5, "On-Demand base: 1 instance\n(always on, reliable floor)", NEUTRAL, size=8)
box(113, 7, 33, 8.5, "Spot: everything above the base\n(2+ instances, large discount)", OPT, size=8)
arrow(104, 14, 113, 11.5, color=OPT["edge"])

box(153, 9, 29, 17, "Stateless workload\nsafe to interrupt and\nreplace; target tracking\non CPU 60% scales out\nwith Spot only", OPT, size=7.8)
arrow(146, 21.5, 153, 19)
arrow(146, 11.5, 153, 14.5)

# ---------------------------------------------------------------- legend
ax.text(2, 40, "Legend", fontsize=9, fontweight="bold", color=INK)
for i, (label, st) in enumerate([("Governance", GOV), ("Audit", AUDIT), ("Waste", WASTE), ("Optimization", OPT)]):
    y = 36.5 - i * 3.6
    ax.add_patch(FancyBboxPatch((2, y - 1.1), 3.2, 2.2, boxstyle="round,pad=0,rounding_size=0.5",
                                linewidth=1.2, edgecolor=st["edge"], facecolor=st["fill"]))
    ax.text(6.2, y, label, fontsize=8.5, color=INK, va="center")

fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print(f"wrote {OUT}")
