"""Turn Locust's CSV statistics into a Markdown table: python loadtest/report.py results_stats.csv"""

import csv
import sys

print("| Request | Count | Failures | Requests/s | p50 ms | p95 ms | p99 ms |")
print("|---|---|---|---|---|---|---|")
with open(sys.argv[1], newline="", encoding="utf-8") as file:
    for row in csv.DictReader(file):
        name = f"{row['Type']} {row['Name']}".strip()
        print(
            f"| {name} | {row['Request Count']} | {row['Failure Count']} | {float(row['Requests/s']):.1f} "
            f"| {row['50%']} | {row['95%']} | {row['99%']} |"
        )
