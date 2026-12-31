# Stop the robot

The library repeats your last command until you send another one. When a cell ends or fails, the robot
keeps driving unless your code stops it.

## If the robot is driving now

1. If a cell is still running, click **Interrupt the kernel** (■) in the notebook toolbar.
2. Run a cell with `robot.stop()`. If the robot is still driving, run the cell again. JupyterLab cancels a
   waiting cell when the interrupted cell ends with an error.
3. If the robot is still driving, select **Kernel > Restart Kernel**. The robot stops within about three
   seconds.
4. If that does not help, turn off the power switch.

An instructor can also click **Stop robot** in the [admin panel](lab-class.md#stop-a-robot).

`robot.stop()` works only in the notebook that drives the robot. If another notebook drives it, shut down
the kernel of that notebook.

## Drive inside `async with robot`

```python
from omni_drive import Clock, DriveVector, OmniDrive

robot = OmniDrive()

async with robot:
    async for t in Clock(duration=3):
        robot.set_vector(DriveVector(velocity=0.2, heading=0))
```

The robot stops when the block ends: after the last line, after an error, and after an interrupt.
`drive_for` also stops the robot in these three cases.

An interrupt has two limits:

* During a long `await`, such as `drive_for(10, ...)` or `asyncio.sleep(10)`, the interrupt can take effect
  only when the time is over. Running a cell with `robot.stop()` after the interrupt stops the robot at
  once.
* A loop over `Clock` ends without an error, and the code after the loop still runs. Do not start another
  movement after such a loop in the same cell.

## Use `Clock` in loops

JupyterLab runs one thing at a time, and it can switch to something else only at an `await`. This loop has no
`await`, so the interrupt button does not work while the robot drives:

```python
async with robot:  # do not do this
    robot.set_vector(DriveVector(velocity=0.2, heading=0))
    while robot.us_front.distance > 0.2:
        pass
```

`time.sleep()` blocks the notebook in the same way. Use `Clock`, which waits between two steps:

```python
robot.reset_pose()

async with robot:
    async for t in Clock(duration=5):
        if robot.us_front.distance < 0.2:
            break
        robot.set_vector(DriveVector(velocity=0.2, heading=0))
```

If a loop blocks the notebook, restart the kernel.

## Leave space to stop

The robot has a radius of 11 cm, and the ultrasonic sensors are 8.6 cm from its center. At a reading of
20 cm, the distance from the edge of the robot to the obstacle is about 17.6 cm. The robot also needs time
to react: a new ultrasonic reading arrives every 0.1 s.

## Limit the time of `wait_for`

Sensor readings do not expire. If the robot stops sending data, `distance` keeps the last value and
`wait_for` waits forever. Add a time limit:

```python
import asyncio

robot.reset_pose()

try:
    async with robot, asyncio.timeout(5):
        robot.set_vector(DriveVector(velocity=0.2, heading=0))
        await robot.us_front.wait_for(lambda distance: distance < 0.25)
except TimeoutError:
    print("No obstacle within 5 seconds")
```

For a loop over `Clock`, set `duration` instead. `asyncio.timeout` ends such a loop, but it does not raise
`TimeoutError`.

## Automatic stop

The robot stops its wheels when it receives no command for 0.3 s. This happens when the kernel restarts,
crashes, or shuts down. It does not happen while the kernel runs, because the library keeps sending your last
command.

## Close the connection

`robot.close()` stops the robot and disconnects. Python calls it when the kernel shuts down, so you
rarely need it. After `close()`, the old object ignores commands. Call `OmniDrive()` to connect again.

## Checklist before driving

* The battery is not critical in `robot.print_status()`.
* Nobody moved the robot while it started, so the gyroscope is calibrated.
* Nobody uses the joystick, and no other notebook drives the robot.
* The cell calls `robot.reset_pose()` before the first movement.
* The first test uses a `velocity` of 0.2 or less.
