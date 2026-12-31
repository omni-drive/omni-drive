# Estimate the position with a Kalman filter

`Kalman2d` combines the odometry with the distance sensors to estimate x and y. It does not estimate yaw, so
drive without turning. [The Kalman filter](../concepts/kalman.md) explains the equations.

This guide uses only the front ToF sensor. Adding the other sensors is a task in the lab notebook.

## Prepare the robot

Put the robot about 60 cm in front of a flat wall, with its front parallel to the wall, and connect:

```python
import numpy as np
from bokeh.io import output_notebook
from omni_drive import (
    Clock,
    DriveVector,
    Kalman2d,
    KalmanRecorder,
    LivePlot,
    OmniDrive,
)

output_notebook(hide_banner=True)

robot = OmniDrive()
```

## Measure the starting distance

The filter needs a position, and the sensor measures a distance to the wall. The difference between the
distance at the start and the distance during the run is the position:

```python
robot.reset_pose()

readings = []
async for t in Clock(duration=1, period=0.05):
    readings.append(robot.tof_front.distance)

start = np.median(readings)
```

## Create the filter

```python
kalman = Kalman2d(
    robot,
    z=[lambda: start - robot.tof_front.distance],
    Q=np.diag([1e-6, 1e-6]),
    R=np.diag([1e-4]),
    H=[[1, 0]],
)
```

| Argument | Meaning | Shape for *m* sensors |
| --- | --- | --- |
| `z` | one function per sensor that returns the measured position in meters | *m* |
| `Q` | variance that the odometry adds in each step, in m² | 2×2 |
| `R` | variance of each sensor, in m² | *m*×*m* |
| `H` | one row per sensor: how the measurement changes with x and with y | *m*×2 |

`R=1e-4` is the square of 1 cm, the noise of the ToF sensor. The value of `Q` is an example. To
measure `Q`, compare the odometry with the LiDAR, as in the lab notebook.

The filter starts at (0, 0), so create it after `reset_pose()` and before the robot moves.

## Run and plot the filter

`KalmanRecorder` runs one step of the filter at each tick of the clock and records the result:

```python
clock = Clock(duration=4)

rec = KalmanRecorder(
    clock,
    filters=[kalman],
    title="Odometry and Kalman filter",
    odometry=lambda: (robot.pose.x, robot.pose.y),
    kalman=lambda: kalman.state,
)

async with LivePlot(rec), robot:
    async for t in clock:
        velocity = 0.2 if t < 2 else -0.2
        robot.set_vector(DriveVector(velocity=velocity, heading=0))

print(kalman.state)
```

Reading `kalman.state` does not run the filter. If you plot it with a `PoseRecorder`, the line stays at the
origin, because nothing calls `step()`.

To compare settings, create several filters and pass them all, for example
`filters=[careful, trusting]`, with one channel for each.

## Run the filter in your own loop

If your code reacts to the estimate, call `step()` yourself, once per tick, and leave the filter out of
`KalmanRecorder`:

```python
robot.reset_pose()

async with robot:
    async for t in Clock(duration=5):
        x, y = kalman.step()
        if x > 0.15:
            break
        robot.set_vector(DriveVector(velocity=0.2, heading=0))

print(f"Stopped at {x:.2f} m")
```

After `reset_pose()`, the filter starts again from (0, 0) at the next step. `start` must then be the
distance at the new origin, so measure it again if you moved the robot.

## Problems and causes

| Problem | Cause |
| --- | --- |
| The estimate follows the odometry exactly. | The sensor has no reading, `start` is infinite, or the filter rejects the measurements as outliers. The filter also rejects them if a sign in `H` is wrong. |
| The estimate jumps. | `R` is too small for this sensor, or `Q` is too large. |
| The estimate drifts away in y. | No sensor in `H` measures y. |
| The estimate goes in the wrong direction. | A sign in `H` is wrong, and `Q` or `gate` is so large that the filter accepts the measurement. |

The filter ignores a sensor for one step if its reading is infinite or too far from the prediction. The
`gate` argument sets this limit, as described in [Outliers](../concepts/kalman.md#outliers).
