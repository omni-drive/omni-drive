# Drive the robot

The robot can move in any direction and turn at the same time. You control it with a **drive vector**, which
contains a speed, a direction, and a turn rate. You can also set the speed of each wheel yourself.

Connect to the robot first:

```python
import asyncio
import math

from omni_drive import Clock, DriveVector, OmniDrive

robot = OmniDrive()
```

## Drive for a set time

`drive_for` takes a duration in seconds and a vector. It drives, waits until the time is over, and stops
the robot. `pause_for` stops the robot and waits:

```python
robot.reset_pose()

async with robot:
    # left
    await robot.drive_for(1, DriveVector(velocity=0.3, heading=math.radians(90)))
    await robot.pause_for(0.5)
    # right
    await robot.drive_for(1, DriveVector(velocity=0.3, heading=math.radians(-90)))
    # turn left on the spot
    await robot.drive_for(1, DriveVector(velocity=0, heading=0, omega=0.2))
```

Directions are relative to the front of the robot at the last `reset_pose()`. If you do not call
`reset_pose()` after this cell, `heading=0` still means the old direction, although the robot has turned.

## Choose the vector

`DriveVector(velocity, heading, omega=0.0)` has three values:

| Value | Meaning |
| --- | --- |
| `velocity` | speed of travel, from −1 to 1; 1 is about 0.42 m/s |
| `heading` | direction of travel in radians: `0` is forward, `math.pi / 2` is left, `-math.pi / 2` is right |
| `omega` | turn rate, from −1 to 1; 1 is about 4.56 rad/s (261° per second), and a positive value turns left |

The library limits `velocity` and `omega` to this range. When you test new code, start with 0.2 or less.

## Drive a distance or turn by an angle

Calculate the duration from the speed:

* distance in meters: `duration = distance / (0.42 * velocity)`
* angle in radians: `duration = angle / (4.56 * omega)`

To use a movement more than once, write a function with `async def` and call it with `await`:

```python
async def turn_left(angle, omega=0.2):
    vector = DriveVector(velocity=0, heading=0, omega=omega)
    await robot.drive_for(angle / (4.56 * omega), vector)

async with robot:
    await turn_left(math.radians(90))
```

The result is approximate, because the robot needs time to speed up and the wheels slip. For an exact
movement, use a loop that reads [a sensor](sensors.md) or `robot.pose`.

## Change the speed while driving

`set_vector` sets a new vector and returns at once. The robot follows the vector until the next command, so
use `set_vector` in a loop inside `async with robot:`. This loop speeds up for two seconds and slows down
for two seconds:

```python
robot.reset_pose()

async with robot:
    async for t in Clock(duration=4):
        velocity = 0.3 * math.sin(math.pi * t / 4)
        robot.set_vector(DriveVector(velocity=velocity, heading=0))
```

`Clock` runs the loop body every 0.1 s. For another rate, set `period`, for example
`Clock(duration=4, period=0.05)`.

## Drive and turn at the same time

By default, `heading` is a direction in the room, so the robot travels in a straight line while it turns.
With `field_centric = False`, `0` is always the current front of the robot, and the same vector gives an
arc:

```python
for field_centric in (True, False):
    robot.reset_pose()
    robot.field_centric = field_centric
    async with robot:
        await robot.drive_for(1, DriveVector(velocity=0.4, heading=0, omega=0.2))
        await robot.pause_for(1)

robot.field_centric = True
```

![The same vector gives a straight line in the room frame and an arc in the robot frame](../assets/field_vs_robot_centric.svg)

The setting also applies to later cells, until you change it.

The library reads the yaw of the robot from the gyroscope (`robot.imu_yaw`). The gyroscope calibrates when
the robot starts, so do not move the robot during startup.

## Set the wheels directly

Set all three speeds inside `robot.batch()`, so that they change together:

```python
async with robot:
    with robot.batch():
        robot.wheel_1.speed = 0.2
        robot.wheel_2.speed = 0.2
        robot.wheel_3.speed = 0.2
    await asyncio.sleep(1)
```

Equal positive speeds turn the robot left on the spot. [Frames and units](../concepts/frames.md#wheels)
shows the position of each wheel.

The library sends these speeds unchanged. The next `set_vector`, `drive_for`, `pause_for`, or `stop`
switches back to vectors.

## How the library processes a vector

The library sends wheel speeds to the robot 50 times per second. Before each message, it changes your vector
in this order:

1. It limits the acceleration. The command rises from zero to full speed in about 0.1 s.
2. It holds the yaw. If the vector has a velocity but no `omega`, the library remembers the yaw of the robot
   and corrects it when the robot drifts.
3. It gives priority to turning. The velocity is at most `1 - |omega|`, so `omega=1` leaves no speed for
   travel.
4. If `field_centric` is on, it converts the heading from the room to the robot.
5. It calculates the three wheel speeds.

The firmware compares each wheel with its encoder 100 times per second and corrects the motor power. To
compare the commanded and the measured wheel speeds, call `robot.print_status()` while the robot moves.

## See also

* [Stop the robot](safety.md)
* [Odometry and drift](../concepts/odometry.md)
