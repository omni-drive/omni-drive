# omni_drive

`omni_drive` is the Python library for the OmniDrive robot. It drives the three wheels and reads the
distance sensors, the LiDAR, the gyroscope, and the odometry. You use it from JupyterLab, which runs on
the robot, so your computer needs only a browser.

This program drives the robot forward for two seconds. It stops earlier if the front ultrasonic sensor
measures less than 20 cm:

```python
from omni_drive import Clock, DriveVector, OmniDrive

robot = OmniDrive()
robot.reset_pose()

async with robot:
    async for t in Clock(duration=2):
        if robot.us_front.distance < 0.2:
            break
        robot.set_vector(DriveVector(velocity=0.2, heading=0))
```

Distances are in meters, angles in radians, and durations in seconds. Speeds are fractions of full
speed, from −1 to 1.

## Start here

1. [Connect to the robot](getting-started/robot.md) and open a notebook.
2. [Write your first program](getting-started/first-program.md): drive, read a sensor, and plot the result.

If the robot is driving and you want to stop it, see [Stop the robot](guides/safety.md).

## Find a page

| Task or question | Page |
| --- | --- |
| Move the robot | [Drive the robot](guides/driving.md) |
| Stop the robot, or make sure that it stops | [Stop the robot](guides/safety.md) |
| Measure distances | [Read the sensors](guides/sensors.md) |
| Save and draw measurements | [Record and plot data](guides/visualizing.md) |
| Combine odometry with the distance sensors | [Estimate the position](guides/kalman.md) |
| Prepare a class, change the lab notebook, or update a robot | [Run classes and maintain robots](guides/lab-class.md) |
| Directions of x, y, and yaw | [Frames and units](concepts/frames.md) |
| Reasons why `robot.pose` is wrong after a while | [Odometry and drift](concepts/odometry.md) |
| Equations of the filter | [The Kalman filter](concepts/kalman.md) |
| Arguments and return values | [Python API](reference/omni_drive.md) |
| Dimensions, speeds, and sensor ranges | [Robot specifications](reference/robot.md) |
