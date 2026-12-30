Щоб запустити `/home/misteryboxkramatorsk/bq-report/send_report.py` вручну або через `cron`, використовуйте інтерпретатор Python з вашого віртуального середовища `.venv` і явно задайте локаль `UTF-8`.

1. **Перевірте наявність файлу та прав:** 1 хв.
Виконайте в SSH-терміналі VM:

```bash
ls -la /home/misteryboxkramatorsk/bq-report/send_report.py /home/misteryboxkramatorsk/bq-report/.venv/bin/python

```

*Verification:* Обидва шляхи існують, а `.venv/bin/python` має прапор виконання (`x`).


2. **Запустіть скрипт вручну з логуванням:** 1–2 хв.
```bash
LC_ALL=C.UTF-8 LANG=C.UTF-8 /home/misteryboxkramatorsk/bq-report/.venv/bin/python /home/misteryboxkramatorsk/bq-report/send_report.py 2>&1 | tee -a /home/misteryboxkramatorsk/bq-report/run.log

```

*Verification:* Команда завершиться з кодом `0` (перевіряється через `echo $?`), у `run.log` з’явиться свіжий вивід, а в групі Signal — повідомлення.


3. **Налаштуйте періодичний запуск через cron:** 1 хв.
Відкрийте `crontab -e` і додайте рядок (наприклад, щодня о `09:00`):

```cron
0 9 * * * LC_ALL=C.UTF-8 LANG=C.UTF-8 /home/misteryboxkramatorsk/bq-report/.venv/bin/python /home/misteryboxkramatorsk/bq-report/send_report.py >> /home/misteryboxkramatorsk/bq-report/run.log 2>&1

```

*Verification:* `crontab -l` показує доданий рядок, а після очікуваного часу `tail -n 20 /home/misteryboxkramatorsk/bq-report/run.log` містить запис нового запуску.
