import os
import subprocess
from google.cloud import bigquery

PROJECT_ID = "ew-anal-data-view"
LOCATION = "EU"  # замініть на регіон view або приберіть location=...
SIGNAL_ACCOUNT = "+380XXXXXXXXX"
SIGNAL_GROUP_ID = "REAL_BASE64_GROUP_ID_FROM_LISTGROUPS"
SIGNAL_CLI = "/usr/local/bin/signal-cli"

QUERY = """
SELECT *
FROM `ew-anal-data-view.fpv.v_events_export`
LIMIT 20
"""


def fetch_report() -> str:
    client = bigquery.Client(project=PROJECT_ID)
    rows = list(client.query(QUERY, location=LOCATION).result())
    if not rows:
        return "Даних немає."

    headers = list(rows[0].keys())
    lines = [" | ".join(headers)]
    for row in rows:
        lines.append(" | ".join(str(row[h]) for h in headers))

    text = "\n".join(lines)
    # Обмежуємо довжину, щоб повідомлення не обрізалося або не перевантажувало клієнт
    return text[:3500]


def send_signal_group(message: str) -> None:
    env = os.environ.copy()
    env["PATH"] = "/usr/local/bin:/usr/bin:/bin"
    cmd = [
        SIGNAL_CLI,
        "-a",
        SIGNAL_ACCOUNT,
        "send",
        "-g",
        SIGNAL_GROUP_ID,
        "-m",
        f"Звіт v_events_export:\n{message}",
    ]
    subprocess.run(cmd, check=True, env=env, text=True)


def main() -> None:
    report = fetch_report()
    send_signal_group(report)


if __name__ == "__main__":
    main()