# Frames and units

Distances, angles, and speeds in `omni_drive` are plain numbers without a unit in their type. This page
defines the units and the directions of x, y, and yaw.

## Units

| Quantity | Unit | Example |
| --- | --- | --- |
| distance, position | meters | `robot.us_front.distance`, `robot.pose.x` |
| angle | radians | `robot.pose.yaw`, `heading` |
| time | seconds | `drive_for(2, ...)`, `Clock(duration=2)` |
| speed, turn rate | fraction of full speed, −1 to 1 | `velocity`, `omega`, `wheel_1.speed` |
| raw LiDAR points | **millimeters** | `robot.lidar.points` |

`robot.lidar.points` is the only value in millimeters. `robot.lidar.point_cloud` contains the same points
in meters.

Convert angles with `math.radians(90)` and `math.degrees(robot.pose.yaw)`. Yaw is always between −π and π,
so a left turn of 190° reads as −170°.

## Axes

![The robot from above: x points forward, y points left, and yaw grows counterclockwise](../assets/robot_axes.svg)

* **x** points forward.
* **y** points left.
* **yaw** grows when the robot turns left (counterclockwise, seen from above).

A `heading` uses the same angles: `0` is forward, π/2 is left, π is backward, and −π/2 is right.

## Wheels

The three wheels are at the same distance from the center:

| Wheel | Position | Angle from the front |
| --- | --- | --- |
| `wheel_1` | front left | 60° |
| `wheel_2` | rear | 180° |
| `wheel_3` | front right | −60° |

A positive speed on all three wheels turns the robot left. You derive the wheel speeds for a given motion
in the first task of the lab notebook.

## Room frame and robot frame

A **frame** is an origin and a set of axes. The same position has different coordinates in different frames.
The library uses two:

* The **robot frame** moves with the robot. Its x axis is always the current front.
* The **room frame** stays on the floor. It is the robot frame at the moment of the last
  `robot.reset_pose()`.

| Value | Frame |
| --- | --- |
| `robot.pose`, `robot.imu_yaw` | room |
| `heading` with `field_centric = True` (the default) | room |
| `robot.lidar.beam_left`, `beam_front`, `beam_right` | room |
| `heading` with `field_centric = False` | robot |
| `robot.lidar.points`, `point_cloud`, `polar` | robot |
| `robot.us_*` | robot |
| `robot.tof_*` | robot, with the distance [corrected for yaw](../guides/sensors.md#readings-after-a-turn) |

Example: after a left turn of 20°, `beam_front` still measures toward the original front, and `us_front`
measures 20° to the left of it.

Call `robot.reset_pose()` at the start of each experiment. Without it, `pose` and `imu_yaw` start when your
code first uses them, so they can have different origins. The library needs a message from the robot to set
the origin, so call `reset_pose()` in a later cell than `OmniDrive()`.

## Position of one pose relative to another

`end.relative_to(start)` gives `end` in the frame of `start`:

```python
import math

from omni_drive import Pose

# 1 m ahead of the origin, facing left
start = Pose(1.0, 0.0, math.radians(90))
# 0.5 m further left
end = Pose(1.0, 0.5, math.radians(90))

print(end.relative_to(start))  # Pose(x=0.500m, y=0.000m, yaw=0.0°)
```

The robot faced left, so a move to the left is a move forward in its own frame.
