use std::collections::{hash_map::Entry, HashMap};

type Triangle = ([u32; 3], [f64; 3]);
type Edge = (u32, u32);
type EdgeUse = (usize, bool);

struct EdgeUses {
    key: Edge,
    first: EdgeUse,
    second: Option<EdgeUse>,
    non_manifold: bool,
}

pub fn windings(
    points: &[[f64; 3]],
    faces: &[Vec<u32>],
    triangles: &[Vec<Triangle>],
) -> Result<Vec<i8>, String> {
    let mut edge_indices: HashMap<Edge, usize> = HashMap::new();
    let mut edges: Vec<EdgeUses> = Vec::new();
    for (face_index, face) in faces.iter().enumerate() {
        for (&a, &b) in face.iter().zip(face.iter().cycle().skip(1)) {
            let key = (a.min(b), a.max(b));
            let usage = (face_index, a < b);
            match edge_indices.entry(key) {
                Entry::Occupied(entry) => {
                    let edge = &mut edges[*entry.get()];
                    edge.non_manifold |= edge.second.replace(usage).is_some();
                }
                Entry::Vacant(entry) => {
                    entry.insert(edges.len());
                    edges.push(EdgeUses {
                        key,
                        first: usage,
                        second: None,
                        non_manifold: false,
                    });
                }
            }
        }
    }

    let mut neighbors = vec![Vec::new(); faces.len()];
    let mut boundary = vec![false; faces.len()];
    for edge in edges {
        if edge.non_manifold {
            let (a, b) = edge.key;
            return Err(format!("Edge ({a}, {b}) belongs to more than two faces"));
        }
        let (first, dir_first) = edge.first;
        if let Some((second, dir_second)) = edge.second {
            let multiplier = if dir_first == dir_second { -1 } else { 1 };
            neighbors[first].push((second, multiplier));
            neighbors[second].push((first, multiplier));
        } else {
            boundary[first] = true;
        }
    }

    let mut winding = vec![0; faces.len()];
    for seed in 0..faces.len() {
        if winding[seed] != 0 {
            continue;
        }
        winding[seed] = 1;
        let mut component = vec![seed];
        let mut open = false;
        let mut cursor = 0;
        while cursor < component.len() {
            let index = component[cursor];
            cursor += 1;
            open |= boundary[index];
            for &(other, multiplier) in &neighbors[index] {
                let required = winding[index] * multiplier;
                if winding[other] == 0 {
                    winding[other] = required;
                    component.push(other);
                } else if winding[other] != required {
                    return Err(format!(
                        "Faces {} and {} have incompatible winding",
                        index + 1,
                        other + 1
                    ));
                }
            }
        }

        if !open {
            let volume = signed_volume(points, faces, triangles, &component, &winding);
            if volume == 0.0 {
                return Err(format!(
                    "Closed component at face {} has zero volume",
                    seed + 1
                ));
            }
            if volume < 0.0 {
                for index in component {
                    winding[index] *= -1;
                }
            }
        }
    }
    Ok(winding)
}

fn signed_volume(
    points: &[[f64; 3]],
    faces: &[Vec<u32>],
    triangles: &[Vec<Triangle>],
    component: &[usize],
    winding: &[i8],
) -> f64 {
    let mut indices: Vec<_> = component
        .iter()
        .flat_map(|&index| faces[index].iter().copied())
        .collect();
    indices.sort_unstable();
    indices.dedup();
    let origin = points[indices[0] as usize];
    let relative = |index: u32, scale: f64| {
        let point = points[index as usize];
        std::array::from_fn::<_, 3, _>(|axis| point[axis] * scale - origin[axis] * scale)
    };
    let extent = |scale| {
        indices
            .iter()
            .flat_map(|&index| relative(index, scale))
            .map(f64::abs)
            .fold(0.0, f64::max)
    };
    let mut scale = 1.0;
    let mut max_extent = extent(scale);
    if !max_extent.is_finite() {
        // Halving finite coordinates keeps the translated differences finite.
        scale = 0.5;
        max_extent = extent(scale);
    }
    let local: HashMap<_, _> = indices
        .into_iter()
        .map(|index| {
            let point = relative(index, scale);
            let point = if max_extent == 0.0 {
                point
            } else {
                point.map(|coordinate| coordinate / max_extent)
            };
            (index, point)
        })
        .collect();

    accurate_sum(component.iter().flat_map(|&index| {
        let local = &local;
        triangles[index].iter().map(move |&([a, b, c], _)| {
            f64::from(winding[index]) * triple_product(local[&a], local[&b], local[&c])
        })
    }))
}

