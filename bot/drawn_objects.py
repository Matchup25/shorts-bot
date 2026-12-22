"""Our own marker drawings with moving parts (wheels, propellers, hands), used by bot/drawn.py before the library.
Every drawing faces right and lives in its own box: {"w", "h", "svg", "parts"}. Colours are marker names."""


def _wheel(i: str, x: int, y: int, r: int, turns: float = 1.6) -> dict:
    return {"id": i, "motion": "spin", "pivot": [x, y], "turns": turns,
            "svg": f'<circle cx="{x}" cy="{y}" r="{r}" fill="dark"/><circle cx="{x}" cy="{y}" r="{r * 0.45:.0f}" fill="white"/>'
                   f'<path d="M{x} {y - r + 4} L{x} {y - r * 0.45:.0f} M{x} {y + r - 4} L{x} {y + r * 0.45:.0f}"/>'}


def _spin(i: str, x: int, y: int, svg: str, turns: float) -> dict:
    return {"id": i, "motion": "spin", "pivot": [x, y], "turns": turns, "svg": svg}


OBJECTS = {
    "moving-propeller-plane": {"w": 640, "h": 340, "svg":
        '<path d="M48 180 L6 30 C30 16 78 20 92 36 L172 140 Z" fill="red"/>'
        '<path d="M38 178 C61 138 163 124 303 124 L473 124 C555 124 625 160 635 208 C639 250 575 270 483 272 L263 272 C183 270 89 240 38 178 Z" fill="yellow"/>'
        '<path d="M4 160 L134 154 L140 178 L20 188 Z" fill="red"/><path d="M527 144 C571 148 605 174 615 202 L533 204 Z" fill="sky"/>'
        + "".join(f'<rect x="{x}" y="170" width="44" height="46" rx="12" fill="sky"/>' for x in (221, 289, 357, 425))
        + '<path d="M213 120 C237 80 473 76 509 110 L505 128 L219 132 Z" fill="red"/>'
        '<path d="M389 100 L523 104 C555 110 555 150 523 154 L399 150 C379 144 375 106 389 100 Z" fill="grey"/><path d="M303 272 L291 316 M473 272 L485 316"/>'
        '<circle cx="289" cy="318" r="22" fill="dark"/><circle cx="487" cy="318" r="22" fill="dark"/>',
        "parts": [_spin("prop", 553, 127, '<ellipse cx="553" cy="66" rx="12" ry="58" fill="dark"/><ellipse cx="553" cy="188" rx="12" ry="58" fill="dark"/><circle cx="553" cy="127" r="15" fill="red"/>', 3.3)]},
    "moving-passenger-jet": {"w": 700, "h": 300, "svg":
        '<path d="M70 150 L14 14 L92 14 L190 132 Z" fill="blue"/>'
        '<path d="M30 160 C70 120 160 112 300 112 L560 112 C640 112 690 148 694 178 C690 206 640 222 560 222 L220 222 C130 220 60 200 30 160 Z" fill="white"/>'
        '<path d="M60 184 C200 200 520 204 690 184 C684 208 636 222 560 222 L220 222 C150 220 92 208 60 184 Z" fill="blue"/>'
        '<path d="M596 130 C632 132 656 146 668 164 L604 166 Z" fill="sky"/>'
        + "".join(f'<circle cx="{x}" cy="150" r="13" fill="sky"/>' for x in range(220, 570, 50))
        + '<path d="M300 190 L440 190 L300 292 L236 292 Z" fill="grey"/><ellipse cx="392" cy="248" rx="46" ry="22" fill="red"/>', "parts": []},
    "moving-car": {"w": 560, "h": 270, "svg":
        '<path d="M120 110 C150 40 190 16 270 14 L340 14 C410 16 440 60 466 110 Z" fill="red"/>'
        '<path d="M150 106 C172 60 198 38 262 38 L262 106 Z M284 38 L336 38 C388 40 410 70 430 106 L284 106 Z" fill="sky"/>'
        '<path d="M16 190 C10 130 50 108 120 106 L470 106 C530 112 552 140 548 196 C546 214 530 218 510 218 L50 218 C28 218 18 208 16 190 Z" fill="red"/>'
        '<path d="M520 140 C540 142 548 156 547 172 L518 170 Z" fill="yellow"/><path d="M18 150 L44 150 L44 180 L16 182 Z" fill="orange"/><path d="M272 110 L272 214 M300 136 L330 136"/>',
        "parts": [_wheel("w1", 138, 216, 48), _wheel("w2", 428, 216, 48)]},
    "moving-truck": {"w": 680, "h": 340, "svg":
        '<rect x="10" y="20" width="430" height="230" rx="10" fill="orange"/><path d="M10 170 L440 170" /><path d="M440 90 L560 90 C590 92 606 120 622 160 L660 176 C672 184 672 200 672 250 L440 250 Z" fill="blue"/>'
        '<path d="M480 112 L552 112 C572 116 584 136 594 162 L480 162 Z" fill="sky"/><rect x="10" y="246" width="662" height="30" fill="dark"/><rect x="646" y="196" width="24" height="26" fill="yellow"/>',
        "parts": [_wheel("w1", 110, 282, 48), _wheel("w2", 230, 282, 48), _wheel("w3", 566, 282, 48)]},
    "moving-bus": {"w": 660, "h": 330, "svg":
        '<path d="M14 60 C16 24 32 16 60 14 L590 14 C628 18 642 60 648 130 L650 262 L14 262 Z" fill="yellow"/>'
        + "".join(f'<rect x="{x}" y="50" width="86" height="82" rx="10" fill="sky"/>' for x in (44, 146, 248, 350))
        + '<rect x="456" y="50" width="76" height="206" rx="8" fill="grey"/><path d="M494 52 L494 254"/><path d="M556 50 L602 50 C616 66 622 100 626 134 L556 134 Z" fill="sky"/><path d="M14 176 L452 176 M14 200 L452 200"/>',
        "parts": [_wheel("w1", 140, 268, 48), _wheel("w2", 570, 268, 48)]},
    "moving-motorcycle": {"w": 520, "h": 400, "svg":
        '<path d="M104 300 L210 230 L330 236 L414 300 M330 236 L384 140 M414 300 L372 150"/>'
        '<path d="M150 214 C190 190 250 200 270 214 C300 170 350 168 372 196 L350 262 L230 276 Z" fill="blue"/><path d="M92 206 C130 186 200 196 256 212 L246 230 L110 232 Z" fill="dark"/>'
        '<path d="M356 132 L410 122" stroke-width="12"/><circle cx="398" cy="166" r="22" fill="yellow"/>'
        '<path d="M176 206 C160 130 190 96 238 100 C270 104 272 130 268 152 L372 136 L374 158 L262 182 L250 214 Z" fill="navy"/><path d="M200 206 L290 214 L286 300 L316 304 L314 322 L262 320 L258 242 L198 236 Z" fill="dark"/>'
        '<circle cx="246" cy="58" r="44" fill="white"/><path d="M254 40 L290 44 C292 62 288 74 278 82 L250 74 Z" fill="skin"/>',
        "parts": [_wheel("w1", 104, 306, 72), _wheel("w2", 414, 306, 72)]},
    "moving-bicycle": {"w": 520, "h": 330, "svg":
        '<path d="M112 220 L190 100 L340 100 L250 220 Z M190 100 L250 220 M340 100 L408 220 M340 100 L330 60 L376 54" stroke="#F2543D" stroke-width="13"/><path d="M160 84 L222 84" stroke-width="18"/>',
        "parts": [_spin(f"w{x}", x, 222, f'<circle cx="{x}" cy="222" r="92" stroke-width="13"/><path d="M{x-92} 222 L{x+92} 222 M{x} 130 L{x} 314 M{x-65} 157 L{x+65} 287 M{x+65} 157 L{x-65} 287" stroke-width="4"/>', 0.8) for x in (112, 408)]},
    "moving-train": {"w": 760, "h": 280, "svg":
        '<path d="M10 40 L560 40 C660 44 730 110 748 190 C750 214 740 224 720 224 L10 224 Z" fill="red"/><path d="M10 150 L738 150 C748 176 750 190 748 204 L10 204 Z" fill="white"/>'
        + "".join(f'<rect x="{x}" y="70" width="70" height="58" rx="8" fill="sky"/>' for x in (36, 126, 216, 306, 396))
        + '<path d="M560 66 C624 74 668 106 690 132 L560 132 Z" fill="sky"/><path d="M-10 262 L770 262" stroke-width="12"/>',
        "parts": [_wheel("w1", 90, 232, 28, 2.4), _wheel("w2", 170, 232, 28, 2.4), _wheel("w3", 430, 232, 28, 2.4), _wheel("w4", 510, 232, 28, 2.4), _wheel("w5", 660, 232, 28, 2.4)]},
    "moving-helicopter": {"w": 620, "h": 330, "svg":
        '<path d="M210 130 L30 110 L14 60 L44 58 L70 96 L230 104 Z" fill="teal"/><path d="M200 170 C200 100 270 76 370 78 C480 82 560 140 568 200 C566 244 520 254 450 254 L290 254 C230 250 200 220 200 170 Z" fill="teal"/>'
        '<path d="M410 104 C486 114 534 156 544 196 L410 198 Z" fill="sky"/><rect x="290" y="112" width="86" height="80" rx="10" fill="sky"/><path d="M360 78 L360 44"/><path d="M280 254 L268 296 M460 254 L472 296 M210 300 L540 300 C566 298 578 286 582 274" stroke-width="11"/>',
        "parts": [{"id": "rotor", "motion": "shake", "svg": '<ellipse cx="360" cy="38" rx="250" ry="13" fill="dark"/><circle cx="360" cy="38" r="14" fill="red"/>'},
                  _spin("tail", 30, 74, '<ellipse cx="30" cy="42" rx="8" ry="32" fill="dark"/><ellipse cx="30" cy="106" rx="8" ry="32" fill="dark"/>', 3)]},
    "moving-cargo-ship": {"w": 760, "h": 340, "svg":
        "".join(f'<rect x="{200 + a * 100}" y="{150 - b * 56}" width="98" height="54" fill="{c}"/>' for a, b, c in
                [(0, 0, "red"), (1, 0, "yellow"), (2, 0, "teal"), (3, 0, "orange"), (4, 0, "purple"), (0, 1, "blue"), (1, 1, "orange"), (2, 1, "red"), (3, 1, "green"), (1, 2, "teal"), (2, 2, "yellow")])
        + '<path d="M60 206 L60 60 L170 60 L170 206 Z" fill="white"/><rect x="78" y="80" width="74" height="34" fill="sky"/><path d="M84 60 L84 14 L130 14 L130 60 Z" fill="red"/>'
        '<path d="M10 206 L750 206 C736 262 716 300 690 326 L70 326 C36 306 18 260 10 206 Z" fill="navy"/><path d="M36 274 L728 274"/>', "parts": []},
    "moving-wind-turbine": {"w": 420, "h": 640, "svg": '<path d="M196 200 L224 200 L238 630 L182 630 Z" fill="white"/>',
        "parts": [_spin("blades", 210, 200, "".join(f'<g transform="rotate({a} 210 200)"><path d="M196 200 C176 130 190 60 212 10 C230 70 236 140 224 200 Z" fill="sky"/></g>' for a in (0, 120, 240)) + '<circle cx="210" cy="200" r="22" fill="grey"/>', 0.35)]},
    "moving-stopwatch": {"w": 560, "h": 640, "svg":
        '<rect x="242" y="10" width="76" height="70" rx="10" fill="grey"/><path d="M448 118 L496 70 L532 106 L484 154 Z" fill="grey"/><circle cx="280" cy="356" r="272" fill="red"/><circle cx="280" cy="356" r="218" fill="white"/>'
        '<path d="M280 154 L280 194 M280 518 L280 558 M78 356 L118 356 M442 356 L482 356 M137 213 L164 240 M423 213 L396 240 M137 499 L164 472 M423 499 L396 472" stroke-width="12"/>',
        "parts": [_spin("hand", 280, 356, '<path d="M270 400 L277 186 L283 186 L290 400 Z" fill="orange"/><circle cx="280" cy="356" r="22" fill="dark"/>', 0.2)]},
    "moving-clock": {"w": 560, "h": 560, "svg":
        '<circle cx="280" cy="280" r="268" fill="blue"/><circle cx="280" cy="280" r="218" fill="white"/><path d="M280 78 L280 118 M280 442 L280 482 M78 280 L118 280 M442 280 L482 280" stroke-width="13"/>',
        "parts": [_spin("m", 280, 280, '<path d="M280 280 L280 110" stroke-width="16"/>', 0.3), _spin("h", 280, 280, '<path d="M280 280 L280 170" stroke-width="22"/><circle cx="280" cy="280" r="18" fill="red"/>', 0.025)]},
    "moving-satellite": {"w": 640, "h": 300, "svg":
        '<rect x="10" y="90" width="190" height="110" fill="blue"/><path d="M58 90 L58 200 M106 90 L106 200 M152 90 L152 200 M10 146 L200 146"/><rect x="440" y="90" width="190" height="110" fill="blue"/>'
        '<path d="M488 90 L488 200 M536 90 L536 200 M582 90 L582 200 M440 146 L630 146"/><path d="M200 146 L440 146" stroke-width="13"/><rect x="250" y="70" width="140" height="150" rx="12" fill="yellow"/><path d="M270 220 C290 280 350 280 370 220 Z" fill="grey"/><path d="M320 70 L320 24"/><circle cx="320" cy="18" r="12" fill="red"/>', "parts": []},
}
# plain library vehicles that have a better, moving version here
UPGRADE = {"automobile": "moving-car", "sport-utility-vehicle": "moving-car", "delivery-truck": "moving-truck", "articulated-lorry": "moving-truck",
           "bus": "moving-bus", "motorcycle": "moving-motorcycle", "bicycle": "moving-bicycle", "airplane": "moving-passenger-jet",
           "small-airplane": "moving-propeller-plane", "helicopter": "moving-helicopter", "ship": "moving-cargo-ship",
           "high-speed-train": "moving-train", "bullet-train": "moving-train", "train": "moving-train", "satellite": "moving-satellite",
           "stopwatch": "moving-stopwatch", "mantelpiece-clock": "moving-clock", "locomotive": "locomotive"}
