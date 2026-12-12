from datetime import date
from io import BytesIO
from math import cos, pi, sin
import os
from pathlib import Path
from textwrap import fill

from supermarket.config import PROJECT_ROOT

# Keep Matplotlib's generated font cache in the workspace. / 将 Matplotlib 字体缓存保存在工作区。
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".tools" / "matplotlib"))

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, StrMethodFormatter


CHART_BLUE = "#60A5FA"
LINE_BLUE = "#3B82F6"
INK = "#1E3A5F"
GRID = "#D8E6F3"


class VisualisationService:
    def top_items(self, rows) -> Figure:
        return self._ranking(rows, "description", "Top 10 Most Frequently Purchased Items", "Product")

    def top_members(self, rows) -> Figure:
        return self._ranking(rows, "member_number", "Top 10 Most Active Members", "Member number")

    def activity(self, rows, *, period: str = "month") -> Figure:
        if period not in ("day", "month"):
            raise ValueError("Choose day or month for the activity period.")
        title = "Monthly Basket Activity" if period == "month" else "Daily Basket Activity"
        figure, axis = self._figure(title, "Month" if period == "month" else "Date", "Baskets")
        if rows:
            labels = [row["period"] for row in rows]
            if period == "day":
                positions = [date.fromisoformat(label).toordinal() for label in labels]
            else:
                positions = [int(label[:4]) * 12 + int(label[5:7]) for label in labels]
            axis.plot(positions, [row["basket_count"] for row in rows], color=LINE_BLUE, marker="o", markersize=3)
            step = max(1, (len(rows) + 7) // 8)
            axis.set_xticks(positions[::step], labels[::step], rotation=30, ha="right")
            axis.set_ylim(bottom=0)
            self._count_axis(axis, "y")
        else:
            self._empty(axis)
        return figure

    def basket_sizes(self, rows) -> Figure:
        figure, axis = self._figure("Basket Size Distribution", "Basket size (units)", "Baskets")
        if rows:
            # SQL already counts the baskets per size. / SQL 已按篮大小统计篮数。
            axis.bar([row["basket_size"] for row in rows], [row["basket_count"] for row in rows],
                     width=0.94, color=CHART_BLUE)
            axis.xaxis.set_major_locator(MaxNLocator(integer=True))
            self._count_axis(axis, "y")
        else:
            self._empty(axis)
        return figure

    def cooccurrence_graph(self, rows, *, focus: str | None = None) -> Figure:
        figure, axis = self._figure("Item Co-occurrence Graph", "Edge width and labels show shared baskets", "")
        axis.set_xticks([])
        axis.set_yticks([])
        for spine in axis.spines.values():
            spine.set_visible(False)

        if focus is None:
            edges = [(row["item_a"], row["item_b"], row["shared_baskets"]) for row in rows]
        else:
            edges = [(focus, row["description"], row["shared_baskets"]) for row in rows]
        if not edges:
            self._empty(axis, "No item pairs for this selection.")
            return figure

        names = list(dict.fromkeys(name for first, second, _ in edges for name in (first, second) if name != focus))
        positions = {}
        for index, name in enumerate(names):
            angle = pi / 2 - 2 * pi * index / len(names)
            positions[name] = (cos(angle), sin(angle))
        if focus is not None:
            positions[focus] = (0, 0)

        strongest = max(weight for _, _, weight in edges)
        for first, second, weight in edges:
            x1, y1 = positions[first]
            x2, y2 = positions[second]
            axis.plot([x1, x2], [y1, y2], color=CHART_BLUE, linewidth=0.7 + 3 * weight / strongest)
            axis.text((x1 + x2) / 2, (y1 + y2) / 2, f"{weight:,}", ha="center", va="center", fontsize=8,
                      color=INK, bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
        for name, (x, y) in positions.items():
            centre = name == focus
            axis.scatter(x, y, color=CHART_BLUE, s=70 if centre else 45, zorder=3)
            axis.text(x * 1.18, y * 1.16 - (0.14 if centre else 0), fill(name, width=18),
                      ha="center", va="center", color=INK, fontsize=9,
                      fontweight="bold" if centre else "normal")
        axis.set_xlim(-1.63, 1.63)
        axis.set_ylim(-1.42, 1.42)
        return figure

    def png_bytes(self, figure: Figure) -> bytes:
        with BytesIO() as buffer:
            figure.savefig(buffer, format="png", dpi=144)
            return buffer.getvalue()

    def save_png(self, figure: Figure, path: str | Path) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(self.png_bytes(figure))
        return output

    def _ranking(self, rows, field, title, label) -> Figure:
        figure, axis = self._figure(title, "Purchased units", label)
        if rows:
            top = rows[:10]
            axis.barh([str(row[field]) for row in top], [row["purchases"] for row in top], color=CHART_BLUE)
            axis.invert_yaxis()
            self._count_axis(axis, "x")
        else:
            self._empty(axis)
        return figure

    def _figure(self, title, xlabel, ylabel):
        figure = Figure(figsize=(7.8, 4.4), layout="constrained", facecolor="white")
        axis = figure.subplots()
        axis.set(title=title, xlabel=xlabel, ylabel=ylabel)
        axis.title.set_color(INK)
        axis.xaxis.label.set_color(INK)
        axis.yaxis.label.set_color(INK)
        axis.tick_params(colors=INK)
        axis.spines[["top", "right"]].set_visible(False)
        return figure, axis

    def _count_axis(self, axis, direction):
        counter = axis.xaxis if direction == "x" else axis.yaxis
        counter.set_major_locator(MaxNLocator(integer=True))
        counter.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        axis.set_axisbelow(True)
        axis.grid(axis=direction, color=GRID, linewidth=0.7)

    def _empty(self, axis, message="No data for this selection."):
        axis.text(0.5, 0.5, message, color=INK, ha="center", va="center", transform=axis.transAxes)