fn triple_product(a: [f64; 3], b: [f64; 3], c: [f64; 3]) -> f64 {
    let cross = [
        b[1] * c[2] - b[2] * c[1],
        b[2] * c[0] - b[0] * c[2],
        b[0] * c[1] - b[1] * c[0],
    ];
    a[0] * cross[0] + a[1] * cross[1] + a[2] * cross[2]
}

fn accurate_sum(terms: impl Iterator<Item = f64>) -> f64 {
    // Keep the rounding error of each addition as a separate partial sum.
    // The local coordinates bound each input term and keep the sums finite.
    let mut partials: Vec<f64> = Vec::new();
    for mut term in terms {
        let mut retained = 0;
        for index in 0..partials.len() {
            let mut partial = partials[index];
            if term.abs() < partial.abs() {
                std::mem::swap(&mut term, &mut partial);
            }
            let sum = term + partial;
            let error = partial - (sum - term);
            if error != 0.0 {
                partials[retained] = error;
                retained += 1;
            }
            term = sum;
        }
        partials.truncate(retained);
        partials.push(term);
    }

    let mut total = partials.pop().unwrap_or(0.0);
    while let Some(partial) = partials.pop() {
        let next = total + partial;
        let error = partial - (next - total);
        total = next;
        if error != 0.0 {
            // Include the remaining partials when rounding a halfway result.
            if partials
                .last()
                .is_some_and(|last| (error > 0.0) == (*last > 0.0))
            {
                let twice_error = error * 2.0;
                let rounded = total + twice_error;
                if rounded - total == twice_error {
                    total = rounded;
                }
            }
            break;
        }
    }
    total
}

#[cfg(test)]
mod tests {
    use super::*;

    fn triangulated(faces: &[Vec<u32>]) -> Vec<Vec<Triangle>> {
        faces
            .iter()
            .map(|face| {
                face[1..]
                    .windows(2)
                    .map(|edge| ([face[0], edge[0], edge[1]], [0.0; 3]))
                    .collect()
            })
            .collect()
    }

    #[test]
    fn open_components_follow_their_first_face() {
        let faces = vec![vec![0, 1, 2], vec![1, 2, 3], vec![4, 5, 6]];
        assert_eq!(
            windings(&[], &faces, &triangulated(&faces)),
            Ok(vec![1, -1, 1])
        );
    }

    #[test]
    fn inward_tetrahedron_flips_at_extreme_coordinates() {
        let limit = f64::MAX;
        let points = [
            [-limit, -limit, -limit],
            [limit, -limit, -limit],
            [-limit, limit, -limit],
            [-limit, -limit, limit],
        ];
        let faces = vec![vec![0, 1, 2], vec![0, 3, 1], vec![0, 2, 3], vec![1, 3, 2]];
        assert_eq!(
            windings(&points, &faces, &triangulated(&faces)),
            Ok(vec![-1; 4])
        );
    }

    #[test]
    fn reports_non_manifold_edges_in_face_order() {
        let faces = vec![vec![5, 1, 0], vec![0, 5, 1], vec![1, 0, 5]];
        assert_eq!(
            windings(&[], &faces, &triangulated(&faces)),
            Err("Edge (1, 5) belongs to more than two faces".into())
        );
    }

    #[test]
    fn reports_incompatible_winding() {
        let faces = vec![vec![0, 1, 2, 3], vec![0, 1, 3, 2]];
        assert_eq!(
            windings(&[], &faces, &triangulated(&faces)),
            Err("Faces 1 and 2 have incompatible winding".into())
        );
    }

    #[test]
    fn reports_zero_volume_for_closed_component() {
        let points = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]];
        let faces = vec![vec![0, 1, 2], vec![2, 1, 0]];
        assert_eq!(
            windings(&points, &faces, &triangulated(&faces)),
            Err("Closed component at face 1 has zero volume".into())
        );
    }

    #[test]
    fn accurate_sum_retains_small_residuals() {
        assert_eq!(accurate_sum([1.0, 1.0e-20, -1.0].into_iter()), 1.0e-20);
    }
}
