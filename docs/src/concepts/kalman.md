# The Kalman filter

A **Kalman filter** combines two sources of information about the same quantity and gives more weight to
the more certain one. On this robot, the sources are the odometry, which is smooth but drifts, and the distance
sensors, which are noisy but do not drift.

The filter stores an estimate and the variance of that estimate. Each step has two parts:

1. **Predict.** Move the estimate by the odometry. The variance grows.
2. **Correct.** Move the estimate part of the way toward the measurement. The variance shrinks.

## One dimension

The estimate is the position \(x\) along one axis, with the variance \(P\) in m².

### Prediction

The odometry reports a motion of \(\Delta x\) since the last step. Each step adds an error with the
variance \(Q\):

\[
\bar x = x + \Delta x, \qquad \bar P = P + Q
\]

Without a measurement, the variance grows by \(Q\) in each step. You can therefore estimate \(Q\) from the
drift \(\Delta\) at the end of a run with \(N\) steps:

\[
Q \approx \frac{\Delta^2}{N}
\]

### Correction

A sensor measures the position \(z\) with an error of variance \(R\). If the wall in front was at the
distance \(d_0\) at the start and is at \(d\) during the run, then \(z = d_0 - d\).

\[
\begin{aligned}
y &= z - \bar x && \text{innovation: difference between measurement and prediction} \\
K &= \frac{\bar P}{\bar P + R} && \text{Kalman gain, between 0 and 1} \\
x &= \bar x + K y \\
P &= (1 - K)\,\bar P
\end{aligned}
\]

The gain \(K\) sets the weight of the measurement:

* With a noisy sensor, \(R\) is much larger than \(\bar P\). \(K\) is close to 0, and the estimate stays
  near the odometry.
* With a precise sensor, \(R\) is much smaller than \(\bar P\). \(K\) is close to 1, and the estimate
  follows the sensor.

### Example

Assume \(x = 0\), \(P = 1\ \text{cm}^2\), \(Q = 1\ \text{cm}^2\), and a sensor with a standard deviation of
2 cm, so \(R = 4\ \text{cm}^2\). The odometry reports 10 cm, and the sensor measures 13 cm:

\[
\begin{aligned}
\bar x &= 0 + 10 = 10, \qquad \bar P = 1 + 1 = 2, \qquad K = \frac{2}{2 + 4} = \frac{1}{3} \\
x &= 10 + \tfrac{1}{3}(13 - 10) = 11, \qquad P = \left(1 - \tfrac{1}{3}\right) \cdot 2 \approx 1.33
\end{aligned}
\]

The estimate moves a third of the way toward the sensor. Its variance, 1.33 cm², is smaller than the
variance of the prediction (2 cm²) and of the sensor (4 cm²).

### Sensor noise

Estimate \(R\) from the differences \(e\) between the sensor and a more precise one, such as the LiDAR. The
median absolute deviation (MAD) ignores single false echoes, which would distort the ordinary variance:

\[
\text{MAD} = \operatorname{median}\left(|e - \operatorname{median}(e)|\right), \qquad
R = (1.4826 \cdot \text{MAD})^2
\]

## Two dimensions

`Kalman2d` estimates x and y from any number of sensors. The numbers become vectors and matrices:

| One dimension | `Kalman2d` |
| --- | --- |
| position \(x\) | position \(\mathbf{p} = (x, y)\) |
| variance \(P\) | covariance matrix \(P\) |
| variance \(Q\) of the odometry error per step | matrix `Q` with this variance for x and for y |
| variance \(R\) of the sensor error | matrix `R` with the variance of each sensor |
| measurement \(z\) | vector \(\mathbf{z}\) with one measurement per sensor |
| innovation \(y\) | vector \(\mathbf{e}\) with one innovation per sensor |
| none | matrix `H`, the relation between the position and each measurement |

A row of `H` belongs to one sensor. The row \([a, b]\) means that the measurement equals
\(a\,x + b\,y\). For example, \([1, 0]\) belongs to a sensor that measures x.

The prediction adds the odometry motion, as in one dimension:

\[
\bar{\mathbf{p}} = \mathbf{p} + \Delta\mathbf{p}, \qquad \bar P = P + Q
\]

The correction uses all sensors at once:

\[
\begin{aligned}
\mathbf{e} &= \mathbf{z} - H\bar{\mathbf{p}} \\
S &= H \bar P H^\top + R \\
K &= \bar P H^\top S^{-1} \\
\mathbf{p} &= \bar{\mathbf{p}} + K\mathbf{e} \\
P &= (I - KH)\,\bar P\,(I - KH)^\top + K R K^\top
\end{aligned}
\]

With one sensor and \(H = [1]\), these are the equations from [One dimension](#one-dimension). The last line equals
\((I - KH)\bar P\) and is less sensitive to rounding errors.

### Outliers

A distance sensor sometimes measures an echo from the wrong object. Before the correction, `Kalman2d`
checks each sensor \(i\) and leaves it out of this step if

\[
e_i^2 > \text{gate} \cdot S_{ii}
\]

\(S_{ii}\) is the variance that the filter expects for \(e_i\). The default `gate=16` rejects a measurement
that is more than four standard deviations from the prediction. A sensor without a reading is left out in
the same way. If no sensor remains, the step consists of the prediction only.

If the estimate itself is far from the truth, the filter rejects correct measurements too. This happens,
for example, after you carry the robot to another place. Call `robot.reset_pose()` and measure the starting
distances again.

## See also

* [Estimate the position with a Kalman filter](../guides/kalman.md)
* [Kalman and Bayesian Filters in Python](https://github.com/rlabbe/Kalman-and-Bayesian-Filters-in-Python), a
  free book by Roger Labbe
