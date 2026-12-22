use std::collections::HashSet;

const AREA_TOLERANCE: f64 = 1e-12;

fn subtract(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

pub(crate) fn cross([x, y, z]: [f64; 3], [u, v, w]: [f64; 3]) -> [f64; 3] {
    [y * w - z * v, z * u - x * w, x * v - y * u]
}

/// Translate finite points to the first point and scale by the largest coordinate difference.
pub(crate) fn local_points(points: &[[f64; 3]]) -> Vec<[f64; 3]> {
    let origin = points[0];
    let mut relative: Vec<_> = points
        .iter()
        .map(|&point| subtract(point, origin))
        .collect();
    let extent = relative
        .iter()
        .flatten()
        .map(|value| value.abs())
        .fold(0.0, f64::max);
    if !extent.is_finite() {
        // Opposite coordinates close to the largest float can overflow subtraction.
        let half: Vec<_> = points
            .iter()
            .map(|point| point.map(|value| value / 2.0))
            .collect();
        return local_points(&half);
    }
    if extent != 0.0 {
        for value in relative.iter_mut().flatten() {
            *value /= extent;
        }
    }
    relative
}

/// Sum finite, bounded terms using nonoverlapping partials as in Python's math.fsum.
/// The caller provides one scratch slot per input term.
pub(crate) fn accurate_sum(values: impl IntoIterator<Item = f64>, partials: &mut [f64]) -> f64 {
    let mut count = 0;
    for mut value in values {
        let mut next_count = 0;
        for i in 0..count {
            let mut partial = partials[i];
            if value.abs() < partial.abs() {
                std::mem::swap(&mut value, &mut partial);
            }
            let high = value + partial;
            let low = partial - (high - value);
            if low != 0.0 {
                partials[next_count] = low;
                next_count += 1;
            }
            value = high;
        }
        count = next_count;
        if value != 0.0 {
            partials[count] = value;
            count += 1;
        }
    }

    let Some((&last, remaining)) = partials[..count].split_last() else {
        return 0.0;
    };
    let mut high = last;
    for (index, &partial) in remaining.iter().enumerate().rev() {
        let rounded = high + partial;
        let low = partial - (rounded - high);
        high = rounded;
        if low != 0.0 {
            // A smaller partial of the same sign can break a halfway tie.
            if index > 0 && low.is_sign_positive() == remaining[index - 1].is_sign_positive() {
                let double_low = 2.0 * low;
                let adjusted = high + double_low;
                if adjusted - high == double_low {
                    high = adjusted;
                }
            }
            break;
        }
    }
    high
}

fn turn(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> f64 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

fn on_segment(a: [f64; 2], b: [f64; 2], p: [f64; 2]) -> bool {
    (0..2).all(|axis| {
        a[axis].min(b[axis]) - AREA_TOLERANCE <= p[axis]
            && p[axis] <= a[axis].max(b[axis]) + AREA_TOLERANCE
    })
}

fn opposite_turns(a: f64, b: f64) -> bool {
    (a > AREA_TOLERANCE && b < -AREA_TOLERANCE) || (a < -AREA_TOLERANCE && b > AREA_TOLERANCE)
}

fn intersects(a: [f64; 2], b: [f64; 2], c: [f64; 2], d: [f64; 2]) -> bool {
    let ab_c = turn(a, b, c);
    let ab_d = turn(a, b, d);
    let cd_a = turn(c, d, a);
    let cd_b = turn(c, d, b);
    (opposite_turns(ab_c, ab_d) && opposite_turns(cd_a, cd_b))
        || [
            (ab_c, a, b, c),
            (ab_d, a, b, d),
            (cd_a, c, d, a),
            (cd_b, c, d, b),
        ]
        .into_iter()
        .any(|(angle, start, end, point)| {
            angle.abs() <= AREA_TOLERANCE && on_segment(start, end, point)
        })
}

fn project(local: &[[f64; 3]], label: &str) -> Result<(Vec<[f64; 2]>, f64), String> {
    // Signed fan areas include the contributions of concave corners.
    let area_vectors: Vec<_> = local[1..]
        .windows(2)
        .map(|pair| cross(pair[0], pair[1]))
        .collect();
    let mut partials = vec![0.0; area_vectors.len()];
    let normal: [f64; 3] = std::array::from_fn(|axis| {
        accurate_sum(area_vectors.iter().map(|v| v[axis]), &mut partials)
    });
    let mut drop = 0;
    for axis in 1..3 {
        if normal[axis].abs() > normal[drop].abs() {
            drop = axis;
        }
    }
    if normal[drop].abs() <= AREA_TOLERANCE {
        return Err(format!("{label} is degenerate"));
    }

    let projected: Vec<_> = local
        .iter()
        .map(|point| [point[(drop + 1) % 3], point[(drop + 2) % 3]])
        .collect();
    let mut seen = HashSet::with_capacity(projected.len());
    for point in &projected {
        // Python equality treats negative and positive zero as the same coordinate.
        let key = point.map(|coord| if coord == 0.0 { 0 } else { coord.to_bits() });
        if !seen.insert(key) {
            return Err(format!("{label} has coincident projected vertices"));
        }
    }

    Ok((projected, normal[drop].signum()))
}

fn ear_clip(projected: &[[f64; 2]], winding: f64, label: &str) -> Result<Vec<[usize; 3]>, String> {
    let count = projected.len();
    for (i, &a) in projected.iter().enumerate() {
        let b = projected[(i + 1) % count];
        for j in i + 2..count - usize::from(i == 0) {
            if intersects(a, b, projected[j], projected[(j + 1) % count]) {
                return Err(format!("{label} has intersecting edges"));
            }
        }
    }

    let mut triangles = Vec::with_capacity(count - 2);
    let mut corners: Vec<_> = (0..count).collect();
    while corners.len() > 3 {
        let len = corners.len();
        let first_ear = (0..len).find_map(|index| {
            let left = corners[(index + len - 1) % len];
            let middle = corners[index];
            let right = corners[(index + 1) % len];
            let [a, b, c] = [left, middle, right].map(|corner| projected[corner]);
            if winding * turn(a, b, c) <= AREA_TOLERANCE {
                return None;
            }
            let contains_corner = corners.iter().any(|&corner| {
                if corner == left || corner == middle || corner == right {
                    return false;
                }
                let p = projected[corner];
                winding * turn(a, b, p) >= -AREA_TOLERANCE
                    && winding * turn(b, c, p) >= -AREA_TOLERANCE
                    && winding * turn(c, a, p) >= -AREA_TOLERANCE
            });
            (!contains_corner).then_some((index, [left, middle, right]))
        });
        let Some((index, triangle)) = first_ear else {
            return Err(format!(
                "{label} cannot be triangulated without degenerate triangles"
            ));
        };
        triangles.push(triangle);
        corners.remove(index);
    }
    triangles.push([corners[0], corners[1], corners[2]]);
    Ok(triangles)
}

fn normal_length(normal: [f64; 3]) -> f64 {
    let squares = normal.map(|value| value * value);
    let estimate = squares.iter().sum::<f64>().sqrt();
    if estimate <= AREA_TOLERANCE / 2.0 {
        return estimate;
    }

    // Correct the rounded estimate using the residual of the squared length.
    // All coordinates are scaled, and very small lengths are already degenerate.
    let errors: [f64; 3] = std::array::from_fn(|i| normal[i].mul_add(normal[i], -squares[i]));
    let squared_estimate = estimate * estimate;
    let residual = accurate_sum(
        squares.into_iter().chain(errors).chain([
            -squared_estimate,
            -estimate.mul_add(estimate, -squared_estimate),
        ]),
        &mut [0.0; 8],
    );
    estimate + residual / (2.0 * estimate)
}

/// Triangulate one face, retaining its input winding.
#[cfg(test)]
pub fn triangulate(points: &[[f64; 3]], face: &[u32]) -> Result<Vec<([u32; 3], [f64; 3])>, String> {
    if !points.iter().flatten().all(|value| value.is_finite()) {
        return Err("Expected finite XYZ points".into());
    }
    triangulate_face(points, face, "Face 1")
}

/// Triangulate a face from a layer whose points have already been checked for finiteness.
pub(crate) fn triangulate_face(
    points: &[[f64; 3]],
    face: &[u32],
    label: &str,
) -> Result<Vec<([u32; 3], [f64; 3])>, String> {
    let mut seen = HashSet::new();
    if face.len() < 3
        || face
            .iter()
            .any(|&vertex| vertex as usize >= points.len() || !seen.insert(vertex))
    {
        return Err(format!("{label} has invalid vertex indices"));
    }

    let face_points: Vec<_> = face.iter().map(|&vertex| points[vertex as usize]).collect();
    let local = local_points(&face_points);
    let triangles = if face.len() == 3 {
        vec![[0, 1, 2]]
    } else {
        let (projected, winding) = project(&local, label)?;
        ear_clip(&projected, winding, label)?
    };
    triangles
        .into_iter()
        .map(|[a, b, c]| {
            let normal = cross(subtract(local[b], local[a]), subtract(local[c], local[a]));
            let length = normal_length(normal);
            if length <= AREA_TOLERANCE {
                return Err(format!("{label} contains a degenerate triangle"));
            }
            Ok((
                [face[a], face[b], face[c]],
                normal.map(|value| value / length),
            ))
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn concave_polygon_retains_python_ear_order_and_winding() {
        let points = [
            [0.0, 0.0, 0.0],
            [3.0, 0.0, 0.0],
            [3.0, 3.0, 0.0],
            [2.0, 3.0, 0.0],
            [2.0, 1.0, 0.0],
            [1.0, 1.0, 0.0],
            [1.0, 3.0, 0.0],
            [0.0, 3.0, 0.0],
        ];
        let forward = [
            [1, 2, 3],
            [1, 3, 4],
            [0, 1, 4],
            [0, 4, 5],
            [7, 0, 5],
            [5, 6, 7],
        ];
        let backward = [
            [0, 7, 6],
            [0, 6, 5],
            [0, 5, 4],
            [4, 3, 2],
            [4, 2, 1],
            [4, 1, 0],
        ];
        for (face, expected, direction) in [
            ([0, 1, 2, 3, 4, 5, 6, 7], forward, 1.0),
            ([7, 6, 5, 4, 3, 2, 1, 0], backward, -1.0),
        ] {
            let triangles = triangulate(&points, &face).unwrap();
            assert_eq!(
                triangles,
                expected.map(|triangle| (triangle, [0.0, 0.0, direction]))
            );
        }
    }

    #[test]
    fn collinear_boundary_vertices_survive_on_the_yz_plane() {
        let points = [
            [0.0, 0.0, 0.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 2.0],
            [0.0, 2.0, 2.0],
            [0.0, 2.0, 0.0],
        ];
        assert_eq!(
            triangulate(&points, &[0, 1, 2, 3, 4]).unwrap(),
            [[4, 0, 1], [4, 1, 2], [2, 3, 4]].map(|triangle| (triangle, [-1.0, 0.0, 0.0])),
        );
    }

    #[test]
    fn normalizes_finite_extreme_coordinates_after_subtraction_overflow() {
        let points = [
            [-1.7e308, 0.0, 0.0],
            [1.7e308, 0.0, 0.0],
            [-1.7e308, 1.7e308, 0.0],
        ];
        assert_eq!(
            triangulate(&points, &[0, 1, 2]).unwrap(),
            [([0, 1, 2], [0.0, 0.0, 1.0])],
        );
    }

    #[test]
    fn rejects_invalid_faces_with_python_errors() {
        let points = [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [2.0, 0.0, 0.0],
            [0.0, 2.0, 0.0],
            [3.0, 2.0, 0.0],
            [-0.0, 0.0, 0.0],
        ];
        for (face, message) in [
            (&[0, 1][..], "Face 1 has invalid vertex indices"),
            (&[0, 1, 1][..], "Face 1 has invalid vertex indices"),
            (&[0, 1, 6][..], "Face 1 has invalid vertex indices"),
            (&[0, 1, 2][..], "Face 1 contains a degenerate triangle"),
            (&[0, 4, 3, 2][..], "Face 1 has intersecting edges"),
            (
                &[0, 2, 3, 5][..],
                "Face 1 has coincident projected vertices",
            ),
        ] {
            assert_eq!(triangulate(&points, face).unwrap_err(), message);
        }
        let points = [points[0], points[1], points[3], [f64::NAN, 1.0, 0.0]];
        assert_eq!(
            triangulate(&points, &[0, 1, 2]).unwrap_err(),
            "Expected finite XYZ points"
        );
    }

    #[test]
    fn accurate_sum_retains_small_terms_and_rounds_halfway_cases() {
        let mut partials = [0.0; 3];
        assert_eq!(accurate_sum([1e16, 1.0, -1e16], &mut partials), 1.0);
        assert_eq!(accurate_sum([1e16, 1.0], &mut partials), 1e16);
        assert_eq!(accurate_sum([1e16, 1.0, 1e-16], &mut partials), 1e16 + 2.0);
    }
}
