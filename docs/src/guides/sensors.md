# Read the sensors

The robot has six distance sensors, a LiDAR, a gyroscope, and wheel encoders. You read all of them as
properties of `robot`. Each property returns the latest value at once.

Connect in one cell:

```python
import asyncio
import math

import numpy as np
from omni_drive import Clock, DriveVector, OmniDrive

robot = OmniDrive()
```

Read the sensors in the next cell:

```python
print(robot.tof_front.distance)     # 0.412
print(robot.lidar.beam_front)       # 0.405
print(math.degrees(robot.imu_yaw))  # 0.3
```

Distances are in meters and angles in radians.

## Distance sensors

Each direction has two sensors:

| Direction | Time-of-flight (ToF), infrared laser | Ultrasonic (US) |
| --- | --- | --- |
| left | `robot.tof_left` | `robot.us_left` |
| front | `robot.tof_front` | `robot.us_front` |
| right | `robot.tof_right` | `robot.us_right` |

The lab notebook calls the ToF sensors *infrared (IR)*.

A ToF sensor has a narrow beam. Its readings are unreliable for black or shiny surfaces, in sunlight, and
beyond its range. An ultrasonic sensor has a wide beam and a longer range, but it is slower. Soft surfaces and
walls at an angle can return no echo or a false one.

The firmware adds noise to both types on purpose, so that the filters in the lab have something to correct.
[Robot specifications](../reference/robot.md#sensors) lists the range, the rate, and the noise of each
sensor.

### Handle missing readings

`distance` is `math.inf` when there is no reading. The comparison `distance < 0.2` is then false, but this
does not prove that the path is free. Before you calculate with a reading, check it:

```python
distance = robot.tof_front.distance

if math.isfinite(distance):
    print(f"{distance:.2f} m")
else:
    print("No reading")
```

### Take the median of several readings

While the robot stands still, the median of several readings removes most of the noise and ignores single
false echoes:

```python
readings = []
async for t in Clock(duration=1, period=0.05):
    readings.append(robot.tof_front.distance)

print(f"{np.median(readings):.3f} m")
```

### Wait for a distance

`wait_for` returns the first reading that meets a condition:

```python
robot.reset_pose()

async with robot, asyncio.timeout(10):
    robot.set_vector(DriveVector(velocity=0.2, heading=0))
    distance = await robot.us_front.wait_for(lambda d: d < 0.3)

print(f"Stopped at {distance:.2f} m")
```

`asyncio.timeout(10)` raises `TimeoutError` if no reading is below 30 cm within ten seconds. Without it,
`wait_for` has no time limit. A single false echo can also meet the condition, so the robot sometimes stops too
early.

## LiDAR

The LiDAR scans a horizontal plane ten times per second. Three beams give the distance in the main
directions:

```python
print(robot.lidar.beam_left, robot.lidar.beam_front, robot.lidar.beam_right)
```

Each beam is an average over a sector of about 18°. It is much less noisy than the other sensors, so the lab
notebook uses it as the reference. If the sector contains too few points, the beam is `math.inf`.

A beam is made for measuring the distance to a wall. An obstacle narrower than the sector, such as a table
leg, changes the average only a little. To find obstacles, use the whole scan:

```python
scan = robot.lidar

points = scan.point_cloud  # x and y in meters, one row per point
r, theta = scan.polar.T    # distance in meters, direction in radians

nearest = np.argmin(r)
print(f"Nearest point: {r[nearest]:.2f} m at {math.degrees(theta[nearest]):.0f}°")
```

* Read `robot.lidar` once and keep the result, as in the example. Each access returns the latest scan, so
  two accesses can return different scans.
* `point_cloud` is relative to the center of the robot. The distances in `polar` and the beams are 8 cm
  shorter, because they start where the ToF sensors are.
* The LiDAR sees 240° around the front. It has no points behind the robot.

## Readings after a turn

The sensors react differently when the robot turns:

| Reading | Effect of a turn |
| --- | --- |
| `us_*` | The direction turns with the robot. |
| `lidar.beam_*` | The direction stays fixed in the room, as at the last `reset_pose()`. |
| `tof_*` | The direction turns with the robot, and the library corrects the distance for the angle. |

* The ToF correction assumes a flat wall that was square to the sensor at the last `reset_pose()`. After
  a turn of 90° or more, `distance` is `math.inf`.
* After a turn of more than about 30°, one side beam of the LiDAR leaves the field of view and becomes
  `math.inf`. A left turn loses `beam_right`, and a right turn loses `beam_left`.

Before you measure, put the robot parallel to the walls and call `robot.reset_pose()`.

## Pose and gyroscope

`robot.pose` comes from the wheel encoders, and `robot.imu_yaw` from the gyroscope. `reset_pose()` sets both
to zero:

```python
robot.reset_pose()

x, y, yaw = robot.pose
print(f"{x:.3f} m, {y:.3f} m, {math.degrees(yaw):.1f}°")
print(f"{math.degrees(robot.imu_yaw):.1f}°")
```

[Odometry and drift](../concepts/odometry.md) explains why the pose becomes less accurate as the robot
drives.

## Battery

```python
voltage, percentage, is_critical = robot.power
print(f"{voltage:.1f} V, {percentage:.0f}%")
```

If `is_critical` is true, charge the battery before you continue.

## Wait for the first data

Right after `OmniDrive()`, no data has arrived yet, and the sensors return `math.inf` or zero. If you connect
and measure in the same cell, wait for the first message of the ESP32 and the first LiDAR scan:

```python
while robot.power.voltage == 0 or not robot.lidar.points:
    await asyncio.sleep(0.05)
```
