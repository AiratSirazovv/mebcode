"""Чертёж панели M2_Верх из result.json (экспорт из Базис-Мебельщика) в SVG.

Запуск из корня проекта:
    docker run --rm -v ./:/work -w /work cadquery-test:latest \
        python docker/cadquery/panel_drawing.py
"""

import argparse
import json
import textwrap
from html import escape
from pathlib import Path

import cadquery as cq
from OCP.BRepLib import BRepLib
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape

PANEL_NAME = "M2_Верх"
HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE.parent.parent / "result.json"
DEFAULT_OUTPUT = HERE / "output" / "M2_Верх.svg"

# Лист A3, все координаты листа в мм, ось Y направлена вниз.
SHEET_W, SHEET_H = 420, 297
SCALES = (1, 2, 2.5, 4, 5, 10, 15, 20)
MAIN_VIEW_MAX = (230, 140)
SIDE_NAMES = {"edge_left": "левый торец", "edge_right": "правый торец"}

STYLE = """
.visible{stroke-width:.5}
.hidden{stroke-width:.25;stroke-dasharray:2 1}
.axis{stroke-width:.18;stroke-dasharray:5 1 1 1}
.thin{stroke-width:.18}
.band{stroke-width:.7;stroke-dasharray:4 1 .7 1}
path{fill:none;stroke:#000;stroke-linecap:round;stroke-linejoin:round}
path.arrow{fill:#000;stroke:none}
text{font-family:Arial,'Liberation Sans','DejaVu Sans',sans-serif;fill:#000}
"""


def load_panel(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    found = [p for p in data["panels"] if p["name"] == PANEL_NAME]
    if len(found) != 1:
        raise SystemExit(f"Ожидалась одна панель {PANEL_NAME}, найдено: {len(found)}")
    panel = found[0]
    # Лучше остановиться, чем молча выпустить неполный чертёж.
    if panel["cuts"]:
        raise SystemExit("Пазы (cuts) скриптом не поддерживаются")
    unknown = {h["side"] for h in panel["holes"]} - SIDE_NAMES.keys()
    if unknown:
        raise SystemExit(f"Не поддерживаются отверстия на сторонах: {unknown}")
    return panel


def build_solid(panel):
    edges = []
    for item in panel["contour"]:
        if item["type"] == "line":
            edges.append(cq.Edge.makeLine(
                cq.Vector(item["x1"], item["y1"], 0),
                cq.Vector(item["x2"], item["y2"], 0),
            ))
        elif item["type"] == "circle" and item["radius"] == 0:
            continue  # вырожденный элемент экспорта
        else:
            raise SystemExit(f"Не поддерживается элемент контура: {item}")

    wire = cq.Wire.assembleEdges(edges)
    if not wire.IsClosed():
        raise SystemExit("Контур панели не замкнут")
    solid = cq.Solid.extrudeLinear(wire, [], cq.Vector(0, 0, panel["thickness"]))
    for h in panel["holes"]:
        d = h["direction"]
        solid = solid.cut(cq.Solid.makeCylinder(
            h["diameter"] / 2, h["depth"],
            cq.Vector(h["x"], h["y"], h["z"]), cq.Vector(d["x"], d["y"], d["z"]),
        ))
    return solid


def project(solid, normal, right):
    """Проекция с удалением невидимых линий: (видимые, невидимые) полилинии."""
    algo = HLRBRep_Algo()
    algo.Add(solid.wrapped)
    algo.Projector(HLRAlgo_Projector(
        gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*normal), gp_Dir(*right))
    ))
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
                n = 1 if edge.geomType() == "LINE" else 40
                points = edge.positions([i / n for i in range(n + 1)])
                lines.append([(p.x, p.y) for p in points])
        return lines

    return (
        polylines(result.VCompound(), result.OutLineVCompound()),
        polylines(result.HCompound(), result.OutLineHCompound()),
    )


