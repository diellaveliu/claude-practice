# Eval: message -> todo title

Tests a prompt that turns a free-text message ("Remind me to buy milk tomorrow")
into a todo title (`buy milk`), or `null` when the message contains no task.

- `cases.json` — 12 cases: input + expected title (9 typical, 3 with no task).
- `prompt_v1.txt` — first, naive prompt.
- `prompt_v2.txt` — improved prompt (explicit rules + "return null if there is no task").
- `run_eval.py` — runs a prompt on every case, grades by exact match (after lowercasing
  and trimming), prints the score, saves `results/<prompt>__<backend>.json`.
  Exit code is 1 when the score is below `--threshold` (default 90%).

## Run

From this folder (`eval/`), no packages needed for the first two backends:

```powershell
# Uses your logged-in Claude Code, no API key (the `claude` command must work in the terminal)
python run_eval.py --prompt prompt_v1.txt --backend cli
python run_eval.py --prompt prompt_v2.txt --backend cli

# Uses the Anthropic API: needs `pip install anthropic` and ANTHROPIC_API_KEY set
python run_eval.py --prompt prompt_v2.txt --backend api --model claude-sonnet-5-5

# Offline fake "model" to test the script itself (not a real evaluation)
python run_eval.py --prompt prompt_v2.txt --backend mock
```

## Results so far (backend `cli`, model `sonnet`)

| Prompt | Typical | No task | Score |
|---|---|---|---|
| prompt_v1 | 5/9 | 0/3 | 5/12 = 42% |
| prompt_v2 | 9/9 | 3/3 | 12/12 = 100% |

v1 failed because it never said to drop time words ("tomorrow", "by Friday") and never said what to
do when there is no task, so the model invented one. v2 fixes both.

## Add a case
Append `{"id": "...", "category": "...", "input": "...", "expected": "..."}` to `cases.json`
(`"expected": null` means "no task"), then rerun.
