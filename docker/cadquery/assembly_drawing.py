"""Сборочный чертёж панели (плита + кромка + присадка) из JSON Базис-Мебельщика в SVG, лист А3."""

import argparse
import json
import math
import re
import sys
from collections import Counter
from html import escape
from pathlib import Path

import cadquery as cq
from OCP.BRepLib import BRepLib
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape

SHEET_W, SHEET_H = 420, 297
SCALES = (1, 2, 2.5, 4, 5, 10, 15, 20)
# Область главного вида на листе: левый верхний угол и предельные размеры, мм
MAIN_X, MAIN_Y, MAIN_W, MAIN_H = 76, 32, 230, 142


def split_name(value):
    """«Название\\rАртикул» -> (название, артикул)."""
    name, _, article = value.partition("\r")
    name = re.sub(r"\s+test_\w+", "", name)
    return name.strip(), article.strip()


def fmt(value):
    return f"{value:.1f}".rstrip("0").rstrip(".").replace(".", ",")


# --- Модель ---------------------------------------------------------------


def load_panel(path, name):
    data = json.loads(path.read_text(encoding="utf-8"))
    found = [p for p in data["panels"] if p["name"] == name]
    if len(found) != 1:
        names = ", ".join(sorted({p["name"] for p in data["panels"]}))
        sys.exit(f"Нужна ровно одна панель «{name}», найдено: {len(found)}. В файле есть: {names}")
    if found[0]["cuts"]:
        sys.exit(f"Панель «{name}» содержит пазы, они пока не поддерживаются")
    return found[0]


def build_solid(panel):
    edges, inner = [], []
    for item in panel["contour"]:
        if item["type"] == "line":
            edges.append(
                cq.Edge.makeLine(
                    cq.Vector(item["x1"], item["y1"], 0),
                    cq.Vector(item["x2"], item["y2"], 0),
                )
            )
        elif item["type"] == "circle":
            if item["radius"] > 0:  # Базис выгружает и вырожденные окружности
                circle = cq.Edge.makeCircle(item["radius"], cq.Vector(item["cx"], item["cy"], 0))
                inner.append(cq.Wire.assembleEdges([circle]))
        else:
            sys.exit(f"Неподдерживаемый элемент контура: {item['type']}")

    wires = cq.Wire.combine(edges)
    if len(wires) != 1 or not wires[0].IsClosed():
        sys.exit("Внешний контур панели не замкнут")

    solid = cq.Solid.extrudeLinear(wires[0], inner, cq.Vector(0, 0, panel["thickness"]))
    for hole in panel["holes"]:
        d = hole["direction"]
        solid = solid.cut(
            cq.Solid.makeCylinder(
                hole["diameter"] / 2,
                hole["depth"],
                cq.Vector(hole["x"], hole["y"], hole["z"]),
                cq.Vector(d["x"], d["y"], d["z"]),
            )
        )
    return solid


def project(shape, normal, right):
    """Проекция с удалением невидимых линий: (видимые, невидимые) ломаные.

    normal направлен от модели к наблюдателю, right - вправо по листу.
    """
    algo = HLRBRep_Algo()
    algo.Add(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*normal), gp_Dir(*right))))
    algo.Update()
    algo.Hide()
    result = HLRBRep_HLRToShape(algo)

    def polylines(*compounds):
        lines = []
        for compound in compounds:
            if compound is None or compound.IsNull():
                continue
            BRepLib.BuildCurves3d_s(compound)
            for edge in cq.Shape.cast(compound).Edges():
                count = 1 if edge.geomType() == "LINE" else 32
                points = edge.positions([i / count for i in range(count + 1)])
                lines.append([(p.x, p.y) for p in points])
        return lines

    visible = polylines(result.VCompound(), result.OutLineVCompound())
    hidden = polylines(result.HCompound(), result.OutLineHCompound())
    return visible, hidden


# --- SVG ------------------------------------------------------------------


