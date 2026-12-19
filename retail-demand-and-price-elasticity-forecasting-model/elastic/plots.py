"""Price sensitivity charts (matplotlib, written to PNG)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .curves import curve_table  # noqa: E402


def plot_curves(rec_row, se: float, path, band: float = 0.3) -> None:
    """Units and profit vs price for one product, with the 95% elasticity band."""
    t = curve_table(rec_row.units_per_store_day, rec_row.price, rec_row.unit_cost,
                    rec_row.elasticity, se, band=band)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, col, label in ((a1, "units", "units per store-day"), (a2, "profit", "profit per store-day")):
        ax.fill_between(t["price"], t[f"{col}_low"], t[f"{col}_high"], color="#4a6fa5", alpha=0.18,
                        label="95% elasticity band")
        ax.plot(t["price"], t[col], color="#4a6fa5", lw=2, label="estimate")
        ax.axvline(rec_row.price, color="#888", ls="--", lw=1, label=f"current {rec_row.price:.2f}")
        ax.axvline(rec_row.optimal_price, color="#d1495b", lw=1.5, label=f"recommended {rec_row.optimal_price:.2f}")
        ax.set_xlabel("price")
        ax.set_ylabel(label)
        ax.spines[["top", "right"]].set_visible(False)
    a2.legend(frameon=False, fontsize=8)
    fig.suptitle(f"{rec_row.product} ({rec_row.category}): elasticity {rec_row.elasticity:.2f}")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
