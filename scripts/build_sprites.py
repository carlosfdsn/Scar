"""Generate Cater's five small pixel sprites as standalone SVGs."""
from pathlib import Path

DEST = Path(__file__).resolve().parents[1] / "static" / "sprites"
DEST.mkdir(parents=True, exist_ok=True)

RED = "#eb443b"
DARK = "#bd302d"
LIGHT = "#f55a4d"
INK = "#292726"


def rect(x, y, w, h, color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'


def sprite(state):
    parts = []
    # Tail sits behind the body and changes position for sleep.
    if state == "sleeping":
        parts += [rect(15, 12, 4, 3, DARK), rect(18, 11, 2, 3, RED)]
    else:
        parts += [rect(15, 14, 3, 2, DARK), rect(18, 12, 2, 3, DARK), rect(19, 10, 2, 3, RED), rect(17, 15, 2, 2, RED)]
    if state == "sleeping":
        parts += [rect(4, 10, 12, 6, RED), rect(3, 12, 2, 3, RED), rect(5, 15, 10, 2, DARK)]
    else:
        parts += [rect(6, 12, 9, 6, RED), rect(7, 17, 3, 2, DARK), rect(12, 17, 3, 2, DARK),
                  rect(5, 13, 2, 4, RED), rect(14, 13, 2, 4, RED)]
    parts += [rect(4, 4, 13, 9, RED), rect(3, 5, 1, 6, DARK), rect(17, 6, 1, 5, DARK),
              rect(5, 2, 3, 4, RED), rect(6, 1, 2, 2, DARK), rect(14, 2, 3, 4, RED),
              rect(15, 1, 2, 2, DARK), rect(6, 3, 2, 2, LIGHT), rect(14, 3, 2, 2, LIGHT),
              rect(5, 5, 11, 2, LIGHT), rect(4, 11, 12, 2, DARK), rect(6, 12, 10, 1, RED)]
    if state == "sleeping":
        parts += [rect(6, 8, 3, 1, INK), rect(12, 8, 3, 1, INK),
                  rect(7, 9, 1, 1, INK), rect(13, 9, 1, 1, INK),
                  '<text x="17" y="5" font-family="monospace" font-weight="bold" font-size="4" fill="#69645f">Z</text>']
    else:
        # Awake eyes are drawn by the UI overlay so they can follow the pointer.
        parts += [rect(10, 10, 1, 1, DARK)]
    if state == "coding":
        parts += [rect(4, 14, 12, 3, INK), rect(5, 13, 10, 1, "#484b52"), rect(6, 16, 8, 1, "#6d7078"),
                  rect(8, 14, 2, 1, "#e8e8e8")]
    elif state == "thinking":
        parts += [rect(7, 0, 1, 1, "#e9a45c"), rect(10, 0, 1, 1, "#e9a45c"), rect(13, 0, 1, 1, "#e9a45c")]
    elif state == "idea":
        gold = "#f4c75e"
        parts += [rect(10, 0, 2, 2, gold), rect(9, 2, 4, 2, gold), rect(10, 4, 2, 1, gold),
                  rect(10, 5, 2, 1, "#a87737"), rect(7, 1, 1, 1, gold), rect(14, 1, 1, 1, gold)]
    body = "".join(parts)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 24 22" shape-rendering="crispEdges" role="img" aria-label="Cater {state}">{body}</svg>\n'


for name in ("idle", "coding", "thinking", "sleeping", "idea"):
    (DEST / f"{name}.svg").write_text(sprite(name), encoding="utf-8")

