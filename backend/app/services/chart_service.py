"""Headless 2D matplotlib chart generation service (Agg backend) returning PNG bytes."""

import io
from typing import Any, Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def _save_figure_to_png(fig: plt.Figure) -> bytes:
    """Serialize a matplotlib figure to PNG bytes and close it cleanly."""
    try:
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=160, bbox_inches="tight", facecolor="white")
        return buf.getvalue()
    finally:
        plt.close(fig)


def render_department_attendance_chart(stats_snapshot: Dict[str, Any]) -> Optional[bytes]:
    """Render a flat 2D grouped bar chart of Registered vs Attended by department."""
    breakdown: List[Dict[str, Any]] = stats_snapshot.get("breakdown_by_department") or []
    if not breakdown:
        return None
    if all((item.get("registered", 0) == 0 and item.get("attended", 0) == 0) for item in breakdown):
        return None

    labels = [str(item.get("label", "Unspecified"))[:22] for item in breakdown[:10]]
    registered = [int(item.get("registered", 0)) for item in breakdown[:10]]
    attended = [int(item.get("attended", 0)) for item in breakdown[:10]]

    x = list(range(len(labels)))
    width = 0.36

    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    bars_reg = ax.bar(
        [i - width / 2 for i in x],
        registered,
        width=width,
        label="Registered",
        color="#3B82F6",
        edgecolor="#1D4ED8",
        linewidth=0.6,
    )
    bars_att = ax.bar(
        [i + width / 2 for i in x],
        attended,
        width=width,
        label="Attended",
        color="#10B981",
        edgecolor="#047857",
        linewidth=0.6,
    )

    ax.set_title("Participation by Department (Registered vs Attended)", fontsize=11, fontweight="bold", pad=10)
    ax.set_ylabel("Participants", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20 if len(labels) > 4 else 0, ha="right" if len(labels) > 4 else "center", fontsize=8.5)
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")

    for bar in list(bars_reg) + list(bars_att):
        h = bar.get_height()
        ax.annotate(
            f"{int(h)}",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    fig.tight_layout()
    return _save_figure_to_png(fig)


def render_category_averages_chart(stats_snapshot: Dict[str, Any]) -> Optional[bytes]:
    """Render a flat 2D bar chart of average ratings across the four feedback categories."""
    if int(stats_snapshot.get("feedback_count", 0)) <= 0:
        return None

    avgs = stats_snapshot.get("average_ratings") or {}
    categories = ["Overall", "Content", "Speaker", "Organization"]
    values = [
        float(avgs.get("overall", 0.0)),
        float(avgs.get("content", 0.0)),
        float(avgs.get("speaker", 0.0)),
        float(avgs.get("organization", 0.0)),
    ]

    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    colors = ["#2563EB", "#4F46E5", "#0EA5E9", "#14B8A6"]
    bars = ax.bar(categories, values, width=0.5, color=colors, edgecolor="#1E293B", linewidth=0.5)

    ax.set_title("Average Feedback Ratings by Category (1–5 Scale)", fontsize=11, fontweight="bold", pad=10)
    ax.set_ylabel("Average Score", fontsize=9)
    ax.set_ylim(0, 5.5)
    ax.set_yticks([0, 1, 2, 3, 4, 5])
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar, val in zip(bars, values):
        ax.annotate(
            f"{val:.2f}",
            xy=(bar.get_x() + bar.get_width() / 2, val),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )

    fig.tight_layout()
    return _save_figure_to_png(fig)


def render_rating_distribution_chart(stats_snapshot: Dict[str, Any]) -> Optional[bytes]:
    """Render a flat 2D grouped bar chart of 1-to-5 rating counts per category."""
    if int(stats_snapshot.get("feedback_count", 0)) <= 0:
        return None

    dist = stats_snapshot.get("rating_distribution") or {}
    score_keys = ["1", "2", "3", "4", "5"]
    categories = [
        ("overall", "Overall", "#2563EB"),
        ("content", "Content", "#10B981"),
        ("speaker", "Speaker", "#F59E0B"),
        ("organization", "Organization", "#8B5CF6"),
    ]

    x = list(range(len(score_keys)))
    width = 0.19

    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    for idx, (cat_key, label, color) in enumerate(categories):
        cat_dist = dist.get(cat_key) or {}
        counts = [int(cat_dist.get(score, 0)) for score in score_keys]
        offset = (idx - 1.5) * width
        ax.bar(
            [i + offset for i in x],
            counts,
            width=width,
            label=label,
            color=color,
        )

    ax.set_title("Rating Distribution Across Categories (1–5)", fontsize=11, fontweight="bold", pad=10)
    ax.set_xlabel("Rating Score", fontsize=9)
    ax.set_ylabel("Response Count", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{s} ★" for s in score_keys], fontsize=9)
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, ncol=4, loc="upper left")

    fig.tight_layout()
    return _save_figure_to_png(fig)


def generate_report_charts(stats_snapshot: Dict[str, Any]) -> Dict[str, Optional[bytes]]:
    """Generate all flat 2D PNG charts for a report from its frozen stats_snapshot."""
    return {
        "department_attendance": render_department_attendance_chart(stats_snapshot),
        "category_averages": render_category_averages_chart(stats_snapshot),
        "rating_distribution": render_rating_distribution_chart(stats_snapshot),
    }
