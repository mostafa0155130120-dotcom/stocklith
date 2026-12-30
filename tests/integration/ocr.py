import server as s
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import sys

folder = Path(sys.argv[1])
assert len(s.paper.render((folder / "demo.pdf").read_bytes())) == 2
img = Image.open(folder / "invoice.png")


def test(img, expect):
    out = s.paper.scan(s.paper.enhance(img))
    rows = [(r["qty"], r["cost"]) for r in out]
    print("wanted", expect, "extracted", rows, flush=True)
    return sum(a == b for a, b in zip(expect, rows))


print("PDF 2 pages")
print("deskew", test(img.rotate(2, expand=True, fillcolor="white"), [(3, 400), (2, 200)]))
count = 0
for j, order in enumerate([(0, 1, 2), (1, 0, 2), (2, 1, 0), (2, 0, 1)]):
    im = Image.new("RGB", (1400, 700), "white")
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 34)
    draw = ImageDraw.Draw(im)
    names = ["Filter", "Gasket", "Bearing"]
    expected = [(n + j, 145 + 3 * j + n) for n in [2, 9, 13]]
    draw.text((58, 40), "Invoice  #" + str(914 + j), font=font, fill="black")
    for i, values in enumerate([["Qty", "Price", "Total"]] + [[a, b, a * b] for a, b in expected]):
        y = 155 + i * 95
        draw.text((60, y), "Part" if not i else names[i - 1], font=font, fill="black")
        for x, k in enumerate(order):
            draw.text((560 + x * 290, y), str(values[k]), font=font, fill="black")
    count += test(im, expected)
print("synthetic rows", count, "/12")
