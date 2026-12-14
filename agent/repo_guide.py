"""Repo guide agent: answers questions about THIS repository by exploring it.

Example: "Where is the dark theme stored?"  The agent does not get the repo pasted
into the prompt. It searches, opens only the files it needs, then answers.
That is the "just-in-time context" idea from Claude Platform 101.

Platform 101 concepts and where they live:
  * request anatomy (model, max_tokens, system, tools, messages) -> call_model()
  * client tools run by OUR code (read-only, sandboxed)          -> RepoTools
  * the loop driven by response.stop_reason                      -> run_agent()
  * every stop_reason handled (max_tokens is never retried)      -> run_agent()
  * response.content is a list of blocks                         -> text_of()
  * response.usage accounting                                    -> Usage
  * prompt caching of the stable prefix                          -> cache_control
  * just-in-time context instead of pasting files                -> search/read tools
  * runaway-loop guard                                           -> max_turns
  * optional thinking effort                                     -> --effort

Backends: api  = real Claude (needs ANTHROPIC_API_KEY)
          mock = offline rule-based fake model (shows the loop, free)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

DEFAULT_MODEL = "claude-sonnet-5-5"  # model the manager asked for
SKIP_DIRS = {".git", "node_modules", ".venv", "dist", "__pycache__", ".angular"}
TEXT_EXT = {".py", ".js", ".ts", ".md", ".json", ".html", ".css", ".txt", ".yml", ".yaml"}

SYSTEM = (
    "You answer questions about a code repository using tools. Do not guess: "
    "search first, then read only the files you need. Cite file paths (and line "
    "numbers when you have them). If you cannot find the answer, say so. "
    "Keep the final answer under five sentences."
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_dir",
        "description": "List files and folders in a directory of the repo (default: the root). "
        "Use it to get oriented before searching.",
        "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}},
    },
    {
        "name": "search_text",
        "description": "Case-insensitive text search across the repo's text files. Returns up to "
        "20 lines as 'path:line: text'. Use it to locate where something lives before reading files.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}},
                         "required": ["query"]},
    },
    {
        "name": "read_file",
        "description": "Read one text file by repo-relative path (first 4000 characters). "
        "Use it after search_text told you which file matters.",
        "input_schema": {"type": "object", "properties": {"path": {"type": "string"}},
                         "required": ["path"]},
    },
]


class RepoTools:
    """Read-only tools confined to `root`. Nothing outside it can be read."""

    MAX_CHARS = 4000
    MAX_HITS = 20

    def __init__(self, root: Path):
        self.root = Path(root).resolve()

    def _safe(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if p != self.root and self.root not in p.parents:
            raise PermissionError(f"path escapes the repository: {rel}")
        return p

    def _files(self):
        for dirpath, dirs, files in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for f in sorted(files):
                if Path(f).suffix in TEXT_EXT:
                    yield Path(dirpath) / f

    def list_dir(self, path: str = ".") -> str:
        p = self._safe(path)
        names = [e.name + ("/" if e.is_dir() else "") for e in sorted(p.iterdir())
                 if e.name not in SKIP_DIRS]
        return "\n".join(names)

    def search_text(self, query: str) -> str:
        q = query.strip().lower()
        if not q:
            raise ValueError("query must not be empty")
        hits = []
        for f in self._files():
            try:
                lines = f.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for i, line in enumerate(lines, 1):
                if q in line.lower():
                    hits.append(f"{f.relative_to(self.root).as_posix()}:{i}: {line.strip()[:120]}")
                    if len(hits) >= self.MAX_HITS:
                        return "\n".join(hits) + "\n[more results truncated]"
        return "\n".join(hits) or "no matches"

    def read_file(self, path: str) -> str:
        p = self._safe(path)
        if not p.is_file():
            raise FileNotFoundError(path)
        text = p.read_text(encoding="utf-8")
        if len(text) > self.MAX_CHARS:
            return text[: self.MAX_CHARS] + f"\n[truncated: file has {len(text)} characters]"
        return text

    def execute(self, name: str, args: dict) -> tuple[str, bool]:
        """Returns (text_for_claude, is_error). Errors are returned, not raised,
        so Claude can read the message and try something else."""
        try:
            if name == "list_dir":
                return self.list_dir(args.get("path", ".")), False
            if name == "search_text":
                return self.search_text(str(args.get("query", ""))), False
            if name == "read_file":
                return self.read_file(str(args["path"])), False
            return f"unknown tool: {name}", True
        except (KeyError, ValueError, PermissionError, FileNotFoundError, NotADirectoryError,
                UnicodeDecodeError) as e:
            return f"{name} failed: {e!r}", True


@dataclass
class Usage:
    """Running total of response.usage (the bill is based on this)."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0

    def add(self, u: Any) -> None:
        self.input_tokens += getattr(u, "input_tokens", 0) or 0
        self.output_tokens += getattr(u, "output_tokens", 0) or 0
        self.cache_read_tokens += getattr(u, "cache_read_input_tokens", 0) or 0


@dataclass
class AgentResult:
    text: str
    stop_reason: str
    turns: int
    usage: Usage
    trace: list[str] = field(default_factory=list)