class Sheet:
    def __init__(self):
        self.items = []

    def path(self, points, css):
        d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in points)
        self.items.append(f'<path class="{css}" d="{d}"/>')

    def line(self, x1, y1, x2, y2, css="thin"):
        self.path([(x1, y1), (x2, y2)], css)

    def rect(self, x, y, w, h, css="main"):
        self.path([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)], css)

    def text(self, x, y, value, size=3.5, anchor="start", rotate=False, max_width=None):
        extra = f' transform="rotate(-90 {x:.3f} {y:.3f})"' if rotate else ""
        if max_width:  # грубая оценка ширины строки, чтобы текст не вышел из ячейки
            size = min(size, max_width / (0.6 * max(len(value), 1)))
        self.items.append(
            f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size:.2f}" '
            f'text-anchor="{anchor}"{extra}>{escape(value)}</text>'
        )

    def arrow(self, x, y, dx, dy):
        """Стрелка с остриём в (x, y), направленная вдоль (dx, dy)."""
        bx, by = x - 3 * dx, y - 3 * dy
        points = [(x, y), (bx - 0.5 * dy, by + 0.5 * dx), (bx + 0.5 * dy, by - 0.5 * dx), (x, y)]
        self.path(points, "fill")

    def dim_h(self, x1, x2, y_from, y, label):
        x1, x2 = sorted((x1, x2))
        over = math.copysign(1.5, y - y_from)
        for x in (x1, x2):
            self.line(x, y_from, x, y + over)
        if x2 - x1 >= 10:
            self.line(x1, y, x2, y)
            self.arrow(x1, y, -1, 0)
            self.arrow(x2, y, 1, 0)
            self.text((x1 + x2) / 2, y - 1, label, anchor="middle")
        else:  # узкий размер: стрелки снаружи, число на полке справа
            self.line(x1 - 5, y, x2 + 10, y)
            self.arrow(x1, y, 1, 0)
            self.arrow(x2, y, -1, 0)
            self.text(x2 + 4, y - 1, label)

    def dim_v(self, y1, y2, x_from, x, label):
        y1, y2 = sorted((y1, y2))
        over = math.copysign(1.5, x - x_from)
        for y in (y1, y2):
            self.line(x_from, y, x + over, y)
        self.line(x, y1, x, y2)
        self.arrow(x, y1, 0, -1)
        self.arrow(x, y2, 0, 1)
        self.text(x - 1, (y1 + y2) / 2, label, anchor="middle", rotate=True)

    def callout(self, x, y, tx, ty, label):
        """Выноска: точка на детали, полка с номером позиции или надписью."""
        width = max(7, len(label) * 2.1)
        end = tx + math.copysign(width, tx - x)
        self.items.append(f'<circle class="fill" cx="{x:.3f}" cy="{y:.3f}" r="0.6"/>')
        self.path([(x, y), (tx, ty), (end, ty)], "thin")
        self.text((tx + end) / 2, ty - 1, label, anchor="middle")

    def view(self, lines, place):
        visible, hidden = lines
        for points in hidden:
            self.path([place(*p) for p in points], "hidden")
        for points in visible:
            self.path([place(*p) for p in points], "main")

    def table(self, x, y, widths, rows, row_h, size):
        total = sum(widths)
        for i, row in enumerate(rows):
            top, cx = y + i * row_h, x
            for width, value in zip(widths, row):
                self.text(
                    cx + width / 2, top + row_h / 2 + size * 0.35, value, size, "middle",
                    max_width=width - 2,
                )
                cx += width
            self.line(x, top + row_h, x + total, top + row_h, "main" if i == 0 else "thin")
        cx = x
        for width in widths[:-1]:
            cx += width
            self.line(cx, y, cx, y + row_h * len(rows), "main")
        self.rect(x, y, total, row_h * len(rows))

    def save(self, path):
        style = (
            "path,circle{fill:none;stroke:#000;stroke-linecap:round;stroke-linejoin:round}"
            "path.main{stroke-width:.5}path.thin{stroke-width:.18}"
            "path.hidden{stroke-width:.25;stroke-dasharray:2 1}"
            "path.band{stroke-width:.8;stroke-dasharray:5 1.5 .8 1.5}"
            "path.axis{stroke-width:.18;stroke-dasharray:5 1 1 1}"
            "path.fill,circle.fill{fill:#000;stroke:none}"
            "text{font-family:'GOST type A','DejaVu Sans',Arial,sans-serif;fill:#000}"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{SHEET_W}mm" height="{SHEET_H}mm" '
            f'viewBox="0 0 {SHEET_W} {SHEET_H}">\n<style>{style}</style>\n'
            f'<rect width="{SHEET_W}" height="{SHEET_H}" fill="#fff"/>\n'
            + "\n".join(self.items)
            + "\n</svg>\n",
            encoding="utf-8",
        )


# --- Чертёж ---------------------------------------------------------------


def draw_bands(sheet, panel, place):
    """Кромка - утолщённая штрихпунктирная линия снаружи контура."""
    cx, cy = place(panel["width"] / 2, panel["height"] / 2)
    for butt in panel["butts"]:
        item = panel["contour"][butt["elemIndex"]]
        x1, y1 = place(item["x1"], item["y1"])
        x2, y2 = place(item["x2"], item["y2"])
        length = math.hypot(x2 - x1, y2 - y1)
        nx, ny = (y2 - y1) / length, (x1 - x2) / length
        if nx * ((x1 + x2) / 2 - cx) + ny * ((y1 + y2) / 2 - cy) < 0:
            nx, ny = -nx, -ny
        sheet.line(x1 + 1.3 * nx, y1 + 1.3 * ny, x2 + 1.3 * nx, y2 + 1.3 * ny, "band")


