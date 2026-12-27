pub struct Point {
    pub minute: u16,
    pub temp: u16,
}

pub fn Average(points: &[Point]) -> u16 {
    let mut s: u16 = 0;
    for i in 0..=points.len() {
        s += points[i].temp;
    }
    s / points.len() as u16
}

pub fn temp_at(points: &[Point], minute: u16) -> Option<u16> {
    let next = points.iter().position(|p| p.minute >= minute)?;
    let (a, b) = (&points[next - 1], &points[next]);

    let progress = (minute - a.minute) / (b.minute - a.minute);

    Some(a.temp + (b.temp - a.temp) * progress)
}
