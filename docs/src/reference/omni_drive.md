# Python API

Import the classes from `omni_drive`:

```python
from omni_drive import (
    Clock, DriveVector, Kalman2d, KalmanRecorder, LidarScan, LivePlot,
    OmniDrive, Point2D, Pose, PoseRecorder, PowerStatus, SensorRecorder,
)
```

Distances are in meters, angles in radians, and times in seconds, unless a description says otherwise.

## OmniDrive

`OmniDrive()` connects to the robot. Each call returns the same object until you call `close()`.

### Movement

| Method | Description |
| --- | --- |
| `await drive_for(duration, vector)` | Drives with `vector` for `duration` seconds, then stops. It also stops after an error and after an [interrupt](../guides/safety.md#drive-inside-async-with-robot). |
| `await pause_for(duration)` | Stops and waits for `duration` seconds. |
| `set_vector(vector)` | Sets a new `DriveVector` and returns at once. The robot follows it until the next command. |
| `stop()` | Stops the robot. |
| `async with robot:` | Stops the robot when the block ends, also after an error and after an interrupt. |
| `with robot.batch():` | Sends changes of several wheel speeds together when the block ends. |

These attributes control the direction and the wheels:

| Attribute | Type | Description |
| --- | --- | --- |
| `field_centric` | `bool` | `True` (default): `heading` is relative to the room. `False`: relative to the front of the robot. |
| `wheel_1`, `wheel_2`, `wheel_3` | wheel | Set `speed` from −1 to 1, for example `robot.wheel_1.speed = 0.2`. Values outside the range are limited. |

`wheel_1.speed` is the speed that you set, not the measured speed. After a vector command, it is 0.

### Measurements

Each attribute returns the latest value. The last column is the value before the first message from the
robot.

| Attribute | Type | Description | Before data |
| --- | --- | --- | --- |
| `pose` | `Pose` | position and yaw from the wheels, relative to the last `reset_pose()` | `Pose(0, 0, 0)` |
| `imu_yaw` | `float` | yaw from the gyroscope, −π to π, relative to the last `reset_pose()` | `0.0` |
| `tof_left`, `tof_front`, `tof_right` | sensor | time-of-flight sensors | `inf` |
| `us_left`, `us_front`, `us_right` | sensor | ultrasonic sensors | `inf` |
| `ultrasonic_sensors` | `tuple` | the three ultrasonic sensors: left, front, right | |
| `lidar` | `LidarScan` | latest scan | empty scan |
| `power` | `PowerStatus` | battery | zeros |
| `pose_epoch` | `int` | number of `reset_pose()` calls; lets your code detect a new origin | `0` |

### Other methods

| Method | Description |
| --- | --- |
| `reset_pose()` | Makes the current position and yaw the origin of `pose` and `imu_yaw`. Before the first message, it sets no origin. |
| `print_status()` | Prints the battery, the pose, the wheel speeds, and the distance sensors, or `[Status] No telemetry received.` before the first message. |
| `close()` | Stops the robot and disconnects. Python calls it when the kernel shuts down. |

## DriveVector

`DriveVector(velocity, heading, omega=0.0)` is a movement command.

| Attribute | Type | Description |
| --- | --- | --- |
| `velocity` | `float` | speed as a fraction of full speed, limited to −1 to 1 |
| `heading` | `float` | direction of travel: 0 is forward, π/2 is left |
| `omega` | `float` | turn rate as a fraction of the fastest turn, limited to −1 to 1; positive is left |
| `vx`, `vy` | `float` | forward and left parts of the velocity (read-only) |

`DriveVector.zero()` returns a vector for standing still.

## Distance sensors

`robot.tof_*` and `robot.us_*` have the same interface:

| Member | Description |
| --- | --- |
| `distance` | Distance from the sensor to the obstacle, at least 0. It is `math.inf` without a reading. |
| `await wait_for(condition, polling_interval=0.02)` | Calls `condition(distance)` every `polling_interval` seconds until it returns true, then returns that distance. It has no time limit. |

The ToF sensors correct `distance` for the angle of the robot, as described in
[Readings after a turn](../guides/sensors.md#readings-after-a-turn).

## LidarScan

`robot.lidar` returns a `LidarScan`. Its angles are relative to the front of the robot, except for the
three beams.

| Attribute | Type | Description |
| --- | --- | --- |
| `beam_left`, `beam_front`, `beam_right` | `float` | averaged distance in a direction that stays fixed in the room; `inf` without enough points |
| `point_cloud` | array, N×2 | x and y of each point, from the center of the robot |
| `polar` | array, N×2 | distance and angle of each point |
| `points` | `list[Point2D]` | the same points in **millimeters** |
| `timestamp` | `float` | time of the scan on the clock of `time.monotonic()` |
| `yaw` | `float` | `imu_yaw` when you read the scan |

The beams and the distances in `polar` are 8 cm shorter than the distance from the center. They start
where the ToF sensors are, so you can compare the two.

## Pose

`Pose(x=0.0, y=0.0, yaw=0.0)` is a position and a direction. You can unpack it: `x, y, yaw = robot.pose`.

`pose.relative_to(origin)` returns the pose in the frame of another pose.
[Frames and units](../concepts/frames.md#position-of-one-pose-relative-to-another) shows an example.

## Point2D

`Point2D(x, y)` is a named tuple. `LidarScan.points` and the data of `PoseRecorder` contain such points.

## PowerStatus

`robot.power` returns a `PowerStatus`. You can unpack it:
`voltage, percentage, is_critical = robot.power`.

| Attribute | Type | Description |
| --- | --- | --- |
| `voltage` | `float` | battery voltage in volts |
| `percentage` | `float` | charge from 0 to 100, estimated from the voltage |
| `is_critical` | `bool` | `True` below 13.0 V |

## Clock

`Clock(*, period=0.1, duration=math.inf)` runs loops at a fixed rate. `async for t in clock` gives the
seconds since the start, beginning with `0.0`.

* Several loops and recorders can share one clock. They receive the same ticks.
* A loop that is slower than the clock skips ticks.
* A loop ends without an error when the duration is over, after `clock.stop()`, after an interrupt, and when
  `asyncio.timeout` expires. If the loop body contains an `await`, an interrupt can also raise
  `CancelledError`.
* You can use a finished clock again. It starts from `0.0`.

`Clock` raises `ValueError` if `period` is not positive.

## Recorders

A recorder reads its channels at each tick of a clock. A channel is a keyword argument with a function
that takes no arguments.

| Class | Channels return | `data` |
| --- | --- | --- |
| `SensorRecorder` | a number | `dict` of lists, one per channel, and the time in `"t"` |
| `PoseRecorder` | `(x, y)` | `dict` of lists of `Point2D`, one per channel |
| `KalmanRecorder` | `(x, y)` | same as `PoseRecorder` |

All three accept these arguments:

| Argument | Description |
| --- | --- |
| `clock` | The clock to follow. Without it, the recorder takes ten samples per second until you stop it. |
| `title` | Title of the plot. |
| `styles` | `dict` from a channel name to `"line"`, `"scatter"`, `"line+scatter"`, or `"dashed"`. |
| `labels` | `dict` from a channel name to its name in the legend. |

Two arguments belong to one class only:

* `y_label` in `SensorRecorder` is the label of the vertical axis.
* `filters` in `KalmanRecorder` is a list of `Kalman2d` objects, and it is required. The recorder calls
  `step()` once per tick on each of them, then reads the channels.

These methods control a recorder:

| Method | Description |
| --- | --- |
| `start()` | Starts recording and returns the recorder. A second start adds samples to the same `data`. Raises `RuntimeError` if the recorder is already running. `LivePlot` calls `start()` for you. |
| `stop()` | Stops recording and returns `data`. |
| `record(t)` | Takes one sample at the time `t`. Use it in your own loop instead of `start()`. |

A recorder stores `inf` as `NaN`. If a loop shares its clock and the loop body contains no `await`, the
recorder reads the values after the body has run.

## LivePlot

`LivePlot(*recorders)` draws recorders in a notebook.

| Use | Description |
| --- | --- |
| `async with LivePlot(rec):` | Shows the plot, starts the recorders, and stops both when the block ends. |
| `show()` | Shows the plot and starts the recorders that are not running. |
| `stop()` | Stops the recorders and leaves a static copy of the plot in the notebook. |

During a run, the plot shows the last 1000 samples of each recorder. A `SensorRecorder` without a duration
shows the last 30 seconds. The static copy and `data` contain all samples.

## Kalman2d

`Kalman2d(robot, *, z, Q, R, H, gate=16.0)` estimates the x and y position of the robot.
[Estimate the position](../guides/kalman.md#create-the-filter) describes the arguments, and
[The Kalman filter](../concepts/kalman.md#two-dimensions) describes the equations.

| Member | Description |
| --- | --- |
| `state` | The estimate `(x, y)`. Reading it does not change the filter. |
| `P` | Covariance of the estimate, a 2×2 array. |
| `step()` | Reads the odometry and the sensors, predicts, corrects, and returns `(x, y)`. After `robot.reset_pose()`, it first resets the filter. |
| `predict(displacement)` | Moves the estimate by `[dx, dy]` and adds `Q` to `P`. |
| `update(measurements=None)` | Corrects the estimate. Without an argument, it calls the functions in `z`. Returns `False` if it uses no measurement. |
| `reset()` | Sets the estimate to (0, 0) and `P` to `Q`. |

Call `step()` once per tick. If you use `predict` and `update` yourself, do not call `step()` as well.
