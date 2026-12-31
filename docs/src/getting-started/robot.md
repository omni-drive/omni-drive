# Connect to the robot

The robot creates its own Wi-Fi network and runs JupyterLab with `omni_drive` installed. You need a
computer or a tablet with a browser.

## Open a notebook

!!! warning "`lab-start` moves earlier files"

    The command `lab-start` in step 4 moves all files from the lab folder to an archive that only the
    instructor can open. If you already have a notebook on the robot, download it first.

1. Put the robot on the floor and turn on the power switch. Do not move the robot until the Wi-Fi network
   **OmniDrive** appears, because the gyroscope calibrates during startup.
2. Connect to **OmniDrive** with the password `omnidrive`, or with the name and password from your
   instructor. The network has no internet access.
3. Open [http://omnidrive.local](http://omnidrive.local). If the page does not load, open
   [http://192.168.4.1](http://192.168.4.1).
4. In JupyterLab, select **File > New > Terminal** and run:

    ```bash
    lab-start
    ```

5. In the file browser, open the new notebook, `lab_<timestamp>.ipynb`.

## Check the connection

Connect in one cell:

```python
from omni_drive import OmniDrive

robot = OmniDrive()
```

Print the state of the robot in the next cell:

```python
robot.print_status()
```

```text
────────────────────────────────────────────────
Power:   16.10V  |   87.5% [OK]
RelPose: X:   0.00m   Y:   0.00m   Yaw:  0.00rad (   0.0°)
Odom:    X:   0.00m   Y:   0.00m   Yaw:  0.00rad
Wheels (Tgt / Act, fraction of full speed):
  W1:    +0.00  /   +0.00
  W2:    +0.00  /   +0.00
  W3:    +0.00  /   +0.00
Sensors (Left / Center / Right):
  ToF:    0.41m |  0.43m |  0.42m
  Sonar:  0.40m |  0.44m |  0.41m
────────────────────────────────────────────────
```

* If the `Power` line ends with `[CRITICAL!]`, charge the battery before you drive.
* `RelPose` is the position since the last `robot.reset_pose()`, and `Odom` is the position since the
  robot started.
* `Tgt` is the commanded wheel speed, and `Act` is the measured one.
* `ToF` are the time-of-flight sensors, and `Sonar` are the ultrasonic sensors. `inf` means that nothing is
  in range.

If the cell prints `[Status] No telemetry received.`, wait a few seconds and run it again. If the message
stays, the robot receives no data from the ESP32, the board that controls the motors and reads the
sensors. Ask the instructor, who can [look for the fault](../guides/lab-class.md#find-a-fault).

## Drive with the joystick

Open [http://omnidrive.local/joystick/](http://omnidrive.local/joystick/) on a phone to drive the robot by
hand. Do not use the joystick while a notebook drives the robot. The commands mix, and the robot moves in
an unexpected direction.

## Turn the robot off

1. Save your notebook with ++ctrl+s++. To keep a copy, right-click the notebook in the file browser and
   select **Download**.
2. In the JupyterLab terminal, run:

    ```bash
    lab-finish
    ```

    The command moves your files to the archive and shuts down the computer in the robot.

3. Wait 15 seconds, then turn off the power switch.

If you turn off the power without `lab-finish`, you can damage the files on the memory card.

## Next step

[Write your first program](first-program.md).
