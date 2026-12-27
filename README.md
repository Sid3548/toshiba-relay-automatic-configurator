# Toshiba Relay Automatic Configurator

Setting up a protection relay means naming and linking hundreds of inputs, outputs and settings by hand. This tool prepares the first draft for you and lists everything an engineer needs to check.

It works on files exported from **GR-TIEMS**, Toshiba's relay configuration software, for GR-200 series relays.

> **All output is a draft.** A qualified relay engineer must check and approve it before use. This tool never connects to a relay.

## How it works

```mermaid
flowchart LR
    A[Project documents] --> C[Command-line tool]
    B[Finished export of a similar relay] --> C
    C --> D[Draft configuration files]
    C --> E[Check list]
    D --> F[Relay engineer reviews]
    E --> F
    F --> G[Approved import in GR-TIEMS]
```

1. **Start from a similar relay.** Its finished export is the starting point.
2. **Read the new relay's requirements** from the project documents.
3. **Match every channel** by what the signal means, not just how it is spelled.
4. **Move linked settings** when a signal has moved to another channel.
5. **Rate every channel** and give the reason:

   | Rating | Meaning |
   |---|---|
   | AGREED | The sources match |
   | CHECK | Probably right, but something needs a look |
   | DECIDE | The sources conflict. An engineer must choose |
   | SPARE | Looks unused. Confirm it |

6. **Write the draft files** and a summary with the most important checks at the top.

If the relay model does not match, it does not write a settings file. If it is unsure about a link, it keeps the original value and flags it.

## How you control it

**The tool is a command-line program (CLI).** You run it with Python in a terminal, or an AI agent runs the same commands for you. It has no window or buttons.

**GR-TIEMS is separate.** It is a normal Windows program, and we don't know of a command line for it. The two exchange CSV files:

| Step | Where | Who |
|---|---|---|
| Export the similar relay to CSV | GR-TIEMS | A person |
| Make the draft and check list | This tool | You or an AI agent |
| Review and approve | Check list | Relay engineer |
| Import the approved files | GR-TIEMS, with an authorised login | Relay engineer |

This tool does not click through GR-TIEMS, log in to it, or load anything into a relay.

## Setup

You need Python 3.

```
pip install -r requirements.txt
python tools/test_pipeline.py
```

## Commands

| Command | What it does |
|---|---|
| `python tools/pipeline.py <job folder>` | Makes a draft and check list |
| `python tools/settings_csv.py diff A.csv B.csv` | Shows the differences between two relays' settings |
| `python tools/settings_csv.py check FILE.csv` | Finds values outside their allowed range |
| `python tools/settings_csv.py engineered FILE.csv` | Finds settings that were changed from an unused group |
| `python tools/test_pipeline.py` | Tests the code |

## Make a draft

1. Create a job folder outside this repository and put your input files in it. Name the similar relay's two exports `similar_io.csv` and `similar_setting.csv`.
2. Add a `job.json` file:

   ```json
   {
     "device": "DEV_101A",
     "bay": "BAY-1",
     "number": "101",
     "pdf": "project.pdf",
     "list": "signals.xlsx",
     "template": "similar"
   }
   ```

3. Run `python tools/pipeline.py "path/to/job"`.
4. Open `review9/SUMMARY.md` in the job folder and start with "Check these first".

If something important is missing or does not match, the tool stops with a `[BLOCK]` message that says why. Rename `review9` before running the job again.

| Result | What it holds |
|---|---|
| `SUMMARY.md` | Start here |
| `review.csv` | Every channel, its rating and the reason |
| `wiring.csv` | Links that moved or need checking |
| `questions.csv` | Decisions for the engineer |
| `DRAFT_NOT_APPROVED/` | Draft files and a log of every change |

## Where your files go

Everything runs on your own PC by default. There is one optional exception: with `ALLOW_PAGE_READ=1` set, the tool can send selected document pages to an OpenAI model through the Codex CLI. Only turn it on if you are allowed to share those pages.

## Limits

- Protection values are copied from the similar relay, never calculated.
- Interlocks must be entered by hand.
- Moved signals can be matched wrongly, which is why the check list matters.
- The document reader expects one particular layout. Others may need code changes.
- Only Toshiba GR-200 series exports are supported.

## AI agents

[AGENTS.md](AGENTS.md) lists what an agent can do here and the rules it must follow.
