WHEELS = "".join(
    f'<rect x="246" y="86" width="28" height="28" rx="3" transform="rotate({angle} 260 180)"/>'
    for angle in (-60, 60, 180)
)
ROBOT = (
    '<circle cx="260" cy="180" r="80" fill="none" stroke="#64748b" stroke-width="4"/>'
    f'<g fill="#3b82f6">{WHEELS}</g>'
)
ICON = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="160 74 200 200">{ROBOT}</svg>'


def label(x: int, y: int, *lines: str) -> str:
    return "".join(f'<text x="{x}" y="{y + 20 * i}">{line}</text>' for i, line in enumerate(lines))


def distance(meters: float) -> str:
    return f"{meters * 100:.0f} cm" if 0 < meters < float("inf") else "no reading"


def drawing(telemetry) -> str:
    labels = ""
    if telemetry:
        tof, ultrasonic = telemetry.tof_sensors, telemetry.ultrasonic_sensors
        speeds = telemetry.diagnostics.actual_speeds
        for x, y, side in ((80, 176, "left_m"), (260, 40, "front_m"), (440, 176, "right_m")):
            near, far = distance(getattr(tof, side)), distance(getattr(ultrasonic, side))
            labels += label(x, y, f"ToF {near}", f"Ultrasonic {far}")
        for x, y, number in ((105, 100, 1), (260, 305, 2), (415, 100, 3)):
            speed = getattr(speeds, f"wheel_{number}")
            labels += label(x, y, f"Wheel {number}", f"{speed:.2f} rad/s")
    return (
        '<svg viewBox="0 0 520 340" role="img" aria-label="Robot seen from above">'
        f'{ROBOT}<g fill="currentColor" font-size="15" text-anchor="middle">{labels}</g></svg>'
    )
