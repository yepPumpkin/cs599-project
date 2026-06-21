"""Generate the deterministic electric-site digital-twin backdrop."""

from pathlib import Path


def render_scene(output_path: str) -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.patches import Circle, Polygon, Rectangle

    rng = np.random.default_rng(23)
    width, height = 680, 430
    noise = rng.normal(0, 1, (215, 340))
    terrain = np.zeros((215, 340, 3))
    terrain[..., 0] = .20 + noise * .012
    terrain[..., 1] = .27 + noise * .018
    terrain[..., 2] = .20 + noise * .010

    fig, ax = plt.subplots(figsize=(12.5, 7.9), facecolor="#0b1114")
    ax.imshow(np.clip(terrain, 0, 1), extent=(0, width, 0, height), origin="lower")

    # Site roads and service lanes.
    ax.plot([20, 660], [55, 55], color="#69706f", linewidth=34, solid_capstyle="butt")
    ax.plot([180, 180, 600, 600], [40, 355, 355, 145], color="#5b6261", linewidth=20)
    ax.plot([180, 475], [125, 355], color="#656c6b", linewidth=14)
    for offset in (-6, 6):
        ax.plot([20, 660], [55 + offset, 55 + offset], color="#a4aaa5", linewidth=.7, alpha=.55)

    # Main substation building and fenced compound.
    ax.add_patch(Rectangle((240, 100), 120, 90, facecolor="#78817f", edgecolor="#b8c1bd", linewidth=2))
    ax.add_patch(Rectangle((248, 108), 104, 74, facecolor="#4f5857", edgecolor="#303837"))
    for x in range(254, 350, 16):
        ax.add_patch(Rectangle((x, 112), 9, 5, facecolor="#aeb8b3", alpha=.75))
    ax.add_patch(Rectangle((225, 88), 150, 116, fill=False, edgecolor="#d4b24c", linewidth=1.4, linestyle="--"))

    # Power room.
    ax.add_patch(Rectangle((150, 95), 60, 48, facecolor="#aab1aa", edgecolor="#d7ddd8", linewidth=1.2))
    ax.add_patch(Rectangle((158, 102), 13, 25, facecolor="#38413f"))

    # Transformer yard.
    for x in (282, 306, 330):
        ax.add_patch(Rectangle((x, 201), 15, 22, facecolor="#6d7775", edgecolor="#c1c8c4"))
        ax.plot([x + 3, x + 12], [226, 226], color="#ccd3cf", linewidth=2)

    # Solar array.
    for row in range(4):
        for col in range(7):
            x, y = 410 + col * 18, 328 + row * 18
            panel = Rectangle((x, y), 14, 10, angle=-8, facecolor="#183f53", edgecolor="#6e9daf", linewidth=.6)
            ax.add_patch(panel)

    # Parking lot and parked vehicles.
    ax.add_patch(Rectangle((555, 145), 92, 68, facecolor="#484f4e", edgecolor="#8b9290"))
    for x in range(562, 638, 15):
        ax.plot([x, x + 5], [150, 170], color="#c6cbc7", linewidth=.7)
    for x, color in ((570, "#bec8c5"), (600, "#8ba7b4"), (625, "#b89b78")):
        ax.add_patch(Rectangle((x, 177), 10, 22, angle=-14, facecolor=color, edgecolor="#232928"))

    # Vegetation, perimeter and utility details.
    for _ in range(85):
        x, y = rng.uniform(12, 668), rng.uniform(70, 420)
        if 130 < x < 650 and 80 < y < 390 and rng.random() < .62:
            continue
        radius = rng.uniform(2.5, 6)
        ax.add_patch(Circle((x, y), radius, color=rng.choice(["#263b28", "#30472e", "#375035"]), alpha=.9))
    ax.add_patch(Rectangle((12, 12), 656, 405, fill=False, edgecolor="#88938d", linewidth=1.2))
    ax.plot([42, 42], [28, 80], color="#dfe6e2", linewidth=1.2)
    ax.scatter([42], [86], marker="^", s=60, color="#e7efea")
    ax.text(42, 94, "N", ha="center", color="#e7efea", fontsize=9, weight="bold")

    targets = {"HOME / PAD-01": (50, 50), "PWR-ROOM": (180, 120), "TR-01": (300, 210),
               "PV-ARRAY": (460, 360), "PARKING": (600, 180)}
    for label, (x, y) in targets.items():
        ax.scatter(x, y, s=115, facecolors="none", edgecolors="#45e6c2", linewidth=1.8, zorder=8)
        ax.scatter(x, y, s=14, color="#45e6c2", zorder=9)
        ax.annotate(label, (x, y), xytext=(8, 8), textcoords="offset points", color="white", fontsize=7.5,
                    bbox={"boxstyle": "round,pad=.25", "facecolor": "#0b1519", "edgecolor": "#47736a", "alpha": .88})

    ax.text(300, 145, "NFZ-01", ha="center", va="center", color="#ffcf66", fontsize=9, weight="bold")
    ax.text(22, 405, "SUBSTATION DIGITAL TWIN  |  GRID REF: EP-2026-01", color="#dbe6e0", fontsize=8,
            bbox={"facecolor": "#0b1519", "edgecolor": "#354541", "alpha": .9, "pad": 5})
    ax.plot([535, 635], [27, 27], color="white", linewidth=2)
    ax.plot([535, 535, 635, 635], [24, 30, 24, 30], color="white", linewidth=1)
    ax.text(585, 34, "100 map units", ha="center", color="white", fontsize=7)
    ax.set(xlim=(0, width), ylim=(0, height)); ax.axis("off"); fig.tight_layout(pad=0)
    path = Path(output_path); path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight", pad_inches=0, facecolor=fig.get_facecolor())
    plt.close(fig)
    return str(path)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    print(render_scene(str(root / "docs/images/sample_scene.png")))
