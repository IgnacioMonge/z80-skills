"""Offline tests for shrink-agent (no z88dk, no API)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mapfile  # noqa: E402
import shrink_agent as sa  # noqa: E402
from llm import ApiFatal, BudgetExhausted, Claude, load_api_key, usage_cost  # noqa: E402

MAP = textwrap.dedent(
    """\
    _alpha                          = $6000 ; addr, local, , src_main_build_c, code_compiler, src\\a.c::alpha::0::12:40
    i_1                             = $6010 ; addr, local, , src_main_build_c, code_compiler, src\\a.c::alpha::0::12:41
    _beta                           = $6030 ; addr, local, , src_main_build_c, code_compiler, src\\b.c::beta::0::3:7
    _gamma_alias                    = $6050 ; addr, public, , x_asm, code_user, asm/x.asm:5
    _gamma                          = $6050 ; addr, public, , x_asm, code_user, asm/x.asm:6
    loop                            = $6055 ; addr, local, , x_asm, code_user, asm/x.asm:9
    _delta                          = $6060 ; addr, public, , x_asm, code_user, asm/x.asm:20
    RING                            = $0800 ; const, local, , x_asm, code_user, asm/x.asm:2
    __code_compiler_tail            = $6050 ; const, public, def, , ,
    __code_user_tail                = $6070 ; const, public, def, , ,
    __data_compiler_tail            = $7000 ; const, public, def, , ,
    """
)


def test_routines_sizes_and_locations():
    syms = mapfile.parse_map_text(MAP)
    assert mapfile.symbol_value(syms, "__data_compiler_tail") == 0x7000
    rs = {r.name: r for r in mapfile.routines(syms, ["code_compiler", "code_user"])}
    assert rs["alpha"].size == 0x30 and rs["alpha"].file == "src/a.c" and rs["alpha"].line == 40
    assert rs["beta"].size == 0x20 and rs["beta"].lang == "c"
    assert rs["_gamma_alias"].size == 0x10 and rs["_gamma_alias"].lang == "asm" and rs["_gamma_alias"].line == 5
    assert "_gamma" not in rs  # same-address alias collapses onto the earlier label
    assert rs["_delta"].size == 0x10
    assert [r.name for r in mapfile.routines(syms, ["code_compiler", "code_user"])][0] == "alpha"


def test_c_function_span_ignores_braces_in_strings_and_comments():
    src = textwrap.dedent(
        """\
        int other(void);

        /* doc */
        static int f(const char *s)
        {
            /* { */ const char *t = "}{"; // }
            if (s[0] == '{') { return 1; }
            return t[0];
        }
        int after;
        """
    ).splitlines()
    assert sa.c_function_span(src, 5) == (2, 8)


def test_asm_span_stops_before_next_routine_comments():
    src = ["; header", "_a:", "  ld a,1", "  ret", "; about b", "_b:", "  ret"]
    assert sa.asm_span(src, 2, [6]) == (0, 3)


def _cfg(tmp_path: Path, **kw) -> sa.Config:
    base = dict(name="t", root=tmp_path, editable=["src/*.c"], targets=[sa.Target("t", "", "out.map", "__data_compiler_tail", 0)])
    base.update(kw)
    return sa.Config(**base)


def test_apply_edits_rules_and_crlf(tmp_path):
    (tmp_path / "src").mkdir()
    f = tmp_path / "src" / "a.c"
    f.write_bytes(b"int a;\r\nint b;\r\nint b;\r\n")
    cfg = _cfg(tmp_path)
    assert "not editable" in sa.apply_edits(cfg, tmp_path, [{"file": "inc/x.h", "old": "a", "new": "b"}])[1]
    assert "not editable" in sa.apply_edits(cfg, tmp_path, [{"file": "src/../x.c", "old": "a", "new": "b"}])[1]
    assert "2 times" in sa.apply_edits(cfg, tmp_path, [{"file": "src/a.c", "old": "int b;", "new": "x"}])[1]
    diff, err = sa.apply_edits(cfg, tmp_path, [{"file": "src/a.c", "old": "int a;\nint b;", "new": "int a, b;"}])
    assert not err and "+int a, b;" in diff
    assert f.read_bytes() == b"int a, b;\r\nint b;\r\n"


def test_apply_edits_is_atomic(tmp_path):
    (tmp_path / "src").mkdir()
    f = tmp_path / "src" / "a.c"
    f.write_text("x\n")
    cfg = _cfg(tmp_path)
    err = sa.apply_edits(cfg, tmp_path, [{"file": "src/a.c", "old": "x", "new": "y"}, {"file": "src/a.c", "old": "zz", "new": "q"}])[1]
    assert err and f.read_text() == "x\n"


def _directory_link(link, target):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def test_apply_edits_rejects_directory_link_outside_worktree_atomically(tmp_path):
    primary, wt = tmp_path / "primary", tmp_path / "worktree"
    primary.mkdir()
    (wt / "src").mkdir(parents=True)
    external = primary / "a.c"
    external.write_text("primary\n")
    local = wt / "src" / "local.c"
    local.write_text("local\n")
    link = wt / "src" / "linked"
    _directory_link(link, primary)
    try:
        diff, err = sa.apply_edits(_cfg(primary, editable=["src/**/*.c"]), wt, [
            {"file": "src/local.c", "old": "local", "new": "changed"},
            {"file": "src/linked/a.c", "old": "primary", "new": "changed"},
        ])
        assert not diff and "escapes worktree" in err
        assert external.read_text() == "primary\n" and local.read_text() == "local\n"
    finally:
        link.rmdir() if os.name == "nt" else link.unlink()


def test_apply_edits_rechecks_editable_rules_after_resolving_link(tmp_path):
    (tmp_path / "private").mkdir()
    external = tmp_path / "private" / "a.c"
    external.write_text("private\n")
    link = tmp_path / "src"
    _directory_link(link, tmp_path / "private")
    try:
        diff, err = sa.apply_edits(_cfg(tmp_path), tmp_path, [{"file": "src/a.c", "old": "private", "new": "changed"}])
        assert not diff and "resolved file not editable" in err
        assert external.read_text() == "private\n"
    finally:
        link.rmdir() if os.name == "nt" else link.unlink()


def test_apply_edits_rejects_hard_link_to_primary(tmp_path):
    (tmp_path / "wt" / "src").mkdir(parents=True)
    primary = tmp_path / "primary.c"
    primary.write_text("primary\n")
    link = tmp_path / "wt" / "src" / "a.c"
    os.link(primary, link)
    diff, err = sa.apply_edits(_cfg(tmp_path), tmp_path / "wt", [{"file": "src/a.c", "old": "primary", "new": "changed"}])
    assert not diff and "hard-linked" in err
    assert primary.read_text() == "primary\n"


def test_usage_cost_and_unknown_model():
    usage = SimpleNamespace(input_tokens=1_000_000, output_tokens=100_000, cache_creation_input_tokens=0, cache_read_input_tokens=2_000_000)
    prices = {"m": (4.0, 20.0, 5.0, 0.2)}
    assert usage_cost("m", usage, prices) == pytest.approx(4.0 + 2.0 + 0.4)
    with pytest.raises(ApiFatal):
        usage_cost("other", usage, prices)


def test_load_api_key_reads_file_only(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-env")
    env = tmp_path / ".env"
    env.write_text('# c\nANTHROPIC_API_KEY="sk-test"\n')
    assert load_api_key(env) == "sk-test"
    with pytest.raises(ApiFatal):
        load_api_key(tmp_path / "missing.env")


# ------------------------------------------------------------- end to end

FAKE_BUILD = textwrap.dedent(
    """\
    # Fake linker: each C function's size is its body length without spaces.
    import re, sys
    from pathlib import Path
    src = Path("src/a.c").read_text()
    if "SYNTAX_ERROR" in src:
        print("error: syntax"); sys.exit(1)
    addr, lines = 0x6000, []
    for m in re.finditer(r"int (\\w+)\\(void\\)\\n\\{(.*?)\\n\\}", src, re.S):
        line = src[: m.start()].count("\\n") + 2
        lines.append(f"_{m[1]} = ${addr:04X} ; addr, local, , m, code_compiler, src\\\\a.c::{m[1]}::0::1:{line}")
        addr += len(re.sub(r"\\s", "", m[2]))
    lines.append(f"__code_compiler_tail = ${addr:04X} ; const, public, def, , ,")
    lines.append(f"__data_compiler_tail = ${addr:04X} ; const, public, def, , ,")
    Path("out.map").write_text("\\n".join(lines) + "\\n")
    """
)

FAKE_SRC = textwrap.dedent(
    """\
    int big(void)
    {
        return 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10 + 11 + 12;
    }

    int mid(void)
    {
        return 100 + 200 + 300 + 400 + 500;
    }
    """
)


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_end_to_end_with_scripted_agent(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "a.c").write_text(FAKE_SRC)
    (proj / "build.py").write_text(FAKE_BUILD)
    (proj / ".gitignore").write_text("out.map\n")
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    _git(proj, "config", "user.name", "t")
    _git(proj, "config", "user.email", "t@t")
    (proj / "untracked.txt").write_text("user work\n")

    cfg = tmp_path / "cfg.toml"
    cfg.write_text(
        textwrap.dedent(
            f"""\
            [project]
            name = "fake"
            root = "{proj.as_posix()}"
            editable = ["src/*.c"]
            [[targets]]
            name = "t1"
            build = "{{python}} build.py"
            map = "out.map"
            [agent]
            max_rounds = 2
            min_routine_size = 1
            knowledge = []
            """
        )
    )
    big_old = "return 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10 + 11 + 12;"
    mid_old = "return 100 + 200 + 300 + 400 + 500;"
    script = {
        "proposals": [
            # big: round 1 breaks the build, round 2 shrinks it -> accepted
            {"analysis": "x", "decision": "edit", "edits": [{"file": "src/a.c", "old": big_old, "new": "SYNTAX_ERROR"}]},
            {"analysis": "fold", "decision": "edit", "summary": "fold constant", "edits": [{"file": "src/a.c", "old": big_old, "new": "return 78;"}]},
            # mid: shrinks but reviewer says DIFFERENT, then declines
            {"analysis": "y", "decision": "edit", "edits": [{"file": "src/a.c", "old": mid_old, "new": "return 1;"}]},
            {"analysis": "no safe saving", "decision": "decline"},
        ],
        "verdicts": [
            {"analysis": "ok", "verdict": "EQUIVALENT"},
            {"analysis": "1 != 1500", "verdict": "DIFFERENT", "issues": ["returns 1 instead of 1500"]},
        ],
    }
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(script))
    monkeypatch.setenv("TEMP", str(tmp_path))
    runs = tmp_path / "runs"
    rc = sa.main(["--config", str(cfg), "--iterations", "5", "--mock-script", str(script_path), "--runs-dir", str(runs)])
    assert rc == 0

    branches = subprocess.run(["git", "branch", "--list", "shrink/auto-*"], cwd=proj, capture_output=True, text=True).stdout.split()
    assert len(branches) == 1
    branch = branches[0]
    log = subprocess.run(["git", "log", "--format=%s%n%b", f"main..{branch}"], cwd=proj, capture_output=True, text=True).stdout
    assert log.count("shrink(") == 1 and "shrink(big): fold constant" in log and "HW PENDING" in log
    shown = subprocess.run(["git", "show", f"{branch}:src/a.c"], cwd=proj, capture_output=True, text=True).stdout
    assert "return 78;" in shown and mid_old in shown
    # primary checkout untouched, worktree gone
    assert (proj / "src" / "a.c").read_text() == FAKE_SRC
    assert (proj / "untracked.txt").exists()
    wts = subprocess.run(["git", "worktree", "list"], cwd=proj, capture_output=True, text=True).stdout.strip().splitlines()
    assert len(wts) == 1
    compact = next(runs.glob("fake-*/shrink.log")).read_text()
    assert "ACCEPT" in compact and "DECLINE" in compact and "no candidates left" in compact


def test_dry_run_creates_no_branch(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "a.c").write_text(FAKE_SRC)
    (proj / "build.py").write_text(FAKE_BUILD)
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(f'[project]\nroot = "{proj.as_posix()}"\neditable = ["src/*.c"]\n[[targets]]\nname = "t"\nbuild = "{{python}} build.py"\nmap = "out.map"\n[agent]\nmin_routine_size = 1\n')
    monkeypatch.setenv("TEMP", str(tmp_path))
    assert sa.main(["--config", str(cfg), "--dry-run", "--runs-dir", str(tmp_path / "runs")]) == 0
    out = subprocess.run(["git", "branch", "--list", "shrink/*"], cwd=proj, capture_output=True, text=True).stdout
    assert out.strip() == ""


def test_fatal_api_error_stops_and_cleans_up(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "a.c").write_text(FAKE_SRC)
    (proj / "build.py").write_text(FAKE_BUILD)
    (proj / ".gitignore").write_text("out.map\n")
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(f'[project]\nroot = "{proj.as_posix()}"\neditable = ["src/*.c"]\n[[targets]]\nname = "t"\nbuild = "{{python}} build.py"\nmap = "out.map"\n[agent]\nmin_routine_size = 1\nknowledge = []\n')
    script = tmp_path / "s.json"
    script.write_text(json.dumps({"proposals": [{"raise_fatal": "400 key not scoped to a workspace"}]}))
    monkeypatch.setenv("TEMP", str(tmp_path))
    runs = tmp_path / "runs"
    assert sa.main(["--config", str(cfg), "--mock-script", str(script), "--runs-dir", str(runs)]) == 3
    assert subprocess.run(["git", "branch", "--list", "shrink/*"], cwd=proj, capture_output=True, text=True).stdout.strip() == ""
    assert len(subprocess.run(["git", "worktree", "list"], cwd=proj, capture_output=True, text=True).stdout.strip().splitlines()) == 1
    assert "API stopped the run" in next(runs.glob("*/shrink.log")).read_text()


class _Block(SimpleNamespace):
    def model_dump(self, exclude_none=True):
        return {k: v for k, v in vars(self).items() if v is not None}


class _FakeMessages:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []
        self.counts = []

    def count_tokens(self, **kw):
        self.counts.append(kw)
        return SimpleNamespace(input_tokens=1000)

    def create(self, **kw):
        self.calls.append(kw)
        return self.replies.pop(0)


def _reply(blocks, stop="end_turn"):
    usage = SimpleNamespace(input_tokens=1000, output_tokens=100, cache_creation_input_tokens=0, cache_read_input_tokens=0)
    return SimpleNamespace(content=blocks, usage=usage, stop_reason=stop)


def test_claude_call_uses_auto_choice_and_nudges_once():
    from llm import Claude

    tool = {"name": "submit_candidate", "input_schema": {"type": "object"}}
    fake = _FakeMessages([
        _reply([_Block(type="thinking", thinking="t", signature="s"), _Block(type="text", text="hmm")]),
        _reply([_Block(type="tool_use", name="submit_candidate", id="tu1", input={"decision": "decline"})], "tool_use"),
    ])
    c = Claude.__new__(Claude)
    c._anthropic, c.client, c.prices, c.spent = None, SimpleNamespace(messages=fake), {"m": (4.0, 20.0, 5.0, 0.2)}, 0.0
    c.tokens = {}
    c.max_usd = None
    call = c.call("m", ["sys"], [{"role": "user", "content": "go"}], tool, 100)
    assert call.data == {"decision": "decline"} and call.tool_use_id == "tu1"
    assert all(kw["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True} for kw in fake.calls)
    assert len(call.history) == 3 and call.history[1]["role"] == "assistant"
    assert call.cost == pytest.approx(2 * (1000 * 4 + 100 * 20) / 1e6) and c.spent == pytest.approx(call.cost)
    assert c.tokens["m"]["input_tokens"] == 2000 and c.tokens["m"]["output_tokens"] == 200


def _budget_client(fake, budget):
    c = Claude.__new__(Claude)
    c._anthropic, c.client = None, SimpleNamespace(messages=fake)
    c.prices, c.spent, c.tokens, c.max_usd = {"m": (4.0, 20.0, 5.0, 0.2)}, 0.0, {}, budget
    return c


def _tool_reply():
    return _reply([_Block(type="tool_use", name="submit_candidate", id="t", input={"decision": "decline"})])


def test_budget_reserves_cache_input_and_maximum_output_before_generation():
    fake = _FakeMessages([_tool_reply()])
    c = _budget_client(fake, 0.012)
    # The cache-write bound is 2124 * $5/MTok, plus 100 * $20/MTok.
    with pytest.raises(BudgetExhausted):
        c.call("m", ["sys"], [{"role": "user", "content": "go"}], {"name": "submit_candidate"}, 100)
    assert not fake.calls and c.spent == 0
    assert fake.counts[0]["tools"] == [{"name": "submit_candidate"}]


def test_budget_rechecks_the_nudge_and_preserves_recorded_usage():
    fake = _FakeMessages([_reply([_Block(type="text", text="no tool")]), _tool_reply()])
    c = _budget_client(fake, 0.014)
    with pytest.raises(BudgetExhausted):
        c.call("m", ["sys"], [{"role": "user", "content": "go"}], {"name": "submit_candidate"}, 100)
    assert len(fake.calls) == 1 and len(fake.counts) == 2
    assert c.spent == pytest.approx(0.006) and c.tokens["m"]["output_tokens"] == 100
    assert len(fake.counts[1]["messages"]) == 3


def test_budget_allows_affordable_requests_and_blocks_review_model():
    fake = _FakeMessages([_tool_reply()])
    c = _budget_client(fake, 0.02)
    c.prices["reviewer"] = (40.0, 200.0, 50.0, 2.0)
    c.call("m", ["sys"], [{"role": "user", "content": "go"}], {"name": "submit_candidate"}, 100)
    with pytest.raises(BudgetExhausted):
        c.call("reviewer", ["sys"], [{"role": "user", "content": "review"}], {"name": "submit_verdict"}, 100)
    assert len(fake.calls) == 1 and c.spent == pytest.approx(0.006)


def test_budget_fails_closed_when_token_count_is_unavailable(monkeypatch):
    fake = _FakeMessages([])
    def fail(**kw):
        raise RuntimeError("offline")
    monkeypatch.setattr(fake, "count_tokens", fail)
    with pytest.raises(ApiFatal, match="no generation request sent"):
        _budget_client(fake, 1).call("m", ["sys"], [], {"name": "submit_candidate"}, 100)
    assert not fake.calls


@pytest.mark.parametrize("model,rates,message", [
    ("unknown", None, "no price"),
    ("nan", (float("nan"), 20.0, 5.0, 0.2), "invalid prices"),
    ("negative", (4.0, -1.0, 5.0, 0.2), "invalid prices"),
])
def test_missing_or_invalid_price_is_rejected_before_generation(model, rates, message):
    fake = _FakeMessages([])
    c = _budget_client(fake, 1)
    if rates is not None:
        c.prices[model] = rates
    with pytest.raises(ApiFatal, match=message):
        c.call(model, ["sys"], [], {"name": "submit_candidate"}, 100)
    assert not fake.calls and not fake.counts


def _openai_reply():
    return {
        "choices": [{"finish_reason": "tool_calls", "message": {"content": None, "tool_calls": [{
            "id": "c1", "type": "function",
            "function": {"name": "submit_candidate", "arguments": '{"decision":"decline"}'},
        }]}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 100},
    }


def _fake_urlopen(monkeypatch, replies):
    import urllib.request

    sent = []

    class _Resp:
        def __init__(self, body):
            self.body = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def urlopen(req, timeout=600):
        sent.append(json.loads(req.data.decode("utf-8")))
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return _Resp(reply)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return sent


def test_openai_budget_reserves_serialized_request_and_maximum_output(monkeypatch):
    from llm import OpenAICompatible

    sent = _fake_urlopen(monkeypatch, [_openai_reply(), _openai_reply()])
    client = OpenAICompatible("sk", {"gpt": (2.0, 10.0, 0.0, 0.5)}, "https://api.example.com/v1", max_usd=0.01)
    client.call("gpt", ["sys"], [{"role": "user", "content": "go"}], {"name": "submit_candidate"}, 100)
    assert len(sent) == 1 and client.spent == pytest.approx(0.003)
    with pytest.raises(BudgetExhausted):  # the 4000-byte prompt alone reserves over $0.0108
        client.call("gpt", ["sys"], [{"role": "user", "content": "x" * 4000}], {"name": "submit_candidate"}, 100)
    assert len(sent) == 1 and client.spent == pytest.approx(0.003)


def test_openai_local_endpoint_without_prices_is_not_blocked_by_budget(monkeypatch):
    from llm import OpenAICompatible

    sent = _fake_urlopen(monkeypatch, [_openai_reply()])
    client = OpenAICompatible("", {}, "http://localhost:11434/v1", max_usd=0.0001)
    assert client.call("qwen", ["sys"], [{"role": "user", "content": "x" * 4000}], {"name": "submit_candidate"}, 100).data == {"decision": "decline"}
    assert len(sent) == 1 and client.spent == 0


@pytest.mark.parametrize("failure", ["timeout", "http500", "unreadable"])
def test_openai_uncertain_failure_stops_the_run(monkeypatch, failure):
    import io
    import urllib.error
    from llm import OpenAICompatible

    reply = {
        "timeout": TimeoutError("read timed out"),
        "http500": urllib.error.HTTPError("https://api.example.com/v1/chat/completions", 500, "err", {}, io.BytesIO(b"oops")),
        "unreadable": b"<html>gateway</html>",
    }[failure]
    sent = _fake_urlopen(monkeypatch, [reply])
    client = OpenAICompatible("sk", {"gpt": (2.0, 10.0, 0.0, 0.5)}, "https://api.example.com/v1", max_usd=1)
    with pytest.raises(ApiFatal, match="cost may be unknown"):
        client.call("gpt", ["sys"], [{"role": "user", "content": "go"}], {"name": "submit_candidate"}, 100)
    assert len(sent) == 1


def test_uncertain_api_failure_stops_without_automatic_retries(monkeypatch):
    class APIError(Exception):
        pass
    class Rejected(APIError):
        pass
    options = {}
    fake = _FakeMessages([])
    def fail(**kw):
        fake.calls.append(kw)
        raise APIError("unknown response")
    fake.create = fail
    def client(**kw):
        options.update(kw)
        return SimpleNamespace(messages=fake)
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(
        Anthropic=client, APIError=APIError, AuthenticationError=Rejected,
        PermissionDeniedError=Rejected, NotFoundError=Rejected, BadRequestError=Rejected,
    ))
    c = Claude("offline", {"m": (4.0, 20.0, 5.0, 0.2)}, max_usd=1)
    with pytest.raises(ApiFatal, match="cost may be unknown"):
        c.call("m", ["sys"], [], {"name": "submit_candidate"}, 100)
    assert options["max_retries"] == 0 and len(fake.calls) == 1


@pytest.mark.parametrize("stage", ["start", "review", "feedback"])
def test_budget_stop_rolls_back_candidate_and_cleans_worktree(tmp_path, monkeypatch, stage):
    proj = tmp_path / "proj"
    (proj / "src").mkdir(parents=True)
    (proj / "src/a.c").write_text(FAKE_SRC)
    (proj / "build.py").write_text(FAKE_BUILD)
    (proj / ".gitignore").write_text("out.map\n")
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "add", "-A")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(f'[project]\nroot = "{proj.as_posix()}"\neditable = ["src/*.c"]\n[[targets]]\nname = "t"\nbuild = "{{python}} build.py"\nmap = "out.map"\n[agent]\nmin_routine_size = 1\n')
    script = tmp_path / "script.json"
    script.write_text(json.dumps({"proposals": [{"decision": "edit", "edits": [{
        "file": "src/a.c", "old": "missing" if stage == "feedback" else "return 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10 + 11 + 12;", "new": "return 78;",
    }]}]}))
    def stop(*args):
        raise BudgetExhausted("offline limit")
    monkeypatch.setattr(sa.ScriptedAgent, stage, stop)
    monkeypatch.setenv("TEMP", str(tmp_path))
    runs = tmp_path / "runs"
    assert sa.main(["--config", str(cfg), "--mock-script", str(script), "--runs-dir", str(runs)]) == 0
    assert (proj / "src/a.c").read_text() == FAKE_SRC
    assert not sa.git(proj, "branch", "--list", "shrink/*")
    assert len(sa.git(proj, "worktree", "list").splitlines()) == 1
    assert "budget stop" in next(runs.glob("*/shrink.log")).read_text()


@pytest.mark.parametrize("limit", ["0", "-1", "nan", "inf"])
def test_invalid_budget_is_rejected_before_work_starts(limit):
    with pytest.raises(SystemExit) as exc:
        sa.main(["--config", "unused.toml", "--max-usd", limit])
    assert exc.value.code == 2


def test_template_config_loads():
    cfg = sa.load_config(HERE / "examples" / "template.toml")
    assert cfg.editable and [t.name for t in cfg.targets] == ["main"]


def test_path_map_points_generated_copies_at_sources(tmp_path):
    cfg = _cfg(tmp_path, path_map={"build/generated/": ""})
    r = mapfile.Routine("alpha", "_alpha", 0x6000, 16, "code_compiler", "build/generated/src/a.c", 12, "c")
    assert sa.source_path(cfg, "out.map", r).file == "src/a.c"
    assert sa.source_path(cfg, "out.map", mapfile.Routine("beta", "_beta", 0, 8, "code_user", "asm/x.asm", 1, "asm")).file == "asm/x.asm"


SDCC_MAP = textwrap.dedent(
    """\
    _foo                            = $7000 ; addr, local, , app_c, code_compiler, ../src/app.c:2130
    l_foo_00102                     = $7008 ; addr, local, , app_c, code_compiler, ../src/app.c:2140
    foo_asm_label                   = $700C ; addr, local, , app_c, code_compiler, ../src/app.c:2150
    _bar                            = $7020 ; addr, public, , app_c, code_compiler, ../src/app.c:2200
    __code_compiler_tail            = $7050 ; const, public, def, , ,
    """
)


def test_routines_sdcc_map_keeps_static_functions_and_skips_labels():
    rs = mapfile.routines(mapfile.parse_map_text(SDCC_MAP), ["code_compiler"])
    assert [(r.name, r.lang, r.size, r.file) for r in rs] == [
        ("bar", "c", 0x30, "../src/app.c"),
        ("foo", "c", 0x20, "../src/app.c"),
    ]


def test_source_path_resolves_map_relative_parent_dirs(tmp_path):
    cfg = _cfg(tmp_path, targets=[sa.Target("t", "", "build/out.map", "__data_compiler_tail", 0)])
    r = mapfile.Routine("foo", "_foo", 0, 8, "code_compiler", "../src/app.c", 1, "c")
    assert sa.source_path(cfg, "build/out.map", r).file == "src/app.c"
    escaped = mapfile.Routine("foo", "_foo", 0, 8, "code_compiler", "../../etc/x.c", 1, "c")
    assert sa.source_path(cfg, "build/out.map", escaped).file == "../../etc/x.c"


def test_definition_line_found_by_name_when_map_line_is_wrong(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "app.c").write_text(textwrap.dedent(
        """\
        static void about_open(void);  /* prototype */
        /* about_open( in a comment */
        static void run(void)
        {
            about_open();
        }
        static void about_open(void)
        {
            run();
        }
        """
    ))
    cfg = _cfg(tmp_path)
    r = mapfile.Routine("about_open", "_about_open", 0, 8, "code_compiler", "src/app.c", 2130, "c")
    assert sa.definition_line(cfg, tmp_path, r).line == 7
    assert "run();" in sa.excerpt(cfg, tmp_path, sa.definition_line(cfg, tmp_path, r), [])
    (src / "ovl.c").write_text("void apply(void) FASTCALL\n{\n}\n")
    (src / "gui.c").write_text("void apply(void);\n#include \"ovl.c\"\n")
    included = mapfile.Routine("apply", "_apply", 0, 8, "code_compiler", "src/gui.c", 99, "c")
    assert (sa.definition_line(cfg, tmp_path, included).file, sa.definition_line(cfg, tmp_path, included).line) == ("src/ovl.c", 1)


def test_project_python_overrides_interpreter(tmp_path):
    assert sa.python_for_shell(_cfg(tmp_path, python="/opt/py 3/bin/python")) == '"/opt/py 3/bin/python"'
    assert Path(sa.python_for_shell(_cfg(tmp_path)).strip('"')).samefile(sys.executable)


def test_root_defaults_to_config_directory(tmp_path):
    cfg = tmp_path / "shrink-agent.toml"
    cfg.write_text('[project]\neditable = ["src/*.c"]\n[[targets]]\nname = "t"\nbuild = "make"\nmap = "out.map"\n')
    loaded = sa.load_config(cfg)
    assert loaded.root == tmp_path.resolve() and loaded.name == tmp_path.name


def test_config_rejects_targets_without_map_or_files(tmp_path):
    cfg = tmp_path / "c.toml"
    cfg.write_text('[project]\neditable = ["src/*.c"]\n[[targets]]\nname = "t"\nbuild = "make"\n')
    with pytest.raises(SystemExit, match="exactly one of map or files"):
        sa.load_config(cfg)
    cfg.write_text('[project]\neditable = ["src/*.c"]\n[[targets]]\nname = "t"\nfiles = "*.OVL"\n')
    with pytest.raises(SystemExit, match="first target"):
        sa.load_config(cfg)


def test_files_target_measures_each_file_from_the_previous_build(tmp_path):
    wt = tmp_path / "wt"
    wt.mkdir()
    (wt / "build.py").write_text(
        "from pathlib import Path\n"
        "Path('out.map').write_text('__data_compiler_tail = $0010 ; const, public, def, , ,\\n')\n"
        "Path('A.OVL').write_bytes(b'x' * 7)\nPath('B.OVL').write_bytes(b'y' * 3)\n"
    )
    cfg = _cfg(wt, targets=[sa.Target("main", "{python} build.py", "out.map"), sa.Target("ovl", files="*.OVL")])
    res = sa.build_all(cfg, wt, tmp_path / "cache", sa.python_for_shell(cfg))
    assert {k: v.size for k, v in res.items()} == {"main": 16, "ovl/A.OVL": 7, "ovl/B.OVL": 3}
    assert sa.missing_targets(cfg, res) == []
    cfg = _cfg(wt, targets=[sa.Target("main", "{python} build.py", "out.map"), sa.Target("ovl", files="*.BIN")])
    res = sa.build_all(cfg, wt, tmp_path / "cache", sa.python_for_shell(cfg))
    assert not res["ovl"].ok and "no files match" in res["ovl"].error


def test_files_target_keeps_same_named_files_and_their_individual_deltas(tmp_path):
    for folder in ("a", "b"):
        path = tmp_path / "build" / folder / "CODE.bin"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"x" * 100)
    cfg = _cfg(tmp_path, targets=[sa.Target("banks", files="build/*/*.bin")])
    before = sa.build_all(cfg, tmp_path, tmp_path / "cache", sa.python_for_shell(cfg))
    assert {k: v.size for k, v in before.items()} == {
        "banks/build/a/CODE.bin": 100, "banks/build/b/CODE.bin": 100,
    }
    (tmp_path / "build/a/CODE.bin").write_bytes(b"x" * 1000)
    (tmp_path / "build/b/CODE.bin").write_bytes(b"x" * 99)
    after = sa.build_all(cfg, tmp_path, tmp_path / "cache", sa.python_for_shell(cfg))
    assert {k: after[k].size - v.size for k, v in before.items()} == {
        "banks/build/a/CODE.bin": 900, "banks/build/b/CODE.bin": -1,
    }
    assert sum(v.size for v in after.values()) == 1099
    assert sa.missing_targets(cfg, after) == []


def test_source_path_strips_parent_dirs_when_the_compiler_ran_elsewhere(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int f(void)\n{\n}\n")
    r = mapfile.Routine("f", "_f", 0, 8, "code_compiler", "../src/a.c", 1, "c")
    assert sa.source_path(_cfg(tmp_path), "build/ovl/X/x.map", r, tmp_path).file == "src/a.c"


def test_maps_glob_adds_overlay_routines_keeping_the_largest(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.c").write_text("int foo(void)\n{\n}\nint bar(void)\n{\n}\n")
    main_map = tmp_path / "out.map"
    main_map.write_text("_foo = $6000 ; addr, public, , a_c, code_compiler, ../src/a.c:1\n"
                        "__code_compiler_tail = $6010 ; const, public, def, , ,\n")
    ovl = tmp_path / "build" / "ovl" / "X"
    ovl.mkdir(parents=True)
    (ovl / "x.map").write_text("_bar = $6800 ; addr, public, , a_c, code_compiler, ../src/a.c:4\n"
                               "_foo = $6820 ; addr, public, , a_c, code_compiler, ../src/a.c:1\n"
                               "__code_compiler_tail = $6834 ; const, public, def, , ,\n")
    cfg = _cfg(tmp_path, targets=[sa.Target("main", "x", "out.map"), sa.Target("ovl", files="build/*.OVL", maps="build/ovl/*/*.map")])
    rs = sa.primary_routines(cfg, {"main": sa.TargetResult(True, 0, map_path=main_map)}, tmp_path)
    assert [(r.name, r.size, r.file, r.line) for r in rs] == [("bar", 0x20, "src/a.c", 4), ("foo", 0x14, "src/a.c", 1)]


def test_editable_glob_respects_directory_boundaries(tmp_path):
    cfg = _cfg(tmp_path, editable=["src/*.c", "inc/**/*.h"])
    assert sa.editable(cfg, "src/main.c")
    assert not sa.editable(cfg, "src/drivers/uart.c")
    assert sa.editable(cfg, "inc/a.h")
    assert sa.editable(cfg, "inc/sub/b.h")


def test_apply_edits_rejects_symlink_escape(tmp_path, monkeypatch):
    wt = tmp_path / "wt"
    outside = tmp_path / "secret.c"
    outside.write_text("int secret = 1;\n", encoding="utf-8")
    (wt / "src").mkdir(parents=True)
    target = wt / "src" / "a.c"
    target.write_text("int secret = 1;\n", encoding="utf-8")
    cfg = _cfg(wt)

    orig_resolve = Path.resolve

    def fake_resolve(self, strict=False):
        if self == target:
            return outside
        return orig_resolve(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", fake_resolve)
    _, err = sa.apply_edits(cfg, wt, [{"file": "src/a.c", "old": "1", "new": "2"}])
    assert "escapes worktree" in err
    assert outside.read_text(encoding="utf-8") == "int secret = 1;\n"


def test_commit_stages_only_edited_files_and_timeout_records_testfail(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "a.c").write_text(FAKE_SRC, encoding="utf-8")
    (proj / "build.py").write_text(FAKE_BUILD, encoding="utf-8")
    (proj / "check.py").write_text("import time\nif 'HANG' in open('src/a.c').read(): time.sleep(5)\n", encoding="utf-8")
    (proj / ".gitignore").write_text("out.map\n", encoding="utf-8")
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    _git(proj, "config", "user.name", "t")
    _git(proj, "config", "user.email", "t@t")
    # Build dirt not listed in .gitignore should never be committed.
    (proj / "build.py").write_text(
        FAKE_BUILD + "\nPath('unignored_dirt.tmp').write_text('dirt')\n", encoding="utf-8"
    )
    _git(proj, "add", "build.py")
    _git(proj, "commit", "-qm", "dirt")

    cfg = tmp_path / "cfg.toml"
    cfg.write_text(textwrap.dedent(f"""\
        [project]
        name = "t"
        root = "{proj.as_posix()}"
        editable = ["src/*.c"]
        tests = ["{{python}} check.py"]
        [[targets]]
        name = "t1"
        build = "{{python}} build.py"
        map = "out.map"
        [agent]
        max_rounds = 1
        min_routine_size = 1
        build_timeout = 1
        knowledge = []
    """), encoding="utf-8")
    big_old = "return 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10 + 11 + 12;"
    mid_old = "return 100 + 200 + 300 + 400 + 500;"
    script = tmp_path / "script.json"
    script.write_text(json.dumps({
        "proposals": [
            {"analysis": "hang", "decision": "edit", "edits": [{"file": "src/a.c", "old": big_old, "new": "/* HANG */ return 78;"}]},
            {"analysis": "ok", "decision": "edit", "summary": "fold mid", "edits": [{"file": "src/a.c", "old": mid_old, "new": "return 1500;"}]},
        ],
        "verdicts": [{"analysis": "ok", "verdict": "EQUIVALENT"}],
    }), encoding="utf-8")
    monkeypatch.setenv("TEMP", str(tmp_path))
    runs = tmp_path / "runs"
    rc = sa.main(["--config", str(cfg), "--iterations", "2", "--mock-script", str(script), "--runs-dir", str(runs)])
    assert rc == 0
    branch = subprocess.run(["git", "branch", "--list", "shrink/auto-*"], cwd=proj, capture_output=True, text=True).stdout.split()[0]
    committed = subprocess.run(["git", "show", "--name-only", "--format=", branch], cwd=proj, capture_output=True, text=True).stdout.splitlines()
    assert committed == ["src/a.c"]
    assert "TESTFAIL" in next(runs.glob("t-*/shrink.log")).read_text(encoding="utf-8")


def test_claude_call_checks_price_before_api_call():
    from llm import Claude

    fake = _FakeMessages([_reply([_Block(type="tool_use", name="t", id="1", input={})])])
    c = Claude.__new__(Claude)
    c._anthropic, c.client, c.prices, c.spent, c.tokens = None, SimpleNamespace(messages=fake), {"known": (1, 1, 1, 1)}, 0.0, {}
    with pytest.raises(ApiFatal, match="no price"):
        c.call("unknown-model", ["sys"], [{"role": "user", "content": "hi"}], {"name": "t", "input_schema": {}}, 10)
    assert fake.calls == []


def test_static_homonyms_in_different_files_have_independent_attempts(tmp_path):
    cfg = _cfg(tmp_path, editable=["src/*.c", "other/*.c"])
    r1 = mapfile.Routine("helper", "_helper", 0x6000, 32, "code", "src/a.c", 1, "c")
    r2 = mapfile.Routine("helper", "_helper", 0x6020, 32, "code", "other/b.c", 1, "c")
    attempts = {(r1.file, r1.name): 1}
    assert sa.candidate_queue(cfg, [r1, r2], attempts, []) == [r2]


def test_openai_compatible_client_tool_call_and_feedback(monkeypatch):
    import urllib.request
    from llm import OpenAICompatible

    seen_payloads = []
    responses = [
        {
            "choices": [{
                "finish_reason": "tool_calls",
                "message": {
                    "content": None,
                    "tool_calls": [{
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "submit_candidate", "arguments": '{"analysis":"try","decision":"decline"}'},
                    }],
                },
            }],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 200, "prompt_tokens_details": {"cached_tokens": 200}},
        },
        {
            "choices": [{
                "finish_reason": "tool_calls",
                "message": {
                    "content": "ok",
                    "tool_calls": [{
                        "id": "call_2",
                        "type": "function",
                        "function": {"name": "submit_candidate", "arguments": '{"analysis":"done","decision":"decline"}'},
                    }],
                },
            }],
            "usage": {"prompt_tokens": 500, "completion_tokens": 50},
        },
    ]

    class _FakeResp:
        def __init__(self, body: dict):
            self._body = json.dumps(body).encode("utf-8")

        def read(self):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=600):
        seen_payloads.append(json.loads(req.data.decode("utf-8")))
        return _FakeResp(responses.pop(0))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = OpenAICompatible("sk-openai", {"gpt-test": (2.0, 10.0, 0.0, 0.5)}, "https://api.example.com/v1")
    cfg = _cfg(Path("."))
    cfg.proposer_model = cfg.reviewer_model = "gpt-test"
    cfg.knowledge = []
    agent = sa.LLMAgent(cfg, client)
    first = agent.start("first prompt")
    assert first["decision"] == "decline"
    second = agent.feedback("build failed")
    assert second["analysis"] == "done"
    assert len(seen_payloads) == 2
    # Second request translated assistant tool_use + tool_result into OpenAI tool messages.
    roles = [m["role"] for m in seen_payloads[1]["messages"]]
    assert roles == ["system", "user", "assistant", "tool"]
    assert seen_payloads[1]["messages"][3]["tool_call_id"] == "call_1"
    # Usage tally and cost: turn1 = (800*2 + 200*10 + 200*0.5)/1e6, turn2 = (500*2 + 50*10)/1e6.
    assert client.spent == pytest.approx(0.0037 + 0.0015)

    # HTTP 401 maps to ApiFatal.
    import io
    import urllib.error

    def fail_401(req, timeout=600):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b"bad key"))

    monkeypatch.setattr(urllib.request, "urlopen", fail_401)
    with pytest.raises(ApiFatal, match="HTTP 401"):
        client.call("gpt-test", ["sys"], [{"role": "user", "content": "hi"}], sa.PROPOSE_TOOL, 10)


def test_create_client_provider_dispatch():
    from llm import Claude, OpenAICompatible, create_client

    c_local = create_client("openai-compatible", {}, {}, base_url="http://localhost:11434/v1")
    assert isinstance(c_local, OpenAICompatible)
    assert c_local._price_for("local-qwen") == (0.0, 0.0, 0.0, 0.0)

    c_oai = create_client("openai", {"OPENAI_API_KEY": "sk-1"}, {"gpt-x": (1, 1, 0, 0)})
    assert isinstance(c_oai, OpenAICompatible)

    with pytest.raises(ApiFatal, match="OPENAI_API_KEY missing"):
        create_client("openai", {}, {"gpt-x": (1, 1, 0, 0)})

    with pytest.raises(ApiFatal, match="unsupported provider"):
        create_client("unknown-vendor", {}, {})

    c_ant = create_client("anthropic", {"ANTHROPIC_API_KEY": "sk-ant-1"}, {})
    assert isinstance(c_ant, Claude)


@pytest.mark.parametrize("check_regs,flag_mask,message", [
    (["ix"], 0, "unsupported check_regs: ix"),
    (["a", "iy"], 0, "unsupported check_regs: iy"),
    ([], 0, "at least one observable bit"),
    (["f"], 0, "at least one observable bit"),
    ([], 256, "flag_mask"),
    (["a"], -1, "flag_mask"),
    (["a"], 0.5, "flag_mask"),
    ("a", 0, "list of register names"),
    ([1], 0, "list of register names"),
])
def test_verify_ticks_rejects_invalid_observations_before_tools(tmp_path, monkeypatch, check_regs, flag_mask, message):
    import verify_ticks

    def unexpected_tools(*args):
        pytest.fail("invalid observations must fail before tool discovery")

    monkeypatch.setattr(verify_ticks.shutil, "which", unexpected_tools)
    spec = verify_ticks.TicksSpec("routine", vectors=[{}], check_regs=check_regs, flag_mask=flag_mask)
    missing = tmp_path / "missing.bin"
    with pytest.raises(ValueError, match=message):
        verify_ticks.verify_routine_ticks(spec, missing, 0x8000, missing, 0x8000, 0x8000)


def test_ticks_config_refuses_unsupported_register_before_starting(tmp_path):
    cfg = tmp_path / "ticks.toml"
    base = (HERE / "examples" / "template.toml").read_text(encoding="utf-8")
    cfg.write_text(base + '\n[[verify.ticks]]\nroutine = "leaf"\ncheck_regs = ["ix"]\n')
    runs = tmp_path / "runs"
    result = subprocess.run(
        [sys.executable, str(HERE / "shrink_agent.py"), "--config", str(cfg), "--runs-dir", str(runs)],
        capture_output=True, text=True,
    )
    assert result.returncode != 0 and "unsupported check_regs: ix" in result.stderr
    assert "Traceback" not in result.stderr
    assert not runs.exists()


@pytest.mark.parametrize("registers,mask,keys", [
    (["A", "BC", "DE", "HL", "SP"], 0, ["a", "bc", "de", "hl", "sp"]),
    ([], 0x40, ["f"]),
    (["F"], 0x40, ["f"]),
])
def test_ticks_observes_selected_registers_and_masked_flags(registers, mask, keys):
    import verify_ticks

    assert verify_ticks.TicksSpec("leaf", check_regs=registers, flag_mask=mask).observation_keys() == keys


def test_verify_ticks_accepts_equivalent_and_rejects_divergent(tmp_path):
    import shutil
    import verify_ticks

    asm = shutil.which("sjasmplus")
    ticks = shutil.which("z88dk-ticks")
    if not asm or not ticks:
        pytest.skip("requires sjasmplus and z88dk-ticks on PATH")

    def assemble(name: str, body: str) -> Path:
        s = tmp_path / f"{name}.asm"
        b = tmp_path / f"{name}.bin"
        s.write_text(f"    org $8000\n{body}\n", encoding="ascii")
        res = subprocess.run([asm, "--nologo", f"--raw={b}", str(s)], capture_output=True, text=True)
        assert res.returncode == 0, res.stdout + res.stderr
        return b

    base_bin = assemble("base", "    ld a,l\n    add a,a\n    ret")
    good_bin = assemble("good", "    ld a,l\n    sla a\n    ret")
    bad_bin = assemble("bad", "    ld a,l\n    inc a\n    ret")

    spec = verify_ticks.TicksSpec(
        routine="double_l",
        vectors=[{"hl": 0}, {"hl": 1}, {"hl": 42}, {"hl": 0x81}],
        check_regs=["a", "hl", "sp"],
        flag_mask=0x41,  # Z and C match for add a,a vs sla a
    )
    status_ok, detail_ok = verify_ticks.verify_routine_ticks(spec, base_bin, 0x8000, good_bin, 0x8000, 0x8000)
    assert status_ok == "EQUIVALENT", detail_ok

    status_bad, detail_bad = verify_ticks.verify_routine_ticks(spec, base_bin, 0x8000, bad_bin, 0x8000, 0x8000)
    assert status_bad == "DIVERGENT" and "vector #0" in detail_bad, detail_bad


def test_shrink_agent_ticks_diff_rejects_before_review(tmp_path, monkeypatch):
    import verify_ticks

    proj = tmp_path / "proj"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "a.c").write_text(FAKE_SRC, encoding="utf-8")
    (proj / "build.py").write_text(
        FAKE_BUILD + "\nPath('out.bin').write_bytes(b'\\xc9' * 64)\n",
        encoding="utf-8",
    )
    (proj / ".gitignore").write_text("out.map\nout.bin\n", encoding="utf-8")
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(proj, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")

    cfg = tmp_path / "cfg.toml"
    cfg.write_text(textwrap.dedent(f"""\
        [project]
        name = "t"
        root = "{proj.as_posix()}"
        editable = ["src/*.c"]
        [[targets]]
        name = "t1"
        build = "{{python}} build.py"
        map = "out.map"
        origin = 24576
        binary = "out.bin"
        [agent]
        max_rounds = 1
        min_routine_size = 1
        knowledge = []
        [[verify.ticks]]
        routine = "big"
        vectors = [{{ hl = 1 }}]
    """), encoding="utf-8")
    big_old = "return 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10 + 11 + 12;"
    script = tmp_path / "script.json"
    script.write_text(json.dumps({
        "proposals": [
            {"analysis": "wrong fold", "decision": "edit", "edits": [{"file": "src/a.c", "old": big_old, "new": "return 0;"}]},
        ],
        "verdicts": [{"analysis": "should not be called", "verdict": "EQUIVALENT"}],
    }), encoding="utf-8")

    monkeypatch.setattr(verify_ticks, "verify_routine_ticks", lambda *a, **kw: ("DIVERGENT", "vector #0: a=78 != a=0"))
    monkeypatch.setenv("TEMP", str(tmp_path))
    runs = tmp_path / "runs"
    rc = sa.main(["--config", str(cfg), "--iterations", "1", "--mock-script", str(script), "--runs-dir", str(runs)])
    assert rc == 0
    log_text = next(runs.glob("t-*/shrink.log")).read_text(encoding="utf-8")
    assert "TICKS-DIFF" in log_text
    assert "ACCEPT" not in log_text
    # Verdict list must remain untouched because TICKS-DIFF rejected before reviewer was invoked.
    events = next(runs.glob("t-*/events.jsonl")).read_text(encoding="utf-8")
    assert '"kind": "ticks"' in events and '"kind": "review"' not in events