def call_model(client, model: str, messages: list, max_tokens: int, effort: str | None):
    """One request: model + max_tokens + system + tools + messages."""
    kwargs: dict[str, Any] = dict(
        model=model,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        tools=TOOLS,
        messages=messages,
    )
    if effort:  # thinking tokens count toward max_tokens
        kwargs["extra_body"] = {"output_config": {"effort": effort}}
    return client.messages.create(**kwargs)


def text_of(content) -> str:
    return "".join(b.text for b in content if b.type == "text").strip()


def run_agent(client, tools: RepoTools, question: str, *, model: str = DEFAULT_MODEL,
              max_tokens: int = 4096, max_turns: int = 10, effort: str | None = None) -> AgentResult:
    messages: list[dict[str, Any]] = [{"role": "user", "content": question}]
    usage, trace = Usage(), []

    for turn in range(1, max_turns + 1):
        resp = call_model(client, model, messages, max_tokens, effort)
        usage.add(resp.usage)
        # Return the assistant turn unchanged (keeps thinking blocks intact).
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason == "tool_use":
            results = []
            for block in resp.content:
                if block.type == "tool_use":
                    out, is_error = tools.execute(block.name, block.input)
                    trace.append(f"turn {turn}: {block.name}({json.dumps(block.input)}) -> "
                                 f"{'ERROR ' if is_error else ''}{len(out)} chars")
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": out, "is_error": is_error})
            messages.append({"role": "user", "content": results})
            continue  # not finished: go around again

        text = text_of(resp.content)
        if resp.stop_reason == "end_turn":
            return AgentResult(text, "end_turn", turn, usage, trace)
        if resp.stop_reason == "max_tokens":
            return AgentResult(text + " [CUT OFF: raise max_tokens]", "max_tokens", turn, usage, trace)
        if resp.stop_reason == "refusal":
            return AgentResult(text or "[model refused]", "refusal", turn, usage, trace)
        return AgentResult(text, str(resp.stop_reason), turn, usage, trace)

    return AgentResult("[stopped: max_turns reached]", "max_turns", max_turns, usage, trace)


# ----------------------------- offline mock model -----------------------------

def _block(type_, **kw):
    return SimpleNamespace(type=type_, **kw)


class MockClient:
    """Fake `client.messages.create` so the loop can run with no API key.

    Not intelligent: pulls a keyword from the question, searches for it, reads the
    first matching file, then quotes where it found it. Same SHAPE as a real run."""

    def __init__(self):
        self.messages = self
        self._n = 0

    @staticmethod
    def keyword(question: str) -> str:
        quoted = re.search(r"['\"]([^'\"]+)['\"]", question)
        if quoted:
            return quoted.group(1)
        words = [w for w in re.findall(r"[\w-]+", question) if len(w) >= 4]
        return words[-1] if words else question

    def create(self, *, messages, **_):
        usage = SimpleNamespace(input_tokens=100, output_tokens=20, cache_read_input_tokens=0)
        results = [m["content"][0]["content"] for m in messages
                   if m["role"] == "user" and isinstance(m["content"], list)]

        def tool(name, **inp):
            self._n += 1
            return SimpleNamespace(stop_reason="tool_use", usage=usage, content=[
                _block("tool_use", id=f"mock_{self._n}", name=name, input=inp)])

        def answer(text):
            return SimpleNamespace(stop_reason="end_turn", usage=usage,
                                   content=[_block("text", text=text)])

        if not results:
            return tool("search_text", query=self.keyword(messages[0]["content"]))
        first = results[0].splitlines()[0] if results[0] else ""
        if len(results) == 1:
            if results[0].startswith("no matches") or first.startswith("search_text failed"):
                return answer("I searched the repo and found nothing about that.")
            return tool("read_file", path=first.split(":", 1)[0])
        return answer(f"Found it at {first.split(': ', 1)[0]} (file opened: "
                      f"{len(results[1])} chars read).")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("question")
    p.add_argument("--backend", choices=["api", "mock"], default="mock")
    p.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                   help="repository to explore (default: this repo)")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--max-tokens", type=int, default=4096)
    p.add_argument("--max-turns", type=int, default=10)
    p.add_argument("--effort", choices=["low", "medium", "high", "max"], default=None)
    a = p.parse_args()

    if a.backend == "api":
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("ANTHROPIC_API_KEY is not set. Use --backend mock to try offline.", file=sys.stderr)
            return 2
        import anthropic  # lazy: mock mode needs no SDK
        client = anthropic.Anthropic()
    else:
        client = MockClient()

    r = run_agent(client, RepoTools(Path(a.root)), a.question, model=a.model,
                  max_tokens=a.max_tokens, max_turns=a.max_turns, effort=a.effort)
    for line in r.trace:
        print(" ", line)
    print(f"\n{r.text}\n[stop_reason={r.stop_reason} turns={r.turns} "
          f"in={r.usage.input_tokens} out={r.usage.output_tokens}]")
    return 0 if r.stop_reason == "end_turn" else 1


if __name__ == "__main__":
    sys.exit(main())