def num(value):
    return f"{value:.1f}".rstrip("0").rstrip(".").replace(".", ",")


class Sheet:
    def __init__(self):
        self.items = []

    def line(self, points, css="thin"):
        d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in points)
        self.items.append(f'<path class="{css}" d="{d}"/>')

    def rect(self, x, y, w, h, css="visible"):
        self.line([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)], css)

    def text(self, x, y, value, size=3.5, anchor="start", rotate=False):
        turn = f' transform="rotate(-90 {x:.3f} {y:.3f})"' if rotate else ""
        self.items.append(
            f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}" '
            f'text-anchor="{anchor}"{turn}>{escape(str(value))}</text>'
        )

    def arrow(self, x, y, dx, dy):
        """Стрелка с остриём в (x, y), направленная по (dx, dy)."""
        bx, by = x - 2.5 * dx, y - 2.5 * dy
        self.items.append(
            f'<path class="arrow" d="M{x:.3f},{y:.3f} '
            f'L{bx - .45 * dy:.3f},{by + .45 * dx:.3f} '
            f'L{bx + .45 * dy:.3f},{by - .45 * dx:.3f} Z"/>'
        )

    def dim_h(self, x1, x2, y, y_from, value):
        x1, x2 = sorted((x1, x2))
        over = 1.5 if y > y_from else -1.5
        for x in (x1, x2):
            self.line([(x, y_from), (x, y + over)])
        if x2 - x1 >= 8:
            self.line([(x1, y), (x2, y)])
            self.arrow(x1, y, -1, 0)
            self.arrow(x2, y, 1, 0)
            self.text((x1 + x2) / 2, y - 1, value, anchor="middle")
        else:  # узкий размер: стрелки снаружи, число на полке
            self.line([(x1 - 5, y), (x2 + 9, y)])
            self.arrow(x1, y, 1, 0)
            self.arrow(x2, y, -1, 0)
            self.text(x2 + 3.5, y - 1, value)

    def dim_v(self, y1, y2, x, x_from, value):
        y1, y2 = sorted((y1, y2))
        over = 1.5 if x > x_from else -1.5
        for y in (y1, y2):
            self.line([(x_from, y), (x + over, y)])
        if y2 - y1 >= 8:
            self.line([(x, y1), (x, y2)])
            self.arrow(x, y1, 0, -1)
            self.arrow(x, y2, 0, 1)
            self.text(x - 1, (y1 + y2) / 2, value, anchor="middle", rotate=True)
        else:
            self.line([(x, y1 - 9), (x, y2 + 5)])
            self.arrow(x, y1, 0, 1)
            self.arrow(x, y2, 0, -1)
            self.text(x - 1, y1 - 3.5, value, rotate=True)

    def table(self, x, y, widths, rows, row_h=6, size=2.8):
        total = sum(widths)
        for i, row in enumerate(rows):
            cx = x
            for width, cell in zip(widths, row):
                self.rect(cx, y + i * row_h, width, row_h, "thin")
                self.text(cx + 1, y + i * row_h + row_h - 2, cell, size)
                cx += width
        self.rect(x, y, total, row_h)
        self.rect(x, y, total, row_h * len(rows))

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{SHEET_W}mm" '
            f'height="{SHEET_H}mm" viewBox="0 0 {SHEET_W} {SHEET_H}">\n'
            f"<style>{STYLE}</style>\n"
            f'<rect width="{SHEET_W}" height="{SHEET_H}" fill="#fff"/>\n'
            + "\n".join(self.items) + "\n</svg>\n",
            encoding="utf-8",
        )


def draw_view(sheet, projection, at, hidden=True):
    visible, invisible = projection
    if hidden:
        for line in invisible:
            sheet.line([at(*p) for p in line], "hidden")
    for line in visible:
        sheet.line([at(*p) for p in line], "visible")


