"""A minimal eval for the "message -> todo title" prompt.

An eval = cases (input + expected answer) + a run of the prompt on every case
+ a grader that compares the answer with the expected one. Here the grader is
plain code (exact match after normalising), the cheapest and most reliable kind.

Backends (how the model is called):
  api   Anthropic Messages API. Needs `pip install anthropic` and ANTHROPIC_API_KEY.
  cli   Your logged-in Claude Code (`claude -p`). No API key needed.
  mock  A fake offline "model" to test this script itself. NOT a real evaluation.

Examples:
  python run_eval.py --prompt prompt_v1.txt --backend cli
  python run_eval.py --prompt prompt_v2.txt --backend cli
  python run_eval.py --prompt prompt_v2.txt --backend api --model claude-sonnet-5-5
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent


# ---------- backends: (system_prompt, user_message) -> raw text -------------
def call_api(system: str, user: str, model: str) -> str:
    from anthropic import Anthropic  # imported here so other backends don't need it

    client = Anthropic()  # reads ANTHROPIC_API_KEY
    msg = client.messages.create(
        model=model,
        max_tokens=200,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return msg.content[0].text


def call_cli(system: str, user: str, model: str) -> str:
    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    cmd = [
        exe, "-p",
        "--model", model,
        "--system-prompt", system,
        "--tools", "",                 # no tools: we only want a text answer
        "--disable-slash-commands",
        "--no-session-persistence",
    ]
    # Run from an empty temp folder so this project's CLAUDE.md / MCP servers
    # don't leak into the test.
    with tempfile.TemporaryDirectory() as tmp:
        out = subprocess.run(
            cmd, input=user, capture_output=True, text=True, encoding="utf-8",
            cwd=tmp, timeout=120,
        )
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or out.stdout.strip() or "claude -p failed")
    return out.stdout


def call_mock(system: str, user: str, model: str) -> str:
    """Fake model: sloppy when the prompt is short, tidier when it is long."""
    if len(system) < 200:
        return json.dumps({"title": user})
    no_task = ("?" in user and "remind" not in user.lower()) or "day today" in user or "that's all" in user
    if no_task:
        return json.dumps({"title": None})
    t = re.sub(r"^(please add:|todo:)\s*", "", user, flags=re.I)
    t = re.sub(r"\b(remind me to|can you|don't forget to|i need to|i should)\b", "", t, flags=re.I)
    t = re.sub(r"\b(tomorrow|by friday|this evening|next week)\b", "", t, flags=re.I)
    return json.dumps({"title": " ".join(t.split()).strip(" ?.!").lower()})


BACKENDS = {"api": (call_api, "claude-sonnet-5-5"), "cli": (call_cli, "sonnet"), "mock": (call_mock, "mock")}


# ---------- grading ---------------------------------------------------------
def parse_title(raw: str):
    """Take the text between the first { and the last } and read 'title'."""
    try:
        data = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
        return data.get("title"), None
    except (ValueError, AttributeError) as e:
        return None, f"could not parse JSON ({e})"


def normalise(title):
    if title is None:
        return None
    return " ".join(str(title).lower().strip(" .!?").split())


def grade(case: dict, raw: str) -> dict:
    got, error = parse_title(raw)
    passed = error is None and normalise(got) == normalise(case["expected"])
    return {"id": case["id"], "category": case["category"], "input": case["input"],
            "expected": case["expected"], "got": got, "passed": passed, "error": error}


# ---------- main ------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt", required=True, help="prompt file, e.g. prompt_v2.txt")
    ap.add_argument("--backend", choices=BACKENDS, default="cli")
    ap.add_argument("--model", help="model name (default depends on backend)")
    ap.add_argument("--cases", default=str(HERE / "cases.json"))
    ap.add_argument("--threshold", type=float, default=0.9, help="pass bar, 0-1 (default 0.9)")
    args = ap.parse_args()

    call, default_model = BACKENDS[args.backend]
    model = args.model or default_model
    prompt_path = Path(args.prompt)
    if not prompt_path.is_absolute() and not prompt_path.exists():
        prompt_path = HERE / prompt_path
    system = prompt_path.read_text(encoding="utf-8").strip()
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))

    def run_one(case):
        try:
            return grade(case, call(system, case["input"], model))
        except Exception as e:  # a failed call counts as a failed case
            return {"id": case["id"], "category": case["category"], "input": case["input"],
                    "expected": case["expected"], "got": None, "passed": False, "error": str(e)[:200]}

    print(f"prompt={prompt_path.name} backend={args.backend} model={model} cases={len(cases)}\n")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run_one, cases))

    for r in results:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"{mark}  {r['id']}  {r['input']!r}")
        if not r["passed"]:
            print(f"        expected={r['expected']!r}  got={r['got']!r}" + (f"  error={r['error']}" if r["error"] else ""))

    total = len(results)
    passed = sum(r["passed"] for r in results)
    score = passed / total
    print("\nBy category:")
    for cat in sorted({r["category"] for r in results}):
        rs = [r for r in results if r["category"] == cat]
        print(f"  {cat}: {sum(r['passed'] for r in rs)}/{len(rs)}")
    verdict = "OK" if score >= args.threshold else "BELOW THRESHOLD"
    print(f"\nScore: {passed}/{total} = {score:.0%}  (bar {args.threshold:.0%})  -> {verdict}")

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / f"{prompt_path.stem}__{args.backend}.json"
    out_file.write_text(json.dumps({"prompt": prompt_path.name, "backend": args.backend, "model": model,
                                    "score": score, "results": results}, indent=2, ensure_ascii=False),
                        encoding="utf-8")
    print(f"Saved: {out_file.relative_to(HERE.parent)}")
    return 0 if score >= args.threshold else 1


if __name__ == "__main__":
    sys.exit(main())
