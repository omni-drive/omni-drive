# Record and plot data

A **recorder** reads values at a fixed rate while your code drives the robot. `LivePlot` draws the values
while the cell runs.

Run this cell once per notebook:

```python
import math

import pandas as pd
from bokeh.io import output_notebook
from omni_drive import (
    Clock,
    DriveVector,
    LivePlot,
    OmniDrive,
    PoseRecorder,
    SensorRecorder,
)

output_notebook(hide_banner=True)

robot = OmniDrive()
```

## Plot values over time

Give `SensorRecorder` a clock and one function for each value:

```python
robot.reset_pose()
clock = Clock(duration=3)

rec = SensorRecorder(
    clock,
    title="Front sensors",
    y_label="distance [m]",
    styles={"tof": "scatter", "lidar": "dashed"},
    labels={"tof": "time-of-flight"},
    tof=lambda: robot.tof_front.distance,
    lidar=lambda: robot.lidar.beam_front,
)

async with LivePlot(rec), robot:
    async for t in clock:
        robot.set_vector(DriveVector(velocity=0.1, heading=0))
```

* `tof` and `lidar` are **channels**. You choose the names. Each channel is a function without arguments
  that returns a number.
* `styles` sets how a channel looks: `"line"` (the default), `"scatter"`, `"line+scatter"`, or `"dashed"`.
* `labels` sets the name in the legend.
* The loop and the recorder share `clock`, so the recorder takes one sample per tick. If the loop body
  contains no `await`, the sample contains the values after the body has run.

Create a new recorder for each run. If you start the same recorder again, it adds the new samples to the old
ones.

To hide a line, click its name in the legend. Without `title` and `y_label`, the plot has Polish texts.

## Plot the path of the robot

`PoseRecorder` records positions. Each channel returns `(x, y)`:

```python
robot.reset_pose()

path = PoseRecorder(
    title="Path",
    odometry=lambda: (robot.pose.x, robot.pose.y),
)

async with LivePlot(path), robot:
    for degrees in (0, 90, 180, 270):
        vector = DriveVector(velocity=0.4, heading=math.radians(degrees))
        await robot.drive_for(0.7, vector)
        await robot.pause_for(0.3)
```

The plot shows the robot from above, with its front at the top. A cross marks the origin. On the
horizontal axis, positions to the left of the origin have negative numbers, although `y` is positive there.

Without a clock, a recorder takes ten samples per second until `LivePlot` ends.

## Show several plots

Pass more recorders to one `LivePlot`:

```python
robot.reset_pose()
clock = Clock(duration=3)

distances = SensorRecorder(
    clock, title="Distance", y_label="m", front=lambda: robot.us_front.distance
)
yaw = SensorRecorder(
    clock, title="Yaw", y_label="°", gyro=lambda: math.degrees(robot.imu_yaw)
)
path = PoseRecorder(
    clock, title="Path", odometry=lambda: (robot.pose.x, robot.pose.y)
)

async with LivePlot(distances, yaw, path), robot:
    async for t in clock:
        robot.set_vector(DriveVector(velocity=0.1, heading=0))
```

## Analyze the samples

`rec.data` is a dictionary with one list per channel and the time in `"t"`. This cell compares the ToF
sensor with the LiDAR:

```python
df = pd.DataFrame(rec.data)
error = df["tof"] - df["lidar"]
spread = 1.4826 * (error - error.median()).abs().median()

print(f"median {error.median():.3f} m, spread {spread:.3f} m")
```

`spread` estimates the standard deviation and ignores single false echoes, so you can use the same code for an
ultrasonic sensor. [The Kalman filter](../concepts/kalman.md#sensor-noise) explains the formula.

`path.data` contains one list of points per channel. Each point has `x` and `y`:

```python
last = path.data["odometry"][-1]
print(last.x, last.y)
```

An infinite reading becomes `NaN` in the data and a gap in the plot.

## Record without a plot

Start and stop the recorder yourself:

```python
rec = SensorRecorder(front=lambda: robot.us_front.distance).start()
await robot.drive_for(1, DriveVector(velocity=0.1, heading=0))
data = rec.stop()
print(len(data["t"]), "samples")
```

## Problems and causes

| Problem | Cause |
| --- | --- |
| The plot does not move while the cell runs. | The cell blocks the notebook. Replace `time.sleep` with `await asyncio.sleep`, or use `Clock`. |
| The recording ends too early. | A channel raised an error, and the recorder stopped. Call the function in a separate cell to see the error. |
| `ValueError: Channel name 't' is reserved` | `t` is the name of the time column. Choose another name for the channel. |
| `RuntimeError: no running event loop` | The code runs in a plain Python script. `LivePlot` works only in a notebook. |

## See also

* [Estimate the position](kalman.md) to plot a Kalman filter
* [Python API](../reference/omni_drive.md#recorders) for all arguments of the recorders
