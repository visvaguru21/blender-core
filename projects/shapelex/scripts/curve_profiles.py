"""Dimension-driven vector profiles for the curve and path catalogue."""
from __future__ import annotations

import math


def _fit(points: list[tuple[float, float]], width: float, height: float) -> list[tuple[float, float]]:
    x0, x1 = min(x for x, _ in points), max(x for x, _ in points)
    y0, y1 = min(y for _, y in points), max(y for _, y in points)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("A curve example must have nonzero width and height")
    return [((x - (x0 + x1) / 2) * width / (x1 - x0),
             (y - (y0 + y1) / 2) * height / (y1 - y0)) for x, y in points]


def _bezier(control: list[tuple[float, float]], steps: int = 240) -> list[tuple[float, float]]:
    output = []
    for i in range(steps + 1):
        t = i / steps
        row = list(control)
        while len(row) > 1:
            row = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(row, row[1:])]
        output.append(row[0])
    return output


def _catmull(points: list[tuple[float, float]], steps: int = 60) -> list[tuple[float, float]]:
    result = []
    padded = [points[0], *points, points[-1]]
    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i - 1:i + 3]
        for j in range(steps):
            t = j / steps
            t2, t3 = t * t, t * t * t
            x = .5 * ((2*p1[0]) + (-p0[0]+p2[0])*t + (2*p0[0]-5*p1[0]+4*p2[0]-p3[0])*t2 + (-p0[0]+3*p1[0]-3*p2[0]+p3[0])*t3)
            y = .5 * ((2*p1[1]) + (-p0[1]+p2[1])*t + (2*p0[1]-5*p1[1]+4*p2[1]-p3[1])*t2 + (-p0[1]+3*p1[1]-3*p2[1]+p3[1])*t3)
            result.append((x, y))
    result.append(points[-1])
    return result


def _circular_arc(span: float, rise: float, steps: int = 240) -> list[tuple[float, float]]:
    if span <= 0 or rise <= 0 or rise >= span / 2:
        raise ValueError("Circular-arc sample needs a positive chord and sagitta below half the chord")
    radius = span * span / (8 * rise) + rise / 2
    center_y = rise - radius
    start = math.atan2(-center_y, -span / 2)
    end = math.atan2(-center_y, span / 2)
    return [(radius * math.cos(start + (end - start) * i / steps),
             center_y + radius * math.sin(start + (end - start) * i / steps)) for i in range(steps + 1)]


