"""Drop triangles that lie completely inside other solid parts of a mesh.

A triangle goes only if convex solids cover all of it. Each solid is a closed,
connected piece of the Stone layer, tested exactly as an intersection of half
spaces. Such a triangle is inside the union of solids, so the visible boundary
of that union stays complete, even when solids hide each other's faces.
"""

# Far above rounding at scenery scale and far below the float32 steps of a GLB.
_TOLERANCE = 1e-9
# Give up on a triangle cut into more pieces than this and keep it.
_PIECES = 64
_AXES = range(3)


def _components(triangles):
    """Group triangle indices that share vertices, in order of appearance."""
    parent = {}

    def root(vertex):
        while parent.setdefault(vertex, vertex) != vertex:
            parent[vertex] = vertex = parent[parent[vertex]]
        return vertex

    for a, b, c, *_ in triangles:
        parent[root(b)] = root(a)
        parent[root(c)] = root(a)
    result = {}
    for index, triangle in enumerate(triangles):
        result.setdefault(root(triangle[0]), []).append(index)
    return list(result.values())


def _is_closed(triangles):
    """Require every directed edge once, with its reverse."""
    edges = [edge for a, b, c, *_ in triangles for edge in ((a, b), (b, c), (c, a))]
    known = set(edges)
    return len(known) == len(edges) and all((b, a) in known for a, b in edges)


def _box(points):
    axes = list(zip(*points))
    return [min(axis) for axis in axes], [max(axis) for axis in axes]


def _overlap(a, b):
    (ax, ay, az), (au, av, aw) = a
    (bx, by, bz), (bu, bv, bw) = b
    e = _TOLERANCE
    return (
        ax <= bu + e
        and bx <= au + e
        and ay <= bv + e
        and by <= av + e
        and az <= bw + e
        and bz <= aw + e
    )


def _planes(points, triangles):
    """Return the outward planes of a convex piece, or None if it is not convex.

    A closed connected surface whose vertices all lie behind every face covers
    the boundary of its convex hull.
    """
    corners = [points[i] for i in {i for t in triangles for i in t[:3]}]
    planes = {}
    for a, _, _, _, (x, y, z) in triangles:
        px, py, pz = points[a]
        offset = x * px + y * py + z * pz
        key = tuple(round(value, 12) for value in (x, y, z, offset))
        if key in planes:
            continue
        if any(x * u + y * v + z * w - offset > _TOLERANCE for u, v, w in corners):
            return None
        planes[key] = x, y, z, offset
    return list(planes.values())


def _outside(polygon, normal, planes):
    """Return the parts of a convex polygon that a convex solid does not cover.

    A face lying on the solid's surface is covered only if it faces the solid.
    Two equal faces pointing the same way are both visible, so both stay. A
    missing normal means that the back can be visible too.
    """
    result, inside = [], polygon
    for x, y, z, offset in planes:
        sides = [x * u + y * v + z * w - offset for u, v, w in inside]
        low, high = min(sides), max(sides)
        if low >= -_TOLERANCE:
            if high > _TOLERANCE or not normal:
                return [polygon]
            u, v, w = normal
            if x * u + y * v + z * w > _TOLERANCE - 1:
                return [polygon]
        elif high > _TOLERANCE:
            front, back = [], []
            for i, (point, side) in enumerate(zip(inside, sides)):
                last = sides[i - 1]
                if min(side, last) < -_TOLERANCE and max(side, last) > _TOLERANCE:
                    t = last / (last - side)
                    cut = tuple(p + t * (q - p) for p, q in zip(inside[i - 1], point))
                    front.append(cut)
                    back.append(cut)
                if side >= -_TOLERANCE:
                    front.append(point)
                if side <= _TOLERANCE:
                    back.append(point)
            result.append(front)
            inside = back
    return result


def _contains(planes, point):
    u, v, w = point
    for x, y, z, offset in planes:
        if x * u + y * v + z * w - offset > 2 * _TOLERANCE:
            return False
    return True


def _is_covered(corners, normal, solids):
    """Cut away what each solid covers, starting with those around the middle."""
    center = [sum(axis) / 3 for axis in zip(*corners)]
    around = [_contains(planes, center) for planes in solids]
    if True not in around:
        return False
    pieces = [corners]
    order = sorted(range(len(solids)), key=lambda index: not around[index])
    for index in order:
        planes = solids[index]
        pieces = [part for p in pieces for part in _outside(p, normal, planes)]
        if not pieces:
            return True
        if len(pieces) > _PIECES:
            return False
    return False


def _keep_bounds(points, triangles, hidden):
    """Take back one hidden triangle for each bound that would change.

    The Studio script finds a model by the bounds of both layers.
    """
    for axis in _AXES:
        for pick in (min, max):
            edges = [pick(points[i][axis] for i in t[:3]) for t in triangles]
            bound = pick(edges)
            touching = [i for i, edge in enumerate(edges) if edge == bound]
            if hidden.issuperset(touching):
                hidden.remove(touching[0])


def trim(meshes):
    """Return prepared meshes without the triangles hidden inside solids.

    Each mesh is handled alone, so its instances keep sharing it. The order of
    the remaining triangles and the bounds of every layer do not change.
    """
    return [_trim_mesh(layers) for layers in meshes]


def _trim_mesh(layers):
    pieces, solids = [], []
    for layer, (points, triangles) in enumerate(layers):
        for indices in _components(triangles):
            faces = [triangles[i] for i in indices]
            box = _box([points[i] for face in faces for i in face[:3]])
            closed = _is_closed(faces)
            pieces.append((layer, indices, box, closed))
            # Glow parts often become glass or are switched off in a game.
            if layer == 0 and closed:
                planes = _planes(points, faces)
                if planes:
                    solids.append((len(pieces), box, planes))
    hidden = [set() for _ in layers]
    for piece, (layer, indices, box, closed) in enumerate(pieces, 1):
        points, triangles = layers[layer]
        # A convex solid never covers its own faces.
        near = [
            (other, planes)
            for owner, other, planes in solids
            if owner != piece and _overlap(box, other)
        ]
        for index in indices:
            a, b, c, _, normal = triangles[index]
            corners = [points[a], points[b], points[c]]
            bounds = _box(corners)
            planes = [solid for other, solid in near if _overlap(bounds, other)]
            if _is_covered(corners, normal if closed else None, planes):
                hidden[layer].add(index)
    result = []
    for (points, triangles), drop in zip(layers, hidden):
        if drop:
            _keep_bounds(points, triangles, drop)
        kept = [t for i, t in enumerate(triangles) if i not in drop]
        result.append((points, kept))
    return result
