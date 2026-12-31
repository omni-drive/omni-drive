# Write your first program

In this tutorial, you drive the robot, stop it in front of an obstacle, and plot what the sensors
measured. Put the robot on the floor with about 1 m of free space in front of it, and
[open a notebook](robot.md).

## Connect

Run this cell first:

```python
from bokeh.io import output_notebook
from omni_drive import Clock, DriveVector, LivePlot, OmniDrive, SensorRecorder

output_notebook(hide_banner=True)

robot = OmniDrive()
```

`output_notebook()` turns on plots in the notebook. `OmniDrive()` connects to the robot. You can call it
again in any cell, and it returns the same object.

Check the battery and the sensors in the next cell:

```python
robot.print_status()
```

## Drive forward and back

If the robot does something unexpected during the tutorial, click **Interrupt the kernel** (■) in the
notebook toolbar, and then run a cell with `robot.stop()`.

```python
robot.reset_pose()

async with robot:
    await robot.drive_for(1, DriveVector(velocity=0.2, heading=0))
    await robot.pause_for(0.5)
    print(robot.pose)
    await robot.drive_for(1, DriveVector(velocity=-0.2, heading=0))
```

The robot drives about 8 cm forward, prints where it is, and returns:

```text
Pose(x=0.085m, y=-0.001m, yaw=-0.4°)
```

* `reset_pose()` makes the current position the origin, and the current front of the robot the forward
  direction.
* `drive_for(1, ...)` drives for one second and then stops the robot.
* `await` waits until the movement ends. Without `await`, `drive_for` does nothing.
* `DriveVector(velocity=0.2, heading=0)` means 20% of full speed, straight ahead. A negative velocity
  drives backward.
* `robot.pose` is the position that the robot calculates from its wheels. `print` shows yaw in degrees, but
  `robot.pose.yaw` is in radians.
* `async with robot:` stops the robot when the block ends, even if the code in it fails.

## Stop in front of an obstacle

Stand a box about 60 cm in front of the robot. The box must be wider than the robot. This loop drives toward
the box and stops when the sensor measures less than 25 cm:

```python
robot.reset_pose()

async with robot:
    async for t in Clock(duration=6):
        distance = robot.us_front.distance
        if distance < 0.25:
            print(f"Stopped after {t:.1f} s, {distance:.2f} m from the obstacle")
            break
        robot.set_vector(DriveVector(velocity=0.2, heading=0))
```

`Clock` runs the loop body ten times per second. `t` is the time since the start of the loop.
`set_vector` changes the speed and returns at once, so the loop can read the sensor again while the robot
moves.

The robot sometimes stops a few centimeters too early. The readings of this sensor contain noise, and one
low reading is enough to end the loop.

## Plot the sensors

Move the robot back to its starting place. The next cell drives toward the box again. While the robot
moves, a recorder stores three distances and a plot draws them:

```python
robot.reset_pose()
clock = Clock(duration=4)

rec = SensorRecorder(
    clock,
    title="Distance to the obstacle",
    y_label="distance [m]",
    ultrasonic=lambda: robot.us_front.distance,
    tof=lambda: robot.tof_front.distance,
    lidar=lambda: robot.lidar.beam_front,
)

async with LivePlot(rec), robot:
    async for t in clock:
        too_close = robot.us_front.distance < 0.25
        robot.set_vector(DriveVector(velocity=0 if too_close else 0.2, heading=0))
```

A `lambda` is a short function without a name. The recorder calls each one ten times per second to read a
new value.

The ultrasonic and time-of-flight (ToF) lines jump around the LiDAR line. The firmware adds noise to these
sensors on purpose, so that you have something to filter in the lab.

## Use the recorded data

`rec.data` contains every sample. Turn it into a table:

```python
import pandas as pd

df = pd.DataFrame(rec.data)
print(df.describe())
```

The column `t` is the time in seconds, and the other columns have the names that you gave to the
recorder.

## Next steps

* [Drive the robot](../guides/driving.md) sideways, diagonally, and while it turns.
* [Read the sensors](../guides/sensors.md) and learn what they return when nothing is in range.
* [Record and plot](../guides/visualizing.md) the path of the robot.
