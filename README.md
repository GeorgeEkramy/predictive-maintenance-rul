<div align="center">

# Foresight: predictive maintenance

**Find out what is about to break, while there is still time to plan the repair.**

### [▶ Try it live](https://foresight-maintenance.vercel.app)

Press *Try the demo*. No account needed, and every check has an example file.<br>
Free hosting, so the first page can take a few seconds to wake.

[![CI](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/ci.yml/badge.svg)](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/ci.yml)
[![Security](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/security.yml/badge.svg)](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/security.yml)
[![Release](https://img.shields.io/github/v/release/GeorgeEkramy/predictive-maintenance-rul)](https://github.com/GeorgeEkramy/predictive-maintenance-rul/releases)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776ab)
![React 19](https://img.shields.io/badge/react-19-149eca)
![FastAPI](https://img.shields.io/badge/api-FastAPI-009688)
![10 languages](https://img.shields.io/badge/languages-10-8a63d2)
[![License: MIT](https://img.shields.io/badge/license-MIT-2da44e)](LICENSE)

![A tour of Foresight: demo sign-in, a vibration warning, fleet logs, the replacement planner, the to-do list, machine history and Arabic](docs/demo.gif)

</div>

Upload a log, paste a disk report or type a machine's settings, and get back what is in trouble, how sure the answer
is, and what to do next. Everything that needs doing lands on one to-do list.

It is built as a whole product, not only a model: six machine learning checks, a vibration-zone check, a replacement
planner that needs no sensors, a hardened API, a React app in ten languages, containers, load and security testing,
and Terraform for AWS, Azure and Google Cloud.

## Contents

[Who it is for](#who-it-is-for) · [How it works](#how-it-works) · [The six checks](#the-six-checks) ·
[Without sensors](#without-sensors) · [How good is it](#how-good-is-it) · [The data](#the-data) · [The app](#the-app) ·
[Architecture](#architecture) · [Run it](#run-it) · [API](#api) · [Security](#security) ·
[Performance](#performance) · [Deploy](#deploy-to-the-cloud) · [Limitations](#limitations)

## Who it is for

| You are | Your problem | What you do here |
|---|---|---|
| A technician in a small workshop, with no sensors | Bearings and belts fail at the worst time | Upload how long past ones lasted: get a replacement age and dates |
| Someone with a handheld vibration meter | Is this number bad? | Type it: get zone A to D, and a warning if it has been climbing |
| A maintenance team with machine logs | Which machine first? | Upload the logs: machines ranked by risk of failing in the next day |
| Anyone running servers or a NAS | Is this disk dying? | Paste its SMART report |
| An engineer with sensor history and no failure examples | Did something change? | Upload a CSV: it learns what is normal from the start of the file |

## How it works

```mermaid
flowchart LR
    subgraph input["What you have"]
        logs["CSV logs"]
        report["a SMART report"]
        recording["a vibration recording"]
        typed["a few typed numbers"]
        past["a record of past parts"]
    end
    subgraph checks["Checks"]
        models["trained models<br/>and detectors"]
        rules["vibration zones<br/>replacement planner"]
    end
    input --> checks
    checks --> todo["One to-do list<br/>most urgent first"]
    todo --> history["Machine history<br/>and trends"]
    todo --> files["CSV and calendar<br/>files"]
    history --> label["QR label<br/>on the machine"]
```

## The six checks

| Check | Answers | You give it | Measured on data it did not learn from |
|---|---|---|---|
| Jet engine | How many flights are left | Sensor readings per flight | About 10 flights of error within the last 125 (NASA's 707 test engines) |
| Machine fleet | Which component fails in the next day | Four CSV logs | Warned before 174 of 177 failures (simulated data) |
| Machine tool | Will this setting wear or break the tool | Six numbers | Caught 77% of failures, 93% of alarms right (synthetic data) |
| Hard disk | Will it fail within a month | A pasted SMART report | Flagged 84% of failing disks, 5% of healthy reports |
| Bearing | Is it damaged, and where | A vibration recording | 99% or better damaged-or-healthy on damage it had not seen |
| Any machine log | Where it stopped behaving like itself | Any numeric CSV | All 6 failures alarmed, 4 of them before they began |

Each number, how it was measured and where the model must not be trusted: [model card](docs/model-card.md).

## Without sensors

### Replace parts before they fail

Most small workshops have no sensors, but they know how long their last bearings, belts or seals lasted. Upload that
record (age, and whether the part failed), say what a planned replacement and a failure cost, and the planner returns:

- the age at which to replace, and what that saves compared with waiting;
- which parts still in service are most likely to fail before you next look;
- or a plain "no schedule", when the record does not show that the parts wear out.

It is a Weibull fit that counts parts still running, with the age-replacement policy on top; no schedule is named
unless 8 refits in 10 on resampled records agree on wear. On made-up records with a known answer it recovers the
wear pattern within 12% and the life within 5%.

![The example record: share still working, and cost per hour by replacement age](docs/figures/planner.png)

With the weekly use of a part filled in, each one also gets a date to replace it by, and all the dates download as
a calendar file (`.ics`).

### Is it shaking too much?

Type the RMS velocity from a handheld vibration meter, the machine's size and how it is mounted, and get zone A to D
with what to do. It is the table published for ISO 20816-3 (ISO 10816-1 for machines up to 15 kW), not a model:

| Machine | Mounting | A / B | B / C | C / D (mm/s RMS) |
|---|---|---|---|---|
| Up to 15 kW | any | 0.71 | 1.8 | 4.5 |
| 15 to 300 kW | rigid | 1.4 | 2.8 | 4.5 |
| 15 to 300 kW | flexible | 2.3 | 4.5 | 7.1 |
| Over 300 kW | rigid | 2.3 | 4.5 | 7.1 |
| Over 300 kW | flexible | 3.5 | 7.1 | 11.0 |

These figures come from secondary sources and were not checked against a licensed copy of the standards. They are
not for pumps or reciprocating machines.

A machine's name opens its history, with its readings over time. A reading that is more than a quarter of the B/C
boundary above the median of its last ten is flagged even in a good zone.

![A machine's history: its vibration climbing while still in zone B](docs/screenshots/machine.png)

## How good is it

The rule: a test case is never seen in training, choices are made on validation data, and the test data measures the
result.

```mermaid
flowchart LR
    raw[("Public data sets<br/>checksums recorded")] --> split["Split by engine, month<br/>or damage size"]
    split --> train["Train"]
    train --> valid["Validate<br/>choose model and<br/>alarm levels"]
    valid --> model[("Model file<br/>sealed with SHA-256")]
    model --> test["Test"]
    test --> numbers[("Results saved<br/>beside the model")]
    numbers --> figures["Figures on this page"]
    model --> api["API"]
```

The figures below are drawn from the real data and those saved results by
[`figures.py`](ml/foresight_ml/figures.py).

### Jet engines: flights left

Gradient-boosted trees, a convolutional and a recurrent network are blended. Together they beat each one alone, both
in cross-validation and on NASA's test engines:

![Error of each model alone and of the blend](docs/figures/engine-models.png)

| Test set | Engines | Error within the last 125 flights (RMSE) | Against the true life |
|---|---|---|---|
| FD001 (one condition, one fault) | 100 | 9.8 | 11.0 |
| FD002 (six conditions, one fault) | 259 | 10.3 | 22.4 |
| FD003 (one condition, two faults) | 100 | 9.6 | 11.3 |
| FD004 (six conditions, two faults) | 248 | 9.8 | 22.9 |

The model never says more than 125 flights, because wear cannot be seen in a new engine; that is why the last column
is larger. The range shown with each answer held the truth 73 times in 100 on the test engines, not the 80 it aimed for.

![How three sensors drift as an engine wears out](docs/figures/engine-wear.png)

<details>
<summary>More engine figures</summary>

![Error on NASA's test engines](docs/figures/engines.png)

![How the engine sensors move together](docs/figures/engine-correlation.png)

</details>

### Hard disks: failure within 30 days

Tested on a quarter that came after everything it learnt from: 188,067 daily reports, 1,173 disks that failed.

| Level | Failing reports caught | Healthy reports flagged | Failed disks flagged in their last month |
|---|---|---|---|
| watch | 73.2% | 5.2% | 83.9% |
| high | 47.9% | 0.93% | 62.8% |
| rule of thumb (any bad sector or read error) | 72.6% | 8.6% | not measured |

At the rule's own false alarm rate the model catches 81.2% of failing reports, against the rule's 72.6%.

![What the model catches compared with a rule of thumb, and whether its percentages are true](docs/figures/disks.png)

### Bearings: is it damaged

A damaged bearing knocks. The knocks are hard to see in the raw vibration and easy to see in how often they repeat.

![Healthy and damaged vibration and their envelope spectra](docs/figures/vibration.png)

Each test uses a damage size the model never saw. Telling damaged from healthy holds up; naming the damaged part is
right only about two times in three, so treat that as a hint.

![Accuracy on a damage size never seen in training](docs/figures/bearings.png)

### Machine fleet and machine tool

| Fleet component | Precision | Recall | Failures warned |
|---|---|---|---|
| 1 | 97.6% | 99.0% | 37 of 38 |
| 2 | 100% | 98.6% | 69 of 71 |
| 3 | 92.2% | 100% | 28 of 28 |
| 4 | 99.1% | 99.4% | 40 of 40 |

| Tool failure | Cases | Caught | Alarms that were right |
|---|---|---|---|
| any | 339 | 77% | 93% |
| heat | 115 | 99% | 100% |
| power | 95 | 84% | 88% |
| overstrain | 98 | 94% | 97% |

The fleet data is simulated and plants a clear signal before each failure: do not expect these numbers from a real
factory.

![Failures warned and alarms that were right](docs/figures/fleet-and-tools.png)

<details>
<summary>How the inputs move together</summary>

![Fleet inputs](docs/figures/fleet-correlation.png)

![Machine tool readings and failures](docs/figures/tool-correlation.png)

</details>

### Any machine log: where did it change

It learns what normal looks like from the healthy start of your own file, so it needs no failure examples. It is
measured on six real failures of a metro train's air compressor.

![A compressor air leak as the detector saw it](docs/figures/log-example.png)

![When the alarm came on, for each of six failures](docs/figures/anomalies.png)

For four failures the alarm was already on when they began; the other two came 20 minutes and 30 hours late.

## The data

| Check | Data set | Kind | Size used | Terms |
|---|---|---|---|---|
| Jet engine | [NASA C-MAPSS](https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/) | NASA's simulation | 709 engines to train, 707 to test | cite the authors |
| Machine fleet | [Microsoft Azure predictive maintenance](https://www.kaggle.com/datasets/arnabbiswas1/microsoft-azure-predictive-maintenance) | **simulated** | 100 machines, one year, hourly | see source |
| Machine tool | [AI4I 2020](https://doi.org/10.24432/C5HS5C) | **synthetic** | 10,000 readings | CC BY 4.0 |
| Hard disk | [Backblaze Drive Stats](https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data) | real | four quarters, Q4 2025 to Q3 2026 | free with attribution, not for sale |
| Bearing | [Case Western Reserve University](https://engineering.case.edu/bearingdatacenter) | real test rig | 40 recordings, 2,291 windows | see source |
| Any machine log | [MetroPT-3](https://doi.org/10.24432/C5VW3R), [MetroPT2](https://doi.org/10.5281/zenodo.7766691) | real | 6 failures, test only | CC BY 4.0 |

No data is committed. Where to get each file, and its SHA-256, are in [`data/README.md`](data/README.md).

## The app

| | |
|---|---|
| ![The to-do list](docs/screenshots/todo.png) | ![Machine fleet page](docs/screenshots/fleet.png) |
| ![Hard disk page](docs/screenshots/disk.png) | ![Bearing page](docs/screenshots/bearing.png) |
| ![Jet engine page](docs/screenshots/engine.png) | ![Replacement planner page](docs/screenshots/parts.png) |
| ![Machine log page in Arabic](docs/screenshots/log-arabic.png) | |

- **To-do list:** everything found, most urgent first; mark done with a note, reopen, delete, export to CSV.
- **Machine history:** a machine's name opens everything checked under it, with its vibration over time.
- **Labels and phones:** print a QR label for a machine, and scanning it opens that history. The site can be added
  to a phone's home screen. It needs a connection: the checks run on the server.
- **Examples:** every check has a file to try it with.
- **Accounts:** open sign-up or admin-created, recovery code for a forgotten password, two-step sign-in, API keys,
  account deletion, audit log. A demo can be entered without an account.
- **Ten languages:** English, Arabic (right to left), German, Spanish, French, Hindi, Italian, Portuguese, Russian,
  Chinese. The translations are machine made.
- **Errors in plain words:** what happened and what to do, never a code. A test fails when a server message has no
  translation.
- **Accessibility:** checked with axe up to WCAG 2.2 AAA on every page, at 320, 768 and 1280 px, light and dark,
  English and Arabic. It has not been tested by a person using a screen reader.

No check depends on the country you are in, so there is no country setting.

## Architecture

```mermaid
flowchart LR
    user([Browser or script]) --> proxy["nginx<br/>limits, load balancing, static app"]
    proxy --> api["FastAPI replicas<br/>keep no state"]
    api --> db[("PostgreSQL<br/>accounts, to-do list")]
    api --> redis[("Redis<br/>shared rate limits")]
    api --> models[("Sealed model files<br/>LightGBM, ONNX")]
```

One check, from the button to the answer:

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as nginx
    participant A as API
    participant M as Model
    participant D as PostgreSQL
    B->>P: POST /api/v1/bearings/check (recording)
    P->>P: per-address and size limits
    P->>A: least busy replica
    A->>A: host, size, sign-in, per-user limit
    A->>A: read the file, refuse what cannot be judged
    A->>M: features, prediction
    A->>D: keep what needs doing, never the file
    A-->>B: result and what to do next
```

The code is layered (routes, services, domain interfaces, infrastructure), with one package per check: a new check is
a new package, a route and a page. Layers and the decisions behind them: [architecture](docs/architecture.md).

| Part | Built with |
|---|---|
| Models | LightGBM, PyTorch and scikit-learn (training only), ONNX Runtime, SciPy |
| API | FastAPI, Pydantic, SQLAlchemy, PostgreSQL or SQLite, Redis |
| Web | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query |
| Delivery | Docker, nginx, GitHub Actions, Terraform (AWS, Azure, Google Cloud); Vercel and Neon for the demo |

## Run it

With Docker:

```bash
cp .env.example .env        # fill in the three secrets
docker compose up --build   # then open http://localhost:8080
```

Without Docker (Python 3.13, Node 26):

```bash
python -m venv .venv && . .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e .
(cd frontend && npm ci && npm run build)
FORESIGHT_STATIC_DIR=frontend/dist FORESIGHT_ADMIN_PASSWORD=choose-a-long-one \
  uvicorn --factory app.main:create_app --app-dir backend    # http://localhost:8000
```

<details>
<summary>Train the models yourself</summary>

Put the data sets where [`data/README.md`](data/README.md) says, then:

```bash
pip install -e ".[train,dev]"
python -m foresight_ml.engines.train  --data data/raw/cmapss
python -m foresight_ml.fleet.train    --data data/raw/fleet
python -m foresight_ml.tools.train    --data data/raw/ai4i/ai4i2020.csv
python -m foresight_ml.bearings.train --data data/raw/cwru
python -m foresight_ml.anomaly.evaluate --data data/raw/metropt
python -m foresight_ml.disks.data data/raw/backblaze/data_Q4_2025.zip data/bb_Q4_2025.parquet   # once per quarter
python -m foresight_ml.disks.train --train data/bb_Q4_2025.parquet data/bb_Q1_2026.parquet \
  --valid data/bb_Q2_2026.parquet --test data/bb_Q3_2026.parquet
```

The executed [notebooks](notebooks) walk through the data and the results.

</details>

## API

| Method and path | Does |
|---|---|
| `POST /api/v1/engines/check` | Flights left for each engine in a table |
| `POST /api/v1/fleet/check` | Machines most likely to lose a component in the next day |
| `POST /api/v1/tools/check` | Risk of one tool setting, and safer changes |
| `POST /api/v1/disks/check` | Risk from a SMART report |
| `POST /api/v1/bearings/check` | Damage in a vibration recording |
| `POST /api/v1/logs/check` | Periods where a log stopped behaving like itself |
| `POST /api/v1/parts/check` | When to replace a kind of part, and which are due |
| `POST /api/v1/vibration/check` | Zone of one vibration reading, and whether it has climbed |
| `GET /api/v1/checks`, `/checks/summary`, `/checks/export.csv` | The to-do list; `?asset=` gives one machine's history |
| `PATCH`, `DELETE /api/v1/checks/{id}` | Mark done, reopen, delete |
| `/api/v1/auth/...` | Sign in, register, recover, two-step, API keys |
| `GET /healthz`, `/readyz` | Is it up, is it ready |

The interactive reference is at `/docs` outside production. A script uses a key from the account page:

```bash
curl -X POST http://localhost:8080/api/v1/tools/check \
  -H "Authorization: Bearer $FORESIGHT_API_KEY" -H "Content-Type: application/json" \
  -d '{"grade": "L", "air_c": 25, "process_c": 35, "speed_rpm": 1500, "torque_nm": 55, "wear_min": 200}'
```

<details>
<summary>Configuration</summary>

Settings are environment variables starting with `FORESIGHT_` (or a `.env` file).

| Variable | Default | |
|---|---|---|
| `JWT_SECRET` | random in development | At least 32 characters; required in production |
| `ADMIN_PASSWORD` | none | Creates the first administrator |
| `DATABASE_URL` | SQLite file | PostgreSQL in the stack |
| `RATE_LIMIT_STORAGE` | in memory | `redis://…` to share limits across replicas |
| `SIGNUP`, `DEMO` | `false` | Open registration, password-less demo |
| `ALLOWED_HOSTS`, `CORS_ORIGINS` | localhost | |
| `LIMIT_DEFAULT`, `LIMIT_LOGIN`, `LIMIT_PREDICT`, `LIMIT_SIGNUP` | 300/min, 10/min, 60/min, 5/hour | |
| `MAX_BODY_BYTES` | 12,000,000 | |

</details>

## Security

Argon2id passwords, short-lived tokens with single-use refresh cookies, optional two-step sign-in, rate limits at
the proxy and per user, strict headers, per-account isolation, spreadsheet-safe exports, sealed model files and an
audit log. The [threat model](docs/security/threat-model.md) maps each threat (injection, cross-site scripting and
request forgery, stolen tokens, hostile uploads and more) to its defence and how it is tested.

A pull request can be merged only when all of this passes:

```mermaid
flowchart LR
    pr([Pull request]) --> quality["Lint, types,<br/>API and web tests"]
    pr --> code["CodeQL, Bandit,<br/>dependency audit, secret scan"]
    pr --> images["Container build and test,<br/>Trivy, OWASP ZAP"]
    pr --> terraform["Terraform for 3 clouds,<br/>tests and Checkov"]
    quality --> main([main])
    code --> main
    images --> main
    terraform --> main
    main --> release["Tagged release,<br/>container images"]
```

[Code review checklist](docs/security/code-review-checklist.md) · [Reporting a problem](SECURITY.md)

## Performance

[Load test](.github/workflows/load-test.yml) in CI: 30 clients sending checks and list requests without a pause for
90 seconds, everything (the load generator too) on one shared GitHub runner.

| | 1 API replica | 3 API replicas |
|---|---|---|
| Requests answered | 1,999 | 8,518 |
| Failed | 0 | 0 |
| Requests per second | 22 | 95 |
| Median response | 680 ms | 200 ms |
| 95th percentile | 7.6 s | 1.1 s |

Ranking jet engines is by far the heaviest request (median 7.9 s on one replica under this load, 1.2 s on three); a
single tool or disk check takes about 0.2 s with three replicas. The API keeps no state, so more replicas answer more.

## Deploy to the cloud

[`Dockerfile.vercel`](Dockerfile.vercel) is the whole app in one container, for hosts that run a container from a
repository. The live demo runs it on Vercel with a Neon Postgres database; set `FORESIGHT_DATABASE_URL` (or
`DATABASE_URL`), `FORESIGHT_JWT_SECRET`, `FORESIGHT_ADMIN_PASSWORD`, `PORT=8000` and `FORESIGHT_ALLOWED_HOSTS`. The
host limits a request to about 4.5 MB, so the browser sends large uploads compressed.

For production, [`infra/`](infra) has Terraform for AWS, Azure and Google Cloud: private database and cache, a
firewall, autoscaling, alarms and secrets that stay out of the state file. These stacks are tested against mocked
clouds in CI and have **not** been applied to a real account.

## Project structure

```text
ml/foresight_ml/   one package per check: features, training, prediction
backend/app/       API: routes, services, domain interfaces, infrastructure
frontend/src/      React app: pages, components, translations
artifacts/         trained models and their measured results
deploy/, infra/    containers, proxy, end-to-end checks, Terraform
loadtest/          Locust load test
docs/, notebooks/  explanations, figures, executed analysis
```

## Development

```bash
pip install -e ".[train,dev]"
ruff check . && ruff format --check . && pytest
cd frontend && npm ci && npm run lint && npm test && npm run build
```

Contributions follow [CONTRIBUTING.md](CONTRIBUTING.md): an issue, a branch, a pull request with green checks.

## Limitations

- The fleet data is simulated and the machine tool data synthetic; the engine data is NASA's simulation. Expect
  weaker results on real machines.
- The bearing model learnt from one test rig; the disk model from data-centre disks.
- Nothing here replaces an inspection by someone qualified, above all where lives depend on it.

## Licence

Code: [MIT](LICENSE). Each data set keeps its own terms; see [The data](#the-data). Disk data is from Backblaze Drive
Stats.