def draw(panel, solid):
    sheet = Sheet()
    width, height, thick = panel["width"], panel["height"], panel["thickness"]
    holes = panel["holes"]
    denom = next(
        (s for s in SCALES
         if width / s <= MAIN_VIEW_MAX[0] and height / s <= MAIN_VIEW_MAX[1]),
        None,
    )
    if denom is None:
        raise SystemExit("Панель не помещается на лист A3")
    k = 1 / denom

    sheet.rect(20, 5, SHEET_W - 25, SHEET_H - 10)

    # Начала координат видов: главный, слева (справа от главного), сверху (под ним).
    fx, fy = 44, 28 + height * k
    lx, ty = fx + width * k + 32, fy + 20

    def front(u, v):
        return fx + u * k, fy - v * k

    def left(u, v):
        return lx + u * k, fy - v * k

    def top(u, v):
        return fx + u * k, ty - v * k

    draw_view(sheet, project(solid, (0, 0, 1), (1, 0, 0)), front)
    draw_view(sheet, project(solid, (-1, 0, 0), (0, 0, 1)), left)
    draw_view(sheet, project(solid, (0, 1, 0), (1, 0, 0)), top)

    # Кромка: утолщённая штрихпунктирная линия рядом с торцом.
    lines = panel["contour"]
    for butt in panel["butts"]:
        e = lines[butt["elemIndex"]]
        (x1, y1), (x2, y2) = front(e["x1"], e["y1"]), front(e["x2"], e["y2"])
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        nx, ny = (y2 - y1) / length, -(x2 - x1) / length
        cx, cy = front(width / 2, height / 2)
        if (x1 - cx) * nx + (y1 - cy) * ny < 0:
            nx, ny = -nx, -ny
        sheet.line([(x1 + 1.3 * nx, y1 + 1.3 * ny),
                    (x2 + 1.3 * nx, y2 + 1.3 * ny)], "band")

    # Оси и подписи отверстий.
    for i, h in enumerate(holes, 1):
        sign = h["direction"]["x"]
        start, end = h["x"] - sign * 3 / k, h["x"] + sign * (h["depth"] + 3 / k)
        sheet.line([front(start, h["y"]), front(end, h["y"])], "axis")
        sheet.line([top(start, -h["z"]), top(end, -h["z"])], "axis")
        r = h["diameter"] / 2 + 1.5 / k
        sheet.line([left(h["z"] - r, h["y"]), left(h["z"] + r, h["y"])], "axis")
        sheet.line([left(h["z"], h["y"] - r), left(h["z"], h["y"] + r)], "axis")
        x, y = front(end, h["y"])
        sheet.text(x + sign, y + 1.2,
                   f"№{i}  ⌀{num(h['diameter'])} гл. {num(h['depth'])}",
                   anchor="start" if sign > 0 else "end")

    # Размеры.
    x0, y0 = front(0, 0)
    x1, y1 = front(width, height)
    for side, edge_x, dim_x in (("edge_left", x0, x0 - 9), ("edge_right", x1, x1 + 12)):
        levels = [0] + sorted({h["y"] for h in holes if h["side"] == side})
        for a, b in zip(levels, levels[1:]):
            sheet.dim_v(front(0, a)[1], front(0, b)[1], dim_x, edge_x, num(b - a))
    sheet.dim_v(y0, y1, x0 - 17, x0, num(height))
    bottom = top(0, -thick)[1]
    sheet.dim_h(x0, x1, bottom + 10, bottom, num(width))
    sheet.dim_h(left(0, 0)[0], left(thick, 0)[0], fy + 8, fy, num(thick))
    for z in sorted({h["z"] for h in holes}):
        sheet.dim_h(left(0, 0)[0], left(z, 0)[0], y1 - 7, y1, num(z))

    # Изометрия в правом верхнем углу.
    iso = project(solid, (-1, -1, 1), (1, -1, 0))
    points = [p for line in iso[0] for p in line]
    us, vs = [p[0] for p in points], [p[1] for p in points]
    ik = min(85 / (max(us) - min(us)), 55 / (max(vs) - min(vs)))
    um, vm = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2
    draw_view(sheet, iso, lambda u, v: (366 + (u - um) * ik, 46 - (v - vm) * ik), False)
    sheet.text(366, 13, "Общий вид (без масштаба)", 3, "middle")

    # Таблица отверстий.
    tx = 322
    sheet.text(tx, 86, "Отверстия (от левого нижнего угла)", 3)
    sheet.table(tx, 88, (8, 27, 9, 11, 13, 13, 9), [
        ("№", "Сторона", "⌀", "Глуб.", "X", "Y", "Z"),
        *((i, SIDE_NAMES[h["side"]], num(h["diameter"]), num(h["depth"]),
           num(h["x"]), num(h["y"]), num(h["z"])) for i, h in enumerate(holes, 1)),
    ])

    # Состав: панель, кромка, крепёж.
    bands, fasteners = {}, {}
    for butt in panel["butts"]:
        e = lines[butt["elemIndex"]]
        length = ((e["x2"] - e["x1"]) ** 2 + (e["y2"] - e["y1"]) ** 2) ** 0.5
        bands[butt["sign"]] = bands.get(butt["sign"], 0) + length
    for h in holes:
        full, _, article = h["fastenerName"].strip().partition("\r")
        name = f"{full.split()[0]} {article}".strip()
        fasteners[name] = fasteners.get(name, 0) + 1
    sy = 88 + 6 * (len(holes) + 1) + 10
    sheet.text(tx, sy - 2, "Состав", 3)
    sheet.table(tx, sy, (68, 22), [
        ("Наименование", "Кол."),
        (f"Панель {num(width)}×{num(height)}×{num(thick)}", "1 шт."),
        *((f"Кромка {s}", f"{num(v / 1000)} м") for s, v in bands.items()),
        *((n, f"{c} шт.") for n, c in fasteners.items()),
    ])
    ny = sy + 6 * (2 + len(bands) + len(fasteners)) + 7
    sheet.line([(tx, ny - 1), (tx + 14, ny - 1)], "band")
    sheet.text(tx + 16, ny, "торец с кромкой", 3)
    sheet.text(tx, ny + 6, "Размеры в мм, по контуру из Базиса.", 3)

    # Основная надпись (упрощённая).
    bx, by = 230, 237
    sheet.rect(bx, by, 185, 55)
    sheet.line([(bx, by + 20), (bx + 185, by + 20)], "visible")
    sheet.line([(bx, by + 42), (bx + 185, by + 42)], "visible")
    sheet.line([(bx + 135, by), (bx + 135, by + 20)], "visible")
    sheet.text(bx + 4, by + 9, panel["name"], 6)
    sheet.text(bx + 4, by + 16, f"Изделие: {panel['moduleName']}", 3.5)
    sheet.text(bx + 139, by + 8, f"Поз. {panel['artPos']}", 4)
    sheet.text(bx + 139, by + 16, f"Масштаб 1:{num(denom)}", 4)
    material = " ".join(panel["material"].split())
    for i, row in enumerate(textwrap.wrap(f"Материал: {material}", 85)[:3]):
        sheet.text(bx + 4, by + 27 + i * 5, row, 3.2)
    sheet.text(bx + 4, by + 50, "Сборочный чертёж панели", 4)
    sheet.text(bx + 181, by + 50, "Формат A3", 3.5, "end")
    return sheet


def main():
    parser = argparse.ArgumentParser(description=f"Чертёж панели {PANEL_NAME} в SVG")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    panel = load_panel(args.input)
    solid = build_solid(panel)
    if not solid.isValid():
        raise SystemExit("Построено некорректное тело панели")
    draw(panel, solid).save(args.output)
    print(f"Чертёж сохранён: {args.output}")


if __name__ == "__main__":
    main()
