# Robot specifications

The values apply to the robot with firmware 0.10.0 or later.

## Dimensions

| Dimension | Value |
| --- | --- |
| radius of the robot | 11 cm |
| radius of a wheel | 3.5 cm |
| center of the robot to each wheel | 9.26 cm |
| center of the robot to a ToF sensor | 8.0 cm |
| center of the robot to an ultrasonic sensor | 8.6 cm |
| encoder counts per wheel turn | 1980 |

## Motion

| Limit | Value |
| --- | --- |
| speed at `velocity=1` | 0.42 m/s |
| turn rate at `omega=1` | 4.56 rad/s (261° per second) |
| time in which the library raises a vector command from 0 to full speed | about 0.1 s |
| time without a command until the wheels stop | 0.3 s |

## Sensors

| Sensor | Range | New reading | Added noise (standard deviation) |
| --- | --- | --- | --- |
| ToF (VL53L1X) | up to about 1.3 m | about every 25 ms | 1 cm |
| ultrasonic | up to 2 m | about every 100 ms | 3 cm |
| LiDAR (Hokuyo) | up to 5.6 m from the center of the robot, 240° around the front | every 100 ms | none |
| wheel encoders and gyroscope | not applicable | every 20 ms | none |

The firmware sends its data to the library 50 times per second.

## Battery

| Charge | Voltage |
| --- | --- |
| full (100%) | 16.8 V |
| half (50%) | 15.0 V |
| critical (0%) | below 13.0 V |

The robot estimates the percentage from the voltage, which drops while the motors run. After driving, wait
about 30 seconds before you read it.

## Addresses

| Address | Content |
| --- | --- |
| `http://omnidrive.local` | JupyterLab |
| `http://omnidrive.local/joystick/` | joystick |
| `http://omnidrive.local/admin` | [admin panel](../guides/lab-class.md) |
| `192.168.4.1` | the robot in its own Wi-Fi network |

## Software on the robot

Two computers share the work:

* The **ESP32** runs the firmware. It controls the motors, reads the encoders, the gyroscope, and the
  distance sensors, and calculates the odometry.
* The **Raspberry Pi** runs JupyterLab, the joystick, and the admin panel. Two services on it, `esp-proxy`
  and `lidar-proxy`, pass data between the hardware and the library.

The [deployment README](https://github.com/omni-drive/omni-drive/blob/main/deploy/README.md) describes the
services in detail.
