def validate_polygon(points):
    if len(points) < 3:
        raise ValueError("Add at least 3 points before saving.")
    if any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in points):
        raise ValueError("All points must be inside the image.")
    if len(set(map(tuple, points))) != len(points):
        raise ValueError("Remove duplicate points.")
    area = sum(x * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * y
               for i, (x, y) in enumerate(points))
    if abs(area) < 1e-8:
        raise ValueError("The polygon must enclose an area.")

    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])

    def on_segment(a, b, p):
        return (abs(cross(a, b, p)) < 1e-12
                and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
                and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))

    for i, a in enumerate(points):
        b = points[(i+1) % len(points)]
        for j in range(i+1, len(points)):
            if j == i+1 or (i == 0 and j == len(points)-1):
                continue  # Adjacent edges share a vertex by design.
            c, d = points[j], points[(j+1) % len(points)]
            intersects = (cross(a, b, c)*cross(a, b, d) < 0
                          and cross(c, d, a)*cross(c, d, b) < 0)
            if intersects or any((on_segment(a, b, c), on_segment(a, b, d),
                                  on_segment(c, d, a), on_segment(c, d, b))):
                raise ValueError("Polygon edges cross or touch. Move points or use Undo.")