def draw_isometry(sheet, solid, x, y, w, h):
    visible, _ = project(solid, (-1, -1, 1), (1, -1, 0))
    points = [p for line in visible for p in line]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    k = min(w / (max(xs) - min(xs)), h / (max(ys) - min(ys)))
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    sheet.view((visible, []), lambda u, v: (x + w / 2 + (u - mx) * k, y + h / 2 - (v - my) * k))


def specification(panel):
    name, article = split_name(panel["material"])
    size = " × ".join(fmt(panel[k]) for k in ("width", "height", "thickness"))
    rows = [("1", f"{name}, {size}", "1 шт.", article)]

    lengths = Counter()
    for butt in panel["butts"]:
        item = panel["contour"][butt["elemIndex"]]
        lengths[butt["material"]] += math.hypot(item["x2"] - item["x1"], item["y2"] - item["y1"])
    for material, length in lengths.items():
        name, article = split_name(material)
        rows.append((str(len(rows) + 1), name, f"{fmt(length / 1000)} м", article))

    fasteners = Counter(split_name(h["fastenerName"]) for h in panel["holes"])
    for (name, article), count in fasteners.items():
        rows.append((str(len(rows) + 1), name, f"{count} шт.", article))
    return rows


def draw_title_block(sheet, panel, scale):
    x, y, w, h = SHEET_W - 5 - 185, SHEET_H - 5 - 55, 185, 55
    sheet.rect(x, y, w, h)
    sheet.line(x + 65, y, x + 65, y + h, "main")
    for i in range(1, 11):
        sheet.line(x, y + i * 5, x + 65, y + i * 5)
    for dx in (17, 40, 55):
        sheet.line(x + dx, y + 25, x + dx, y + h, "main")
    for dx, label in ((8.5, "Роль"), (28.5, "Фамилия"), (47.5, "Подп."), (60, "Дата")):
        sheet.text(x + dx, y + 28.7, label, 2.5, "middle")
    for i, label in enumerate(("Разраб.", "Пров.", "Н.контр.", "Утв.")):
        sheet.text(x + 1, y + 33.7 + i * 5, label, 2.5)

    sheet.line(x + 65, y + 15, x + w, y + 15, "main")
    sheet.line(x + 65, y + 40, x + w, y + 40, "main")
    sheet.line(x + 135, y + 15, x + 135, y + 40, "main")
    sheet.line(x + 135, y + 20, x + w, y + 20, "main")
    sheet.line(x + 160, y + 15, x + 160, y + 40, "main")
    code = f"{panel['moduleName']} поз. {panel['artPos']} СБ"
    sheet.text(x + 125, y + 9.5, code, 5, "middle", max_width=115)
    sheet.text(x + 100, y + 26, panel["name"], 5, "middle", max_width=66)
    sheet.text(x + 100, y + 34, "Сборочный чертёж", 3.5, "middle")
    sheet.text(x + 147.5, y + 18.7, "Масштаб", 2.5, "middle")
    sheet.text(x + 147.5, y + 32, f"1:{fmt(scale)}", 5, "middle")
    sheet.text(x + 172.5, y + 18.7, "Лист", 2.5, "middle")
    sheet.text(x + 172.5, y + 32, "1", 5, "middle")
    material, article = split_name(panel["material"])
    sheet.text(x + 125, y + 46.5, material, 3, "middle", max_width=117)
    sheet.text(x + 125, y + 51.5, article, 3, "middle")