def curve_vector(entry: dict) -> tuple[str, str]:
    dims = {item["label"].casefold(): float(item["value"]) for item in entry["sampleDims"]}
    variant = entry["variant"]
    span = dims.get("span", dims.get("outer diameter", dims.get("diameter", 40.0)))
    rise = dims.get("rise", dims.get("offset distance", dims.get("amplitude", 12.0)))
    center_x, center_y, scale = 390.0, 245.0, 4.5
    markers: list[tuple[float, float]] = []
    closed = False

    if variant == "helix":
        diameter, pitch, turns = dims["diameter"], dims["pitch"], 3
        points = []
        for i in range(481):
            t = 2 * math.pi * turns * i / 480
            x, y, z = diameter/2*math.cos(t), diameter/2*math.sin(t), pitch*t/(2*math.pi)
            points.append((.832*x + .555*y, .32*x - .48*y - .816*z))
        path = _svg(points, center_x, 225.0, 4.2)
        return path, ""
    if variant == "spiral":
        turns, radius = dims["turns"], dims["outer diameter"] / 2
        points = []
        for i in range(481):
            t = 2 * math.pi * turns * i / 480
            r = radius * (i / 480) ** 1.25
            points.append((r * math.cos(t), r * math.sin(t)))
        return _svg(points, center_x, center_y, 4.5), ""
    if variant == "bezier":
        count = max(3, min(8, int(dims["control points"])))
        half = span / 2
        control = [(-half + span*i/(count-1), (rise if "rise" in dims else span*.6) * math.sin(math.pi*i/(count-1))) for i in range(count)]
        points = _bezier(control)
        markers = control
    elif variant == "parabola":
        half = span / 2
        points = [(-half + span*i/240, rise*(1-((-half + span*i/240)/half)**2)) for i in range(241)]
    elif variant == "line-segment":
        points = [(-span/2, -rise/2), (span/2, rise/2)]
    elif variant == "polyline":
        points = [(-span/2, -rise/2), (-span*.18, rise/2), (span*.22, -rise*.12), (span/2, rise*.35)]
    elif variant in {"circular-arc", "three-point-arc", "circular-segment"}:
        points = _circular_arc(span, rise)
        if variant == "three-point-arc":
            markers = [(0, rise)]
        closed = variant == "circular-segment"
    elif variant == "tangent-arc":
        radius = min(rise, span*.45)
        points = [(-span/2, -rise/2), (span/2-radius, -rise/2)]
        points.extend([(span/2-radius + radius*math.sin(math.pi*i/480), -rise/2 + radius*(1-math.cos(math.pi*i/480))) for i in range(1, 241)])
    elif variant == "fillet-arc-2d":
        radius = min(rise, span*.45)
        points = [(-span/2, -rise/2), (span/2-radius, -rise/2)]
        points.extend([(span/2-radius + radius*math.sin(math.pi*i/480), -rise/2 + radius*(1-math.cos(math.pi*i/480))) for i in range(1, 241)])
    elif variant in {"reverse-curve", "compound-curve"}:
        half = span/2
        if variant == "reverse-curve":
            points = _bezier([(-half,-rise/2),(-span*.25,rise/2),(span*.25,-rise/2),(half,rise/2)])
        else:
            first = _bezier([(-half,-rise/2),(-span*.25,rise/2),(0,rise/2),(0,0)], 120)
            second = _bezier([(0,0),(span*.22,-rise/2),(span*.28,-rise/2),(half,rise/2)], 120)
            points = first + second[1:]
    elif variant in {"interpolated-spline", "control-point-spline", "tangent-continuous-chain"}:
        half = span/2
        if variant == "interpolated-spline":
            knots = [(-half,-rise/2),(-span*.28,rise/2),(0,-rise*.05),(span*.28,rise*.38),(half,-rise/2)]
            points = _catmull(knots)
            markers = knots
        elif variant == "control-point-spline":
            control = [(-half,-rise/2),(-span*.28,rise/2),(-span*.08,-rise/2),(span*.18,rise/2),(half,-rise/2)]
            points = _bezier(control)
            markers = control
        else:
            points = _bezier([(-half,-rise/2),(-span*.25,rise/2),(0,rise/2),(0,0)],120)
            points += _bezier([(0,0),(span*.24,-rise/2),(span*.28,-rise/2),(half,rise/2)],120)[1:]
    elif variant == "conic-curve":
        points = _bezier([(-span/2,0),(0,2*rise),(span/2,0)])
    elif variant == "hyperbola":
        a, b = span*.12, rise*.42
        points = []
        for sign in (-1, 1):
            branch = []
            for i in range(121):
                x = a + (span/2-a)*i/120
                y = b * math.sqrt(max(0, (x/a)**2-1)) / math.sqrt(max(1, (span/(2*a))**2-1))
                branch.append((sign*x, y))
            points.extend(reversed(branch) if sign < 0 else branch)
    elif variant == "elliptical-arc":
        points = [(span/2*math.cos(math.pi-math.pi*i/240), rise*math.sin(math.pi-math.pi*i/240)) for i in range(241)]
    elif variant == "catenary":
        half = span/2
        lo, hi = max(span/1000, .001), span*1000
        for _ in range(80):
            a=(lo+hi)/2
            edge=a*(math.cosh(min(half/a, 40))-1)
            if edge > rise: lo=a
            else: hi=a
        a=(lo+hi)/2
        edge=a*(math.cosh(half/a)-1)
        points=[(-half+span*i/240, rise*a*(math.cosh((-half+span*i/240)/a)-1)/edge) for i in range(241)]
    elif variant == "involute":
        radius=max(1,span/5)
        points=[(radius*(math.cos(t)+t*math.sin(t)), radius*(math.sin(t)-t*math.cos(t))) for t in (2.2*i/240 for i in range(241))]
        points=_fit(points,span,rise)
    elif variant in {"cycloid", "epicycloid", "hypocycloid"}:
        r=max(1,rise/3)
        points=[]
        for i in range(481):
            t=2*math.pi*i/480
            if variant=="cycloid": x,y=r*(t-math.sin(t)),r*(1-math.cos(t))
            elif variant=="epicycloid": x,y=2*r*(math.cos(t)-.5*math.cos(2*t)),2*r*(math.sin(t)-.5*math.sin(2*t))
            else: x,y=2*r*(math.cos(t)+.5*math.cos(2*t)),2*r*(math.sin(t)-.5*math.sin(2*t))
            points.append((x,y))
        points=_fit(points,span,rise)
    elif variant == "conical-helix":
        points=[]
        for i in range(481):
            t=6*math.pi*i/480; radius=(span/2)*(1-i/480); z=rise*3*i/480
            points.append((radius*math.cos(t),radius*math.sin(t)-z))
        points=_fit(points,span,rise)
    elif variant in {"archimedean-spiral", "logarithmic-spiral"}:
        turns=3; radius=span/2
        points=[]
        for i in range(721):
            t=2*math.pi*turns*i/720
            r=radius*i/720 if variant=="archimedean-spiral" else radius*(math.exp(math.log(4)*i/720)-1)/3
            points.append((r*math.cos(t),r*math.sin(t)))
        points=_fit(points,span,rise)
    elif variant == "clothoid":
        points=[]; x=y=theta=0.0; steps=480; ds=span/steps
        for i in range(steps+1):
            s=i*ds; points.append((x,y))
            theta+=s*ds/max(span,1); x+=math.cos(theta)*ds; y+=math.sin(theta)*ds
        points=_fit(points,span,rise)
    elif variant == "sine-wave":
        points=[(-span/2+span*i/480,rise/2*math.sin(4*math.pi*i/480)) for i in range(481)]
    elif variant == "zigzag":
        points=[(-span/2+span*i/8, rise/2 if i%2 else -rise/2) for i in range(9)]
    elif variant == "square-wave":
        points=[]
        for i in range(9):
            x=-span/2+span*i/8; y=rise/2 if i%2 else -rise/2
            points.extend([(x,points[-1][1] if points else y),(x,y)])
    elif variant == "offset-curve":
        base=[(-span/2+span*i/240,rise/4*math.sin(2*math.pi*i/240)) for i in range(241)]
        offset=[(x,y+rise) for x,y in base]
        points=base
        markers=offset
    elif variant == "closed-curve":
        points=[(span/2*math.cos(2*math.pi*i/360),rise/2*math.sin(2*math.pi*i/360)) for i in range(361)]
        closed=True
    elif variant == "lissajous-curve":
        points=[(span/2*math.sin(3*2*math.pi*i/480),rise/2*math.sin(2*2*math.pi*i/480)) for i in range(481)]
        closed=True
    else:
        raise ValueError(f"No dimension-driven curve profile for {variant!r}")

    path = _svg(points, center_x, center_y, scale, close=closed)
    extra = "".join(_marker((center_x+x*scale, center_y-y*scale), 5) for x,y in markers)
    if variant == "offset-curve":
        extra = f'<path d="{_svg(offset, center_x, center_y, scale)}" fill="none" stroke="#ff7a1a" stroke-width="4"/>'
    return path, extra


def _svg(points, cx, cy, scale, close=False):
    coords=[(cx+x*scale,cy-y*scale) for x,y in points]
    path="M"+" L".join(f"{x:.2f} {y:.2f}" for x,y in coords)
    return path+("Z" if close else "")


def _marker(point, radius):
    x,y=point
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" fill="#ff7a1a"/>'
