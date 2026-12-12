import argparse
import json
from pathlib import Path

import fitz


A4_SHORT = 210 * 72 / 25.4
A4_LONG = 297 * 72 / 25.4


def crop_rect(values, bounds):
    rect = fitz.Rect(values)
    if not rect.is_valid or rect.is_empty or not bounds.contains(rect):
        raise ValueError(f"Crop {rect} must be a nonempty rectangle within {bounds}")
    return rect


def main():
    parser = argparse.ArgumentParser(description="Place reviewed PDF crops onto A4 pages.")
    parser.add_argument("input", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")

    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    if not isinstance(plan, list) or not plan:
        parser.error("The plan must contain an ordered, nonempty list of output pages.")

    with fitz.open(args.input) as source, fitz.open() as output:
        for entry in plan:
            number = entry["source"]
            if type(number) is not int or not 1 <= number <= len(source):
                raise ValueError(f"Source page out of range: {number}")
            spread = source[number - 1]
            if spread.rotation:
                spread.remove_rotation()
            body = crop_rect(entry["body"], spread.rect)
            footer = crop_rect(entry["footer"], spread.rect) if "footer" in entry else None
            width, height = {
                "portrait": (A4_SHORT, A4_LONG),
                "landscape": (A4_LONG, A4_SHORT),
            }[entry.get("orientation", "portrait")]
            footer_width, footer_height = (footer.width, footer.height) if footer else (0, 0)
            scale = min(
                width / max(body.width, footer_width),
                height / (body.height + footer_height),
            )
            top = (height - (body.height + footer_height) * scale) / 2
            page = output.new_page(width=width, height=height)
            for rect in (body, footer):
                if rect is None:
                    continue
                left = (width - rect.width * scale) / 2
                bottom = top + rect.height * scale
                target = fitz.Rect(left, top, width - left, bottom)
                page.show_pdf_page(target, source, number - 1, clip=rect)
                top = bottom
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(output.tobytes(garbage=4, deflate=True))


if __name__ == "__main__":
    main()
