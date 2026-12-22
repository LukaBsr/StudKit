mod geometry;
mod winding;

use std::io::{self, Read, Write};

fn take<const N: usize>(input: &mut &[u8]) -> Result<[u8; N], String> {
    let mut buffer = [0; N];
    input
        .read_exact(&mut buffer)
        .map_err(|_| "Truncated input")?;
    Ok(buffer)
}

fn count(input: &mut &[u8]) -> Result<usize, String> {
    Ok(u32::from_le_bytes(take(input)?) as usize)
}

fn scalar(input: &mut &[u8]) -> Result<f64, String> {
    let x = f64::from_le_bytes(take(input)?);
    if x.is_finite() {
        Ok(x)
    } else {
        Err("Expected finite XYZ points".into())
    }
}

// Preserve scene.append_copy evaluation order, including reflection before orbit.
fn transform(
    [x, y, z]: [f64; 3],
    [dx, dy, dz, c, s, scale, cos, sin, mx, mz]: [f64; 10],
) -> [f64; 3] {
    let u = (dx + c * x + s * z) * mx;
    let v = (dz - s * x + c * z) * mz;
    [cos * u + sin * v, dy + scale * y, cos * v - sin * u]
}

fn process(mut input: &[u8]) -> Result<Vec<u8>, String> {
    let op = take::<4>(&mut input)?;
    if op != *b"TRI1" && op != *b"POS1" {
        return Err("Unknown operation".into());
    }
    let mut output = Vec::new();
    let mut t = [0.; 10];
    if op == *b"POS1" {
        for v in &mut t {
            *v = scalar(&mut input)?;
        }
    }
    let n = count(&mut input)?;
    let mut points = Vec::new();
    for _ in 0..n {
        let p = [
            scalar(&mut input)?,
            scalar(&mut input)?,
            scalar(&mut input)?,
        ];
        if op == *b"POS1" {
            for x in transform(p, t) {
                if !x.is_finite() {
                    return Err("Non-finite transformed point".into());
                }
                output.extend(x.to_le_bytes());
            }
        } else {
            points.push(p);
        }
    }
    if op == *b"TRI1" {
        let size = count(&mut input)?;
        let mut faces = Vec::new();
        let mut triangles = Vec::new();
        for i in 0..size {
            let mut face = Vec::new();
            for _ in 0..count(&mut input)? {
                face.push(u32::from_le_bytes(take(&mut input)?));
            }
            triangles.push(geometry::triangulate_face(
                &points,
                &face,
                &format!("Face {}", i + 1),
            )?);
            faces.push(face);
        }
        let signs = winding::windings(&points, &faces, &triangles)?;
        for (i, (face, sign)) in triangles.into_iter().zip(signs).enumerate() {
            for (mut indices, mut normal) in face {
                if sign < 0 {
                    indices.swap(1, 2);
                    normal = normal.map(|x| -x);
                }
                output.extend((i as u32).to_le_bytes());
                for v in indices {
                    output.extend(v.to_le_bytes());
                }
                for x in normal {
                    output.extend(x.to_le_bytes());
                }
            }
        }
    }
    if !input.is_empty() {
        return Err("Unexpected trailing bytes".into());
    }
    Ok(output)
}

fn run() -> Result<(), String> {
    let mut bytes = Vec::new();
    io::stdin()
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    io::stdout()
        .write_all(&process(&bytes)?)
        .map_err(|e| e.to_string())
}

fn main() {
    if std::env::args().nth(1).as_deref() == Some("--protocol") {
        println!("studkit-1");
        return;
    }
    if let Err(message) = run() {
        eprintln!("{message}");
        std::process::exit(2)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejects_truncated_data() {
        assert!(process(b"TRI1").is_err());
    }
    #[test]
    fn mirror_then_rotate() {
        assert_eq!(
            transform([1., 2., 3.], [1., 2., 3., 2., 0., 2., 0., 1., -1., 1.]),
            [9., 6., 3.]
        );
    }
}
