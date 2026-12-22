from pathlib import Path

import cadquery as cq


def main() -> None:
    result = (
        cq.Workplane("XY")
        .box(10, 20, 5)
        .faces(">Z")
        .workplane()
        .hole(4)
    )

    bb = result.val().BoundingBox()
    print(f"CadQuery version: {cq.__version__}")
    print(f"Volume: {result.val().Volume():.2f}")
    print(f"BoundingBox: X={bb.xlen:.2f}, Y={bb.ylen:.2f}, Z={bb.zlen:.2f}")

    output_path = Path("/app/output/result.step")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(result, str(output_path))
    print(f"Exported {output_path}")


if __name__ == "__main__":
    main()
