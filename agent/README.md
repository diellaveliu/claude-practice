# Repo guide agent (Claude Platform 101 → feature)

An agent that answers questions about **this repository** ("where is dark mode
stored?") by exploring it with tools. It is the "agent loop" lesson made concrete:
**we own the loop and the tools, Claude owns the reasoning.**

```
question ─► Claude ─► stop_reason == "tool_use"? ─yes─► our code runs the tool
              ▲                                          │ list_dir / search_text / read_file
              └──────────── tool_result ◄────────────────┘ (read-only, sandboxed to the repo)
                                no ─► end_turn → final answer
```

The repo is never pasted into the prompt: the agent searches, opens only what it
needs, and answers (**just-in-time context**).

## Lesson → code map (`repo_guide.py`)

| Platform 101 idea | Where |
|---|---|
| Request anatomy: model, max_tokens, system, tools, messages | `call_model()` |
| Client tools run by our code; descriptions drive tool choice | `TOOLS`, `RepoTools` |
| Agent loop on `stop_reason` | `run_agent()` |
| Handle *every* stop reason (`max_tokens` never blindly retried) | `run_agent()` |
| `response.content` is a list of blocks | `text_of()` |
| `response.usage` | `Usage` |
| Prompt caching of the stable prefix | `cache_control` in `call_model()` |
| Just-in-time context | `search_text` + `read_file` |
| Errors returned to the model so it can recover | `RepoTools.execute()` |
| Runaway-loop guard | `max_turns` |
| Thinking effort (optional) | `--effort` |

Safety: tools are read-only, paths cannot escape the repo root, file reads are
capped at 4000 characters, search at 20 hits, and `node_modules`/`.git`/`.venv` are skipped.

## Run it

```powershell
# Offline demo with a fake model (no API key, no server):
python agent\repo_guide.py "Where is the 'data-theme' attribute set?"

# Real Claude (needs a key; `pip install anthropic` first):
$env:ANTHROPIC_API_KEY = "sk-ant-..."
python agent\repo_guide.py --backend api "How does the theme switching work?"
```

## Tests (offline)

```powershell
python -m unittest discover -s agent -v
```

15 tests: tool behaviour (search, truncation, skipped folders, path-escape
blocked, errors returned) and the loop (tool_use→continue, end_turn→stop,
max_tokens not retried, refusal/unknown reasons, turn cap, tool_result id, mock flow).

## Honest limits

- `--backend api` is **not tested** against real Claude (no API key available);
  only the loop logic is, via fakes. `--effort` (sent as `output_config.effort`
  via `extra_body`) is also untested.
- The mock model only picks a keyword, searches and opens the first hit. It shows
  the loop's shape, not intelligence, and can open the wrong file.
- No memory or compaction: the whole conversation is resent each turn (fine for short runs).
