# Guide for agents

## What you can do

| Task | Command |
|---|---|
| Prepare a draft configuration | `python tools/pipeline.py <job folder>` |
| Compare two settings files | `python tools/settings_csv.py diff A.csv B.csv` |
| Check values against their allowed range | `python tools/settings_csv.py check FILE.csv` |
| Test the code | `python tools/test_pipeline.py` |

## Rules

- Never invent protection values.
- Never write to a relay or import a draft without an engineer's approval.
- Never guess or bypass a password.
- Never commit job files or results.
- When unsure, flag it for the engineer.
