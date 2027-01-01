import os
import re
import subprocess
import time
from datetime import datetime
from google.cloud import bigquery

PROJECT_ID = "ew-anal-data-view"
LOCATION = "EU"  # замініть на регіон view або приберіть location=...
SIGNAL_ACCOUNT = os.environ["SIGNAL_ACCOUNT"]
SIGNAL_CLI = "/usr/local/bin/signal-cli"

BATCH_SIZE = 8
MAX_MESSAGE_CHARS = 3500  # безпечний ліміт для одного повідомлення signal-cli
SEND_DELAY_SEC = 1.5  # пауза між повідомленнями в групу

REPORTS = [
    {
        "name": "fpv_events",
        "group_id": os.environ["SIGNAL_GROUP_ID_1"],
        "query": """
SELECT *
FROM `ew-anal-data-view.fpv.v_events_export`
LIMIT 50
""",
    },
    {
        "name": "second_report",
        "group_id": os.environ["SIGNAL_GROUP_ID_2"],
        "query": """
SELECT *
FROM `ew-anal-data-view.fpv.v_other_events_export`
LIMIT 50
""",
    },
]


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


def _format_row_block(row) -> str:
    values = list(row.values())
    vals = [values[i] if i < len(values) else None for i in range(7)]
    return "\n".join([
        f"Тип: {_clean_text(vals[0])}",
        f"Час виявлення: {_format_dt(vals[2])}",
        f"Назва: {_clean_text(vals[1])}",
        f"Зауваження штабу: {_clean_text(vals[3])}",
        f"MGRS: {_format_mgrs(vals[4])}",
        f"Коментар: {_clean_text(vals[5])}",
        f"Примітка: {_clean_text(vals[6])}",
    ])


def _split_oversized_block(block: str, max_chars: int) -> list[str]:
    """Ріже один надто довгий запис по рядках або символах без втрати тексту."""
    if len(block) <= max_chars:
        return [block]

    parts: list[str] = []
    current_lines: list[str] = []
    current_len = 0

    for line in block.splitlines():
        line_len = len(line) + (1 if current_lines else 0)
        if current_lines and current_len + line_len > max_chars:
            parts.append("\n".join(current_lines))
            current_lines = []
            current_len = 0

        if len(line) > max_chars:
            for i in range(0, len(line), max_chars):
                parts.append(line[i:i + max_chars])
        else:
            current_lines.append(line)
            current_len += line_len

    if current_lines:
        parts.append("\n".join(current_lines))

    total = len(parts)
    return [f"{part} [{idx + 1}/{total}]" for idx, part in enumerate(parts)]


def _split_batch_by_length(
    blocks: list[str],
    max_message_chars: int = MAX_MESSAGE_CHARS,
) -> list[list[str]]:
    """
    Якщо пакет із <= BATCH_SIZE блоків не влазить у max_message_chars,
    дробить його на менші частини по межі блоків/рядків.
    """
    separator = "\n\n\n"
    chunks: list[list[str]] = []
    current_blocks: list[str] = []
    current_len = 0

    for block in blocks:
        sub_blocks = _split_oversized_block(block, max_message_chars)
        for sub_block in sub_blocks:
            sep_len = len(separator) if current_blocks else 0
            if current_blocks and current_len + sep_len + len(sub_block) > max_message_chars:
                chunks.append(current_blocks)
                current_blocks = [sub_block]
                current_len = len(sub_block)
            else:
                current_blocks.append(sub_block)
                current_len += sep_len + len(sub_block)

    if current_blocks:
        chunks.append(current_blocks)

    return chunks


def fetch_report_batches(
    client: bigquery.Client,
    query: str,
    batch_size: int = BATCH_SIZE,
    max_message_chars: int = MAX_MESSAGE_CHARS,
) -> list[str]:
    rows = list(client.query(query, location=LOCATION).result())
    if not rows:
        return ["Даних немає."]

    blocks = [_format_row_block(row) for row in rows]
    separator = "\n\n\n"

    final_chunks: list[list[str]] = []
    for idx in range(0, len(blocks), batch_size):
        raw_batch = blocks[idx:idx + batch_size]
        raw_body = separator.join(raw_batch)
        if len(raw_body) <= max_message_chars:
            final_chunks.append(raw_batch)
        else:
            final_chunks.extend(_split_batch_by_length(raw_batch, max_message_chars))

    return [separator.join(chunk)[:max_message_chars] for chunk in final_chunks]


def send_signal_group(group_id: str, message: str) -> None:
    env = os.environ.copy()
    env["PATH"] = "/usr/local/bin:/usr/bin:/bin"
    cmd = [
        SIGNAL_CLI,
        "-a",
        SIGNAL_ACCOUNT,
        "send",
        "-g",
        group_id,
        "-m",
        message,
    ]
    subprocess.run(cmd, check=True, env=env, text=True)


def main() -> None:
    client = bigquery.Client(project=PROJECT_ID)

    for report_idx, report in enumerate(REPORTS):
        messages = fetch_report_batches(
            client=client,
            query=report["query"],
            batch_size=BATCH_SIZE,
            max_message_chars=MAX_MESSAGE_CHARS,
        )
        for msg_idx, msg in enumerate(messages):
            send_signal_group(report["group_id"], msg)
            is_last_overall = (
                report_idx == len(REPORTS) - 1 and msg_idx == len(messages) - 1
            )
            if not is_last_overall:
                time.sleep(SEND_DELAY_SEC)


if __name__ == "__main__":
    main()
