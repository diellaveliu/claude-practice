"""Offline tests for the repo guide agent. No API key, no server, no network.

Run from the repo root:  python -m unittest discover -s agent -v
"""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))
import repo_guide as rg  # noqa: E402

USAGE = SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0)


def tool_use(name, id_="t1", **inp):
    return SimpleNamespace(stop_reason="tool_use", usage=USAGE, content=[
        SimpleNamespace(type="tool_use", id=id_, name=name, input=inp)])


def final(stop, text="ok"):
    return SimpleNamespace(stop_reason=stop, usage=USAGE,
                           content=[SimpleNamespace(type="text", text=text)])


class Scripted:
    """Returns pre-made responses in order; once empty it keeps asking for a tool."""

    def __init__(self, *responses):
        self.messages = self
        self._r = list(responses)
        self.calls = 0
        self.sent = []

    def create(self, **kw):
        self.calls += 1
        self.sent.append(list(kw["messages"]))
        return self._r.pop(0) if self._r else tool_use("list_dir")


def make_repo():
    d = tempfile.TemporaryDirectory()
    root = Path(d.name)
    (root / "src").mkdir()
    (root / "src" / "theme.css").write_text("body { --accent: blue; }\n/* dark theme */\n")
    (root / "README.md").write_text("# Demo\n" + "x" * 5000)
    (root / "node_modules").mkdir()
    (root / "node_modules" / "junk.js").write_text("dark theme in junk")
    return d, root


class ToolTests(unittest.TestCase):
    def setUp(self):
        self._d, self.root = make_repo()
        self.t = rg.RepoTools(self.root)

    def tearDown(self):
        self._d.cleanup()

    def test_search_finds_and_skips_node_modules(self):
        out = self.t.search_text("DARK theme")
        self.assertIn("src/theme.css:2:", out)
        self.assertNotIn("junk", out)

    def test_search_no_match(self):
        self.assertEqual(self.t.search_text("zzzz"), "no matches")

    def test_read_file_truncates(self):
        out = self.t.read_file("README.md")
        self.assertIn("[truncated", out)
        self.assertLess(len(out), 4200)

    def test_list_dir_hides_skipped(self):
        out = self.t.list_dir(".")
        self.assertIn("src/", out)
        self.assertNotIn("node_modules", out)

    def test_cannot_escape_the_repo(self):
        for bad in ("../secret.txt", "src/../../x", str(Path(self.root).parent)):
            out, is_err = self.t.execute("read_file", {"path": bad})
            self.assertTrue(is_err, bad)
            self.assertIn("escapes", out)

    def test_errors_are_returned_not_raised(self):
        self.assertTrue(self.t.execute("read_file", {"path": "missing.txt"})[1])
        self.assertTrue(self.t.execute("read_file", {})[1])
        self.assertTrue(self.t.execute("search_text", {"query": " "})[1])
        self.assertTrue(self.t.execute("nope", {})[1])


class LoopTests(unittest.TestCase):
    def setUp(self):
        self._d, self.root = make_repo()
        self.t = rg.RepoTools(self.root)

    def tearDown(self):
        self._d.cleanup()

    def test_tool_use_continues_then_end_turn_stops(self):
        c = Scripted(tool_use("search_text", query="dark"), final("end_turn", "in theme.css"))
        r = rg.run_agent(c, self.t, "where?")
        self.assertEqual((r.stop_reason, r.turns, c.calls), ("end_turn", 2, 2))
        self.assertEqual(r.usage.input_tokens, 20)  # usage summed over turns

    def test_tool_result_goes_back_with_matching_id(self):
        c = Scripted(tool_use("list_dir", id_="abc"), final("end_turn"))
        rg.run_agent(c, self.t, "x")
        self.assertEqual(c.sent[1][-1]["content"][0]["tool_use_id"], "abc")

    def test_max_tokens_is_not_retried(self):
        c = Scripted(final("max_tokens", "half"))
        r = rg.run_agent(c, self.t, "x")
        self.assertEqual((r.stop_reason, c.calls), ("max_tokens", 1))
        self.assertIn("CUT OFF", r.text)

    def test_refusal_and_unknown_reasons_end_loop(self):
        for reason in ("refusal", "something_new"):
            c = Scripted(final(reason, ""))
            self.assertEqual(rg.run_agent(c, self.t, "x").stop_reason, reason)
            self.assertEqual(c.calls, 1)

    def test_turn_cap_prevents_endless_loop(self):
        c = Scripted()
        r = rg.run_agent(c, self.t, "x", max_turns=3)
        self.assertEqual((r.stop_reason, c.calls), ("max_turns", 3))

    def test_tool_error_reaches_model_and_loop_continues(self):
        c = Scripted(tool_use("read_file", path="../etc"), final("end_turn", "sorry"))
        r = rg.run_agent(c, self.t, "x")
        self.assertEqual(r.stop_reason, "end_turn")
        self.assertTrue(c.sent[1][-1]["content"][0]["is_error"])

    def test_mock_client_full_flow(self):
        r = rg.run_agent(rg.MockClient(), self.t, "Where is the 'dark theme' defined?")
        self.assertEqual((r.stop_reason, r.turns), ("end_turn", 3))
        self.assertIn("src/theme.css", r.text)

    def test_mock_client_nothing_found(self):
        r = rg.run_agent(rg.MockClient(), self.t, "Where is 'unicorn'?")
        self.assertEqual(r.stop_reason, "end_turn")
        self.assertIn("nothing", r.text)

    def test_tool_definitions_valid(self):
        for t in rg.TOOLS:
            self.assertTrue(t["description"])
            self.assertEqual(t["input_schema"]["type"], "object")


if __name__ == "__main__":
    unittest.main()
