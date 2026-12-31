# Run classes and maintain robots

The admin panel is a web page on the robot for the instructor. Use it to choose the lab notebook, read
student work, find faults, and update the robot.

## Open the admin panel

1. Connect to the Wi-Fi network of the robot.
2. Open [http://omnidrive.local/admin](http://omnidrive.local/admin).
3. Log in with the robot password, which is also the password for SSH. The default is `omnidrive`.

!!! warning "Change the default password"

    By default, the robot password is the same as the Wi-Fi password, so students can open the panel.
    Before the first class, open the **Settings** tab, select *Robot (this panel and SSH)* under
    *Passwords*, and set another password.

## Change the lab notebook

When students run `lab-start`, they receive the notebook that is selected in the **Notebook** tab. To edit
it on the robot:

1. In the **Notebook** tab, find **Original notebook** and click **Edit a copy** (the pencil icon). The
   panel copies the notebook, selects the copy, and opens it in an editor.
2. Edit the copy and select **File > Save Notebook**.
3. Close the editor.

To continue later, click the pencil icon next to your copy. The pencil next to **Original notebook** creates
a new copy each time.

You can also write a notebook on your computer and drop the `.ipynb` file in the **Notebook** tab. The panel
selects the uploaded notebook. To return to the version from the release, select **Original notebook**.

A change does not affect the notebooks that students already have. They receive it with the next
`lab-start`.

The checks and plots in the lab use functions and variables of the notebook by name, for example
`set_wheels`, `f0`, `R_us`, and `kalman`. Do not rename them. Most of the names are listed in
`lab/omni_env/context.py` in the repository.

To change the notebook for all robots, edit `lab/notebook.ipynb` in the
[repository](https://github.com/omni-drive/omni-drive). The next release contains it, and robots that you
install from a new memory card receive it. On a robot that is already in use, upload the notebook in the
panel.

## Start a class

In the **Students** tab, click **Start new class**. The panel moves the files of the previous class to the
archive and creates a new notebook. The command `lab-start` does the same, and `lab-finish` also moves the
files to the archive.

The robot keeps the last 50 classes and deletes older ones. To change the number, use **Keep classes**. If
you select *None*, the robot deletes student files instead of archiving them.

## Collect student work

* Notebooks of the current class are in the **Students** tab under *Current class*.
* Files of earlier classes are under *Archived files*. You can view a notebook in the browser or download
  it.

The panel numbers the classes and shows the date of each one. It does not know the names of the students,
so ask each group to write them in the notebook.

## Stop a robot

Click **Stop robot** at the top of any tab. The button stops the wheels, all student programs, and the
notebook editor of the panel. Saved files stay on the robot. Students have to run their cells again.

## Find a fault

The **Diagnostics** tab shows the sensor readings, the battery, the logs, and the state of the ESP32 (the
board that controls the motors and reads the sensors).

| Problem | Steps |
| --- | --- |
| *ESP32* is *not connected* | Under *Logs*, select **ESP32 connection** and click **Restart service**. If nothing changes, turn the robot off and on. |
| *LiDAR* is *not connected* | Check the USB cable of the LiDAR. |
| *LiDAR* is *connected, not scanning* | Under *Logs*, select **LiDAR** and click **Restart service**. |
| A distance sensor shows *no reading* | Hold an object 30 cm in front of the sensor. If the text stays, turn the robot off, check the sensor cable, and turn the robot on. |

To send the log to somebody, click **Download log**.

## Update a robot

An update replaces the library and the firmware. The robot has no internet access, so you bring the files on
your computer:

1. From one release on [GitHub](https://github.com/omni-drive/omni-drive/releases), download the `.whl`
   file (the library) and the `.bin` file (the firmware).
2. Connect to the robot and open the **Settings** tab. The *Update* section shows the installed version.
3. Drag both files to the *Update* section and click **Install**.
4. Wait until the log ends with *installation completed* and the addresses of the robot. Do not turn off
   the robot before that. If a warning about the ESP32 firmware follows, repeat the update.

The update does not change the lab notebook, or the checks and plots that belong to it. If the release
changes the lab, [install the robot again](#install-a-robot) instead.

If the log shows that the new library does not work, the robot restores the previous version. This happens
when a release needs Python packages that are not on the robot. Such a release also needs a new
installation.

## Install a robot

`omni-image` is a tool that writes the system, the library, the notebook, and the firmware of a release to a
memory card. The [README](https://github.com/omni-drive/omni-drive#readme) describes how to run it.

Writing a card erases it. Before you install a robot again, download the archived files and your own
notebooks from the panel.
