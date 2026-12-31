import os
import subprocess
from google.cloud import bigquery
import re
from datetime import datetime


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




def _format_dt(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    text = str(value).strip()
    if "T" in text:
        text = text.split(".", 1)[0].replace("T", " ", 1)
    return text[:19]


def _format_mgrs(value) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    match = re.search(r"POINT\s*\(([^)]+)\)", text, flags=re.IGNORECASE)
    return match.group(1).strip() if match else text


def _clean_text(value) -> str:
    return "" if value is None else str(value).strip()


def fetch_report() -> str:
    client = bigquery.Client(project=PROJECT_ID)
    rows = list(client.query(QUERY, location=LOCATION).result())
    if not rows:
        return "Даних немає."

    blocks = []
    for row in rows:
        values = list(row.values())
        vals = [values[i] if i < len(values) else None for i in range(7)]

        block = "\n".join([
            f"Тип: {_clean_text(vals[0])}",
            f"Час виявлення: {_format_dt(vals[1])}",
            f"Назва: {_clean_text(vals[2])}",
            f"Зауваження штабу: {_clean_text(vals[3])}",
            f"MGRS: {_format_mgrs(vals[4])}",
            f"Коментар: {_clean_text(vals[5])}",
            f"Примітка: {_clean_text(vals[6])}",
        ])
        blocks.append(block)

    text = "\n\n\n".join(blocks)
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