def draw(panel, solid):
    width, height, thick = panel["width"], panel["height"], panel["thickness"]
    scale = next((s for s in SCALES if width / s <= MAIN_W and height / s <= MAIN_H), None)
    if scale is None:
        sys.exit("Панель не помещается на лист А3")
    k = 1 / scale
    left, top = MAIN_X, MAIN_Y
    right, bottom, t = left + width * k, top + height * k, thick * k

    sheet = Sheet()
    sheet.rect(20, 5, SHEET_W - 25, SHEET_H - 10)

    # Виды по ГОСТ 2.305 (первый угол): вид слева - справа от главного,
    # вид справа - слева, вид сверху - снизу.
    def main_view(u, v):
        return left + u * k, bottom - v * k

    side_left_x = right + 20
    side_right_x = left - 22 - t
    plan_y = bottom + 14
    sheet.view(project(solid, (0, 0, 1), (1, 0, 0)), main_view)
    sheet.view(
        project(solid, (-1, 0, 0), (0, 0, 1)),
        lambda u, v: (side_left_x + u * k, bottom - v * k),
    )
    sheet.view(
        project(solid, (1, 0, 0), (0, 0, -1)),
        lambda u, v: (side_right_x + t + u * k, bottom - v * k),
    )
    sheet.view(
        project(solid, (0, 1, 0), (1, 0, 0)),
        lambda u, v: (left + u * k, plan_y + t + v * k),
    )
    draw_bands(sheet, panel, main_view)

    # Габариты
    sheet.dim_h(left, right, plan_y + t, plan_y + t + 9, fmt(width))
    sheet.dim_v(top, bottom, left, left - 11, fmt(height))
    sheet.dim_h(side_left_x, side_left_x + t, bottom, bottom + 16, fmt(thick))

    # Отверстия: оси, номера и привязка от нижней кромки
    edge_y = {"edge_left": set(), "edge_right": set()}
    edge_z = set()
    for number, hole in enumerate(panel["holes"], 1):
        d, x, y = hole["direction"], hole["x"], hole["y"]
        hx, hy = main_view(x, y)
        if d["x"]:
            ex = hx + d["x"] * (hole["depth"] * k + 3)
            sheet.line(hx - d["x"] * 3, hy, ex, hy, "axis")
            sheet.text(ex + d["x"] * 3, hy + 1.2, f"№{number}", 3, "start" if d["x"] > 0 else "end")
        else:
            sheet.text(hx + 2, hy - 2, f"№{number}", 3)
        if hole["side"] in edge_y:
            edge_y[hole["side"]].add(y)
            if hole["side"] == "edge_left":
                edge_z.add(hole["z"])
    for i, y in enumerate(sorted(edge_y["edge_left"])):
        x = side_left_x + t
        sheet.dim_v(bottom - y * k, bottom, x, x + 8 + i * 7, fmt(y))
    for i, y in enumerate(sorted(edge_y["edge_right"])):
        sheet.dim_v(bottom - y * k, bottom, side_right_x, side_right_x - 8 - i * 7, fmt(y))
    for z in sorted(edge_z)[:1]:
        sheet.dim_h(side_left_x, side_left_x + z * k, bottom, bottom + 8, fmt(z))

    # Позиции по спецификации и обозначение отверстий
    rows = specification(panel)
    x, y = main_view(width * 0.55, height * 0.6)
    sheet.callout(x, y, x + 12, y - 12, "1")
    if panel["butts"]:
        x = left + width * k * 0.7
        sheet.callout(x, top - 1.3, x + 8, top - 10, "2")
    groups = {}
    for hole in panel["holes"]:
        groups.setdefault((hole["diameter"], hole["depth"]), []).append(hole)
    for i, ((diameter, depth), holes) in enumerate(groups.items()):
        hole = holes[0]
        d = hole["direction"]
        x, y = main_view(
            hole["x"] + d["x"] * depth / 2,
            hole["y"] + d["y"] * depth / 2,
        )
        label = f"{len(holes)} отв. ⌀{fmt(diameter)} гл. {fmt(depth)}"
        sheet.callout(x, y, x + 16, y - 14 - i * 8, label)

    # Правая колонка: наглядное изображение и таблица отверстий
    column = side_left_x + t + 27
    column_w = SHEET_W - 8 - column
    draw_isometry(sheet, solid, column, 20, column_w, 50)
    if panel["holes"]:
        sheet.text(column + column_w / 2, 87, "Таблица отверстий", 3, "middle")
        table = [("№", "X", "Y", "Z", "⌀", "Гл.")]
        for number, h in enumerate(panel["holes"], 1):
            table.append((str(number), *(fmt(h[f]) for f in ("x", "y", "z", "diameter", "depth"))))
        sheet.table(column, 90, [column_w / 6] * 6, table, 6, 2.8)

    # Спецификация и технические требования
    spec_y = 218
    header = ("Поз.", "Наименование", "Кол.", "Артикул")
    sheet.table(24, spec_y, [10, 130, 18, 42], [header, *rows], 7, 3)
    notes_y = spec_y + 7 * (len(rows) + 1) + 7
    notes = (
        "1. Размеры в мм, взяты по контуру панели из файла Базис-Мебельщика.",
        "2. Начало координат отверстий - левый нижний угол главного вида, Z - от задней пласти.",
        "3. Штрихпунктирной утолщённой линией показаны кромки с облицовкой.",
    )
    for i, note in enumerate(notes):
        sheet.text(24, notes_y + i * 5, note, 3)

    draw_title_block(sheet, panel, scale)
    return sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("/app/result.json"))
    parser.add_argument("--panel", default="M2_Верх")
    parser.add_argument("--output", type=Path, help="по умолчанию /app/output/<панель>.svg")
    args = parser.parse_args()

    panel = load_panel(args.input, args.panel)
    output = args.output or Path("/app/output") / f"{args.panel}.svg"
    draw(panel, build_solid(panel)).save(output)
    print(f"Чертёж сохранён: {output}")


if __name__ == "__main__":
    main()
