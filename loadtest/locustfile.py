"""Capacity test: every simulated client sends its next request as soon as the last one returns.

    FORESIGHT_ADMIN_PASSWORD=... locust -f loadtest/locustfile.py --headless \\
        --users 30 --spawn-rate 10 --run-time 60s --host http://localhost:8080

Raise the rate limits for the run (see .github/workflows/load-test.yml), or you measure the limiter.
"""

# ruff: noqa: S311 - made-up readings for load, nothing secret
import os
import random
from pathlib import Path

import requests
from locust import HttpUser, constant, events, task

EXAMPLES = Path(__file__).resolve().parents[1] / "frontend" / "public" / "examples"
TABLES = ("telemetry", "errors", "maintenance", "machines")
FLEET = {name: (EXAMPLES / f"{name}.csv").read_bytes() for name in TABLES}
DISK = (EXAMPLES / "disk.txt").read_text(encoding="utf-8")
PARTS = (EXAMPLES / "parts.csv").read_bytes()
ENGINES = (EXAMPLES / "engines.txt").read_bytes()
SESSION: dict = {}


@events.test_start.add_listener
def sign_in(environment, **_):
    # One shared token: this measures the checks, not the sign-in limit.
    credentials = {"username": "admin", "password": os.environ["FORESIGHT_ADMIN_PASSWORD"]}
    response = requests.post(f"{environment.host}/api/v1/auth/login", json=credentials, timeout=15)
    response.raise_for_status()
    SESSION["headers"] = {"Authorization": f"Bearer {response.json()['access_token']}"}


class Client(HttpUser):
    wait_time = constant(0)

    @task(10)
    def tool(self):
        body = {
            "grade": random.choice("LMH"),
            "air_c": 25,
            "process_c": 35,
            "speed_rpm": random.uniform(1200, 2500),
            "torque_nm": random.uniform(20, 70),
            "wear_min": random.uniform(0, 240),
        }
        self.client.post("/api/v1/tools/check", json=body, headers=SESSION["headers"])

    @task(5)
    def disk(self):
        self.client.post("/api/v1/disks/check", json={"report": DISK}, headers=SESSION["headers"])

    @task(2)
    def fleet(self):
        files = {name: (f"{name}.csv", data) for name, data in FLEET.items()}
        self.client.post("/api/v1/fleet/check", files=files, headers=SESSION["headers"])

    @task(3)
    def vibration(self):
        body = {
            "velocity": random.uniform(0, 10),
            "size": "medium",
            "support": random.choice(["rigid", "flexible"]),
        }
        self.client.post("/api/v1/vibration/check", json=body, headers=SESSION["headers"])

    @task(2)
    def parts(self):
        costs = {"planned_cost": "200", "failure_cost": "1500", "look_ahead": "500"}
        files = {"history": ("parts.csv", PARTS)}
        self.client.post("/api/v1/parts/check", files=files, data=costs, headers=SESSION["headers"])

    @task(2)
    def engines(self):
        files = {"readings": ("engines.txt", ENGINES)}
        self.client.post("/api/v1/engines/check", files=files, headers=SESSION["headers"])

    @task(2)
    def todo(self):
        self.client.get("/api/v1/checks?limit=25", headers=SESSION["headers"], name="/api/v1/checks")

    @task(1)
    def summary(self):
        self.client.get("/api/v1/checks/summary", headers=SESSION["headers"])
