# Foresight: predictive maintenance

Find out what is about to break, while there is still time to plan the repair.

**[Try it live](https://foresight-maintenance.vercel.app)**: press *Try the demo*. No account needed, and every check has an example file. Free hosting, so the first page can take a few seconds to wake.

[![CI](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/ci.yml/badge.svg)](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/ci.yml)
[![Security](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/security.yml/badge.svg)](https://github.com/GeorgeEkramy/predictive-maintenance-rul/actions/workflows/security.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776ab)
![React 19](https://img.shields.io/badge/react-19-149eca)
[![License: MIT](https://img.shields.io/badge/license-MIT-2da44e)](LICENSE)

Six machine learning checks, a vibration-zone check and a replacement planner behind one to-do list: upload a log,
paste a disk report or type a machine's settings, and get back what is in trouble, how sure it is and what to do
next. It covers the whole path: data, model selection, a hardened API, a React app in ten languages, containers, load and security testing, and Terraform for
AWS, Azure and Google Cloud.

![The to-do list: what needs doing, most urgent first](docs/screenshots/todo.png)

## The six checks

| Check | Answers | You give it | Measured on unseen data |
|---|---|---|---|
| Jet engine | How many flights are left | Sensor readings per flight | About 10 flights of error within the last 125 (NASA's 707 test engines) |
| Machine fleet | Which component fails in the next day | Four CSV logs | Warned before 174 of 177 failures (simulated data) |
| Machine tool | Will this setting wear or break the tool | Six numbers | Caught 77% of failures, 93% of alarms right (synthetic data) |
| Hard disk | Will it fail within a month | A pasted SMART report | Flagged 84% of failing disks, 5% of healthy reports |
| Bearing | Is it damaged, and where | A vibration recording | 99% or better damaged-or-healthy on damage it had not seen |
| Any machine log | Where it stopped behaving like itself | Any numeric CSV | All 6 failures alarmed, 4 of them before they began |

Each number, how it was measured and where the model must not be trusted: [model card](docs/model-card.md).

## Replace parts before they fail, without sensors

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

## Is it shaking too much?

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

## Results and data

Every figure is drawn from the real data and the saved results by [`figures.py`](ml/foresight_ml/figures.py).

### Jet engines

![How three sensors drift as an engine wears out](docs/figures/engine-wear.png)

![Error on NASA's test engines](docs/figures/engines.png)

![How the engine sensors move together](docs/figures/engine-correlation.png)

### Hard disks

![What the model catches compared with a rule of thumb, and whether its percentages are true](docs/figures/disks.png)

### Bearings

A damaged bearing knocks. The knocks are hard to see in the raw vibration and easy to see in how often they repeat.

![Healthy and damaged vibration and their envelope spectra](docs/figures/vibration.png)

![Accuracy on a damage size never seen in training](docs/figures/bearings.png)

### Machine fleet and machine tool

![Failures warned and alarms that were right](docs/figures/fleet-and-tools.png)

<details>
<summary>How the inputs move together</summary>

![Fleet inputs](docs/figures/fleet-correlation.png)

![Machine tool readings and failures](docs/figures/tool-correlation.png)

</details>

### Any machine log

![A compressor air leak as the detector saw it](docs/figures/log-example.png)

![When the alarm came on, for each of six failures](docs/figures/anomalies.png)

## The app

| | |
|---|---|
| ![Machine fleet page](docs/screenshots/fleet.png) | ![Hard disk page](docs/screenshots/disk.png) |
| ![Bearing page](docs/screenshots/bearing.png) | ![Machine log page in Arabic](docs/screenshots/log-arabic.png) |
| ![Jet engine page](docs/screenshots/engine.png) | ![Replacement planner page](docs/screenshots/parts.png) |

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
    proxy --> api["FastAPI replicas"]
    api --> db[("PostgreSQL")]
    api --> redis[("Redis<br/>shared rate limits")]
    api --> models[("Sealed model files")]
```

Layers, a request step by step and the decisions behind them: [architecture](docs/architecture.md).

## Quick start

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

### Train the models yourself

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

## Configuration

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

## Security

Argon2id passwords, short-lived tokens with single-use refresh cookies, optional two-step sign-in, rate limits at
the proxy and per user, strict headers, per-account isolation, spreadsheet-safe exports, sealed model files and an
audit log. CI runs CodeQL, Bandit, dependency audits, secret scanning, Trivy image and Terraform scans, Checkov and
an OWASP ZAP baseline.

[Threat model](docs/security/threat-model.md) · [Code review checklist](docs/security/code-review-checklist.md) ·
[Reporting a problem](SECURITY.md)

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

## Data and licence

Code: [MIT](LICENSE). Each data set keeps its own terms; see [`data/README.md`](data/README.md). Disk data is from
Backblaze Drive Stats.
