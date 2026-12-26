# Model card

Six checks, six models (the planner and the vibration check, at the end, learn nothing in advance). All numbers were measured on data the model did not learn from, and are stored next to the
model files in [`artifacts/`](../artifacts). The training settings are in [`ml/configs/`](../ml/configs), and each
data set is described, with checksums, in [`data/README.md`](../data/README.md).

**Intended use:** deciding what to inspect first. **Not for:** deciding that something is safe, replacing an
inspection, or anything where a life depends on the answer.

## Jet engine: flights left

| | |
|---|---|
| Data | NASA C-MAPSS, 709 engines run to failure (FD001 to FD004: one or six operating conditions, one or two kinds of fault) |
| Model | Gradient-boosted trees (weight 0.70), a convolutional (0.15) and a recurrent network (0.15) over the last 30 flights |
| Target | Flights left, capped at 125: wear cannot be seen in a new engine |
| Validation | Five folds split by engine, so no engine is in both parts |
| Test | The 707 official test engines, at their last recorded flight |
| Range | The interval that held the truth 8 times in 10 in validation; **73 in 100 on the test engines** |

Error in flights (RMSE), lower is better:

| Test set | Engines | Within the last 125 flights | Against the true life |
|---|---|---|---|
| FD001 | 100 | 9.8 | 11.0 |
| FD002 | 259 | 10.3 | 22.4 |
| FD003 | 100 | 9.6 | 11.3 |
| FD004 | 248 | 9.8 | 22.9 |

The last column is larger because the model never says more than 125 flights. In validation the error was 8.8 flights
for the mix, against 9.0 for the trees, 10.3 for the convolutional and 10.9 for the recurrent network alone.

**Where it fails:** it is simulation data. Real engines have sensor faults, maintenance and operating patterns that
C-MAPSS does not. An engine whose readings lie far outside the training data is marked unfamiliar.

## Machine fleet: a component failure in the next 24 hours

| | |
|---|---|
| Data | Microsoft Azure predictive maintenance: **simulated** telemetry, errors, maintenance and failures of 100 machines for a year |
| Model | One LightGBM classifier per component |
| Inputs | Sensor means and spreads over 3, 24 and 72 hours, error counts, days since each part was replaced, model and age |
| Split | By time: learn until August 2015, choose the alarm level on September, test from October |

| Component | PR-AUC (by chance) | Precision | Recall | Failures warned |
|---|---|---|---|---|
| 1 | 0.990 (0.004) | 97.6% | 99.0% | 37 of 38 |
| 2 | 1.000 (0.008) | 100% | 98.6% | 69 of 71 |
| 3 | 1.000 (0.003) | 92.2% | 100% | 28 of 28 |
| 4 | 0.986 (0.004) | 99.1% | 99.4% | 40 of 40 |

**Where it fails:** the simulation plants a clear signal before each failure. Numbers this high should not be expected
from a real factory.

## Machine tool: will this setting fail?

| | |
|---|---|
| Data | AI4I 2020: 10,000 **synthetic** readings of a milling process, 339 failures |
| Model | LightGBM for any failure and for heat, power and overstrain failure, plus the physics they follow (temperature gap, power, strain) |
| Validation | Five stratified folds; every row is scored by a model that did not see it |

| Failure | Cases | PR-AUC | Caught | Alarms that were right |
|---|---|---|---|---|
| any | 339 | 0.880 | 77% | 93% |
| heat | 115 | 1.000 | 99% | 100% |
| power | 95 | 0.923 | 84% | 88% |
| overstrain | 98 | 0.992 | 94% | 97% |

**Where it fails:** random failures and sudden tool breakage leave no trace in these readings. A setting outside the
range seen in training is pointed out.

## Hard disk: failure within 30 days

| | |
|---|---|
| Data | Backblaze Drive Stats: trained on Q4 2025 and Q1 2026, levels chosen on Q2, measured on Q3 2026 |
| Model | LightGBM; counts of errors can only raise the risk. Disks with data they cannot read are always marked high |
| Inputs | Ten SMART figures and the capacity. Power-on/off counts are left out: data-centre disks rarely switch off |
| Test | 188,067 daily reports, of which 23,069 from 1,173 disks in their last 30 days |

ROC-AUC 0.912. Average precision 0.776 on the sample, in which healthy disks are thinned out.

| Level | Failing reports caught | Healthy reports flagged | Failed disks flagged in their last month |
|---|---|---|---|
| watch | 73.2% | 5.2% | 83.9% |
| high | 47.9% | 0.93% | 62.8% |
| rule of thumb (any bad sector or read error) | 72.6% | 8.6% | |

At the rule's false alarm rate the model catches 81.2%. The percentages shown are true ones: of the reports it gave
about 1%, 0.90% did fail; of those it gave about 19%, 16% did.

**Where it fails:** some disks die with no warning in their SMART figures. These are data-centre disks of a few large
makers; laptop and solid state disks are not covered.

## Bearing: is it damaged?

| | |
|---|---|
| Data | Case Western Reserve University: one test rig, damage cut into the inner ring, ball or outer ring |
| Model | LightGBM on the shape of the vibration and the strength of knocks at each part's own frequency; and a second, physics-only rule with no training |
| Test | A damage size never seen in training, for each of the three sizes |

| Damage size held out | Damaged or healthy | Which part |
|---|---|---|
| 0.007 inch | 100% | 72% |
| 0.014 inch | 99.2% | 63% |
| 0.021 inch | 100% | 70% |

The physics-only rule flagged 35 of 36 damaged recordings and 0 of 4 healthy ones.

**Where it fails:** one rig, one kind of bearing to learn from, and only four healthy recordings. Real wear is less
clean than a cut. The part it names is right about two times in three: treat it as a hint.

## Any machine log: where did it change?

| | |
|---|---|
| Data | None to train on: it learns from the healthy first part of the file you give it |
| Model | How the channels normally move together (principal components), an alarm when that stops holding |
| Test | Six recorded failures of a metro train's air compressor (MetroPT-3 and MetroPT2) |

All six raised an alarm. For four it was already on when the failure began, having started 7 minutes to 2 hours
earlier; the other two came 20 minutes and 30 hours late. Mean PR-AUC 0.884, worst 0.386. In healthy time before the
failures it was in alarm 0 to 6.7% of the time (mean 2.8%).

**Where it fails:** it says that something changed, not what is broken. A change of load, season or operator can set
it off, and a fault that was already present in the "healthy" rows is learnt as normal.

## Replacement planner: when should a part be replaced?

| | |
|---|---|
| Data | None to train on: your own record of how long each part ran and whether it failed |
| Model | Weibull fit that counts parts still running, then the age-replacement policy |
| Test | Made-up records of 400 parts with a known answer: wear pattern within 12%, life within 5% |

No schedule is suggested unless 8 refits in 10 on resampled records agree that the parts wear out.

**Where it fails:** it assumes all parts are alike and used the same way. With few failures the answer can move a lot.

## Vibration level: a table, not a model

The reading is looked up in the zone limits published for ISO 20816-3 (ISO 10816-1 up to 15 kW). The figures come from
secondary sources, not a licensed copy of the standards. A climb is flagged when a reading is more than a quarter of
the B/C boundary above the median of the machine's last ten, a rule of thumb.

**Where it fails:** not for pumps or reciprocating machines, and one overall number cannot say what is wrong.
