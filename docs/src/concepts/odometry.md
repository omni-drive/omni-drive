# Odometry and drift

**Odometry** is the position that the robot calculates from the rotation of its wheels. `robot.pose` is
smooth and always available, but its error grows as the robot drives.

## From encoders to a pose

Each wheel has an encoder that counts its rotation. The firmware does the following 100 times per second:

1. It converts the new counts of each wheel into the distance that the wheel rolled.
2. It combines the three distances into a small motion of the robot: \(\Delta x\) forward, \(\Delta y\)
   left, and a change of yaw \(\Delta\psi\).
3. It adds this motion to the position \((x, y)\) and the yaw \(\psi\). It uses the yaw halfway through the
   step, \(\bar\psi\), because the robot can turn while it moves:

\[
\begin{aligned}
\bar\psi &= \psi + \tfrac{1}{2}\Delta\psi \\
x &\leftarrow x + \Delta x\cos\bar\psi - \Delta y\sin\bar\psi \\
y &\leftarrow y + \Delta x\sin\bar\psi + \Delta y\cos\bar\psi \\
\psi &\leftarrow \psi + \Delta\psi
\end{aligned}
\]

`robot.reset_pose()` stores the current pose as the origin, and `robot.pose` is relative to it.

## Sources of the error

Each step adds a small error to the previous ones, and nothing in the calculation corrects it:

* **Slip.** The wheel turns, but the robot moves less. Fast starts and reversals cause the most slip.
* **Dimensions.** The firmware assumes a wheel radius and a distance from the center to the wheels. If the
  real values differ by 1%, distances or turns are wrong by about 1%, and always too large or always too
  small.
* **Yaw.** A wrong yaw bends the rest of the calculated path. An error of 2° shifts the calculated position
  3.5 cm sideways per meter.

Random slip adds up like a random walk: its variance grows with the distance, and its standard deviation
with the square root of the distance. An error in the dimensions grows with the distance itself. A robot
that stands still does not drift.

## Gyroscope

`robot.imu_yaw` measures the rotation without the wheels, so slip does not affect it. It has its own error,
which grows while the robot moves. The error is larger if somebody moved the robot during startup, when the
gyroscope calibrates. The library uses `imu_yaw` to hold the direction while driving. `robot.pose.yaw` uses
only the wheels.

## Drift measurement

Leave 50 cm of free space in front of the robot and to the left of it. Mark the position of the robot on the
floor with tape, and connect:

```python
import math

from omni_drive import DriveVector, OmniDrive

robot = OmniDrive()
```

Drive a square that returns to the start:

```python
robot.reset_pose()

async with robot:
    for degrees in (0, 90, 180, 270):
        vector = DriveVector(velocity=0.8, heading=math.radians(degrees))
        await robot.drive_for(0.7, vector)

print(robot.pose)
```

Compare the printed pose with the distance between the robot and the tape. The difference is the drift.

## Drift correction

To correct the drift, you need a sensor that measures the room, such as a distance sensor or the LiDAR.
The [Kalman filter](kalman.md) combines such a measurement with the odometry.
