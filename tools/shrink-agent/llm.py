"""LLM API access for the shrink agent: Anthropic, OpenAI-compatible, cost tracking."""
from __future__ import annotations

import json
import math
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# USD per million tokens: (input, output, 5-minute cache write, cache read).
# Source: platform.claude.com/docs/en/about-claude/pricing, checked 2026-10-12.
# Haiku 5.5 uses its <=100k-token prompt tier. Override in the config [prices].
DEFAULT_PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-fable-5-1": (10.0, 50.0, 12.5, 0.25),
    "claude-opus-5-5": (4.0, 20.0, 5.0, 0.20),
    "claude-sonnet-5-5": (2.0, 10.0, 2.5, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}


class ApiFatal(RuntimeError):
    """An API error that must stop the run (auth, credit, invalid model)."""


class BudgetExhausted(RuntimeError):
    """The remaining budget cannot cover another request; stop without retrying."""


def load_env(env_path: Path) -> dict[str, str]:
    """Parse a dotenv-style file. The process environment is never consulted."""
    if not env_path.is_file():
        raise ApiFatal(f"API key file not found: {env_path}")
    values: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_api_key(env_path: Path) -> str:
    key = load_env(env_path).get("ANTHROPIC_API_KEY", "")
    if not key:
        raise ApiFatal(f"ANTHROPIC_API_KEY missing in {env_path}")
    return key


def is_local_base_url(base_url: str) -> bool:
    if not base_url:
        return False
    host = (urllib.parse.urlparse(base_url).hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"}


def usage_cost(model: str, usage: Any, prices: dict[str, tuple[float, float, float, float]]) -> float:
    if model not in prices:
        raise ApiFatal(f"no price for model {model!r}; add it under [prices] in the config")
    p_in, p_out, p_cw, p_cr = prices[model]
    get = lambda name: int(getattr(usage, name, 0) or 0)  # noqa: E731
    return (
        get("input_tokens") * p_in
        + get("output_tokens") * p_out
        + get("cache_creation_input_tokens") * p_cw
        + get("cache_read_input_tokens") * p_cr
    ) / 1_000_000


def check_prices(model: str, rates: tuple) -> None:
    if len(rates) != 4 or any(not isinstance(p, (int, float)) or not math.isfinite(p) or p < 0 for p in rates):
        raise ApiFatal(f"invalid prices for model {model!r}")


def check_budget_open(spent: float, max_usd: float | None) -> None:
    if max_usd is not None and spent >= max_usd:
        raise BudgetExhausted("budget reached")


def reserve_budget(
    spent: float, max_usd: float | None, model: str, input_tokens: int, max_tokens: int, input_rate: float, output_rate: float
) -> None:
    """Refuse a request whose worst-case cost would exceed the remaining budget.

    The input bound adds 10% plus 1024 tokens of headroom and is charged at the
    dearest applicable input rate; the whole possible output is reserved too.
    """
    if max_usd is None:
        return
    check_budget_open(spent, max_usd)
    input_bound = math.ceil(input_tokens * 1.1) + 1024
    reserve = (input_bound * input_rate + max_tokens * output_rate) / 1_000_000
    if spent + reserve > max_usd:
        raise BudgetExhausted(f"remaining ${max_usd - spent:.4f} cannot reserve ${reserve:.4f} for {model}")


def check_reported_spend(spent: float, max_usd: float | None) -> None:
    if max_usd is not None and spent > max_usd:
        raise ApiFatal("reported usage exceeded the budget estimate; no further requests will be made")


@dataclass
class ToolCall:
    data: dict
    cost: float
    assistant_content: list = field(default_factory=list)
    tool_use_id: str = ""
    history: list = field(default_factory=list)  # messages actually sent for this reply


class Claude:
    """Thin wrapper: one tool call per request, cached system prompt.

    Models with built-in thinking reject a forced tool_choice, so the tool is
    offered with tool_choice auto; a reply without the tool call gets one nudge.
    """

    def __init__(
        self,
        api_key: str,
        prices: dict[str, tuple[float, float, float, float]],
        workspace_id: str = "",
        *,
        max_usd: float | None = None,
    ):
        import anthropic  # imported lazily so dry runs and tests need no SDK

        self._anthropic = anthropic
        headers = {"anthropic-workspace-id": workspace_id} if workspace_id else None
        # An uncertain response must not trigger another potentially billed request.
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=0, timeout=600, default_headers=headers)
        self.prices = prices
        self.max_usd = max_usd
        self.spent = 0.0
        self.tokens: dict[str, dict[str, int]] = {}  # model -> usage field -> total, to reconcile with the Console

    def call(self, model: str, system: list[str], messages: list[dict], tool: dict, max_tokens: int) -> ToolCall:
        if model not in self.prices:
            raise ApiFatal(f"no price for model {model!r}; add it under [prices] in the config")
        system_blocks = [{"type": "text", "text": s} for s in system]
        system_blocks[-1]["cache_control"] = {"type": "ephemeral"}
        msgs, total = list(messages), 0.0
        for attempt in range(2):
            self._check_budget(model, max_tokens, system_blocks, tool, msgs)
            resp = self._create(model, max_tokens, system_blocks, tool, msgs)
            cost = usage_cost(model, resp.usage, self.prices)
            self.spent += cost
            total += cost
            tally = self.tokens.setdefault(model, {})
            for f in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
                tally[f] = tally.get(f, 0) + int(getattr(resp.usage, f, 0) or 0)
            check_reported_spend(self.spent, self.max_usd)
            content = [b.model_dump(exclude_none=True) for b in resp.content]
            for block in resp.content:
                if getattr(block, "type", "") == "tool_use" and block.name == tool["name"]:
                    return ToolCall(dict(block.input), total, content, block.id, msgs)
            if attempt == 0:
                msgs = msgs + [
                    {"role": "assistant", "content": content or [{"type": "text", "text": "(no answer)"}]},
                    {"role": "user", "content": f"Answer only by calling the {tool['name']} tool."},
                ]
        raise RuntimeError(f"model returned no {tool['name']} call (stop_reason={resp.stop_reason})")

    def _check_budget(self, model: str, max_tokens: int, system_blocks: list, tool: dict, messages: list[dict]) -> None:
        rates = self.prices[model]
        check_prices(model, rates)
        if self.max_usd is None:
            return
        check_budget_open(self.spent, self.max_usd)
        try:
            count = self.client.messages.count_tokens(model=model, system=system_blocks, tools=[tool], messages=messages)
        except Exception as exc:
            raise ApiFatal("cannot count input tokens; no generation request sent") from exc
        if not isinstance(count.input_tokens, int) or count.input_tokens < 0:
            raise ApiFatal("invalid input token count; no generation request sent")
        input_rate = max(rates[0], rates[2], rates[3])
        reserve_budget(self.spent, self.max_usd, model, count.input_tokens, max_tokens, input_rate, rates[1])

    def _create(self, model: str, max_tokens: int, system_blocks: list, tool: dict, messages: list[dict]):
        a = self._anthropic
        try:
            return self.client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system_blocks,
                tools=[tool],
                tool_choice={"type": "auto", "disable_parallel_tool_use": True},
                messages=messages,
            )
        except (a.AuthenticationError, a.PermissionDeniedError, a.NotFoundError) as exc:
            raise ApiFatal(f"{type(exc).__name__}: {exc}") from exc
        except a.BadRequestError as exc:
            # A 400 repeats on every request (key scope, credit, model, schema): stop the run.
            msg = str(exc)
            if "workspace" in msg.lower():
                msg += (
                    "\nFix: add ANTHROPIC_WORKSPACE_ID=wrkspc_... to the .env file (Console -> Settings ->"
                    " Workspaces), or create a key inside a workspace."
                )
            raise ApiFatal(msg) from exc
        except a.APIError as exc:
            raise ApiFatal(f"API response unavailable; cost may be unknown; stopping without retry: {type(exc).__name__}") from exc


class OpenAICompatible:
    """Stdlib OpenAI-compatible Chat Completions client supporting tool calls."""

    def __init__(
        self,
        api_key: str,
        prices: dict[str, tuple[float, float, float, float]],
        base_url: str = "https://api.openai.com/v1",
        *,
        max_usd: float | None = None,
    ):
        self.api_key = api_key
        self.prices = prices
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.max_usd = max_usd
        self.spent = 0.0
        self.tokens: dict[str, dict[str, int]] = {}

    def _price_for(self, model: str) -> tuple[float, float, float, float]:
        if model in self.prices:
            return self.prices[model]
        if is_local_base_url(self.base_url):
            return (0.0, 0.0, 0.0, 0.0)
        raise ApiFatal(f"no price for model {model!r}; add it under [prices] in the config")

    @staticmethod
    def _translate_messages(system: list[str], messages: list[dict]) -> list[dict]:
        out: list[dict] = [{"role": "system", "content": "\n\n".join(system)}]
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content")
            if isinstance(content, str):
                out.append({"role": role, "content": content})
                continue
            if not isinstance(content, list):
                out.append({"role": role, "content": str(content or "")})
                continue
            if role == "user" and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_result":
                        out.append({
                            "role": "tool",
                            "tool_call_id": str(b.get("tool_use_id", "")),
                            "content": str(b.get("content", "")),
                        })
                continue
            if role == "assistant":
                texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text" and b.get("text")]
                tool_calls = [
                    {
                        "id": str(b.get("id", "")),
                        "type": "function",
                        "function": {
                            "name": str(b.get("name", "")),
                            "arguments": json.dumps(b.get("input", {})),
                        },
                    }
                    for b in content
                    if isinstance(b, dict) and b.get("type") == "tool_use"
                ]
                entry: dict[str, Any] = {"role": "assistant", "content": "\n".join(texts) if texts else None}
                if tool_calls:
                    entry["tool_calls"] = tool_calls
                out.append(entry)
                continue
            joined = "\n".join(
                b.get("text", "") if isinstance(b, dict) else str(b) for b in content
            )
            out.append({"role": role, "content": joined})
        return out

    def _post(self, payload: dict) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            if exc.code in (400, 401, 403, 404):
                raise ApiFatal(f"HTTP {exc.code}: {body}") from exc
            raise ApiFatal(f"HTTP {exc.code}; cost may be unknown; stopping without retry: {body}") from exc
        except (OSError, ValueError) as exc:  # URLError and timeouts are OSErrors; ValueError is an unreadable body
            raise ApiFatal(f"API response unavailable; cost may be unknown; stopping without retry: {type(exc).__name__}") from exc

    def call(self, model: str, system: list[str], messages: list[dict], tool: dict, max_tokens: int) -> ToolCall:
        rates = self._price_for(model)
        check_prices(model, rates)
        p_in, p_out, _p_cw, p_cr = rates
        openai_tool = {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": tool.get("input_schema", {"type": "object"}),
            },
        }
        msgs, total = list(messages), 0.0
        finish_reason = ""
        for attempt in range(2):
            payload = {
                "model": model,
                "max_tokens": max_tokens,
                "messages": self._translate_messages(system, msgs),
                "tools": [openai_tool],
                "tool_choice": "auto",
            }
            # No token-count endpoint is assumed: each token encodes at least one
            # byte of the serialized request, so its UTF-8 size bounds the input.
            input_bound = len(json.dumps(payload).encode("utf-8"))
            reserve_budget(self.spent, self.max_usd, model, input_bound, max_tokens, max(p_in, p_cr), p_out)
            resp = self._post(payload)
            usage = resp.get("usage") or {}
            prompt_tok = int(usage.get("prompt_tokens", 0) or 0)
            comp_tok = int(usage.get("completion_tokens", 0) or 0)
            details = usage.get("prompt_tokens_details") or {}
            cached_tok = int(details.get("cached_tokens", 0) or 0)
            uncached_in = max(0, prompt_tok - cached_tok)
            cost = (uncached_in * p_in + comp_tok * p_out + cached_tok * p_cr) / 1_000_000
            self.spent += cost
            total += cost
            tally = self.tokens.setdefault(model, {})
            tally["input_tokens"] = tally.get("input_tokens", 0) + uncached_in
            tally["output_tokens"] = tally.get("output_tokens", 0) + comp_tok
            tally["cache_read_input_tokens"] = tally.get("cache_read_input_tokens", 0) + cached_tok
            check_reported_spend(self.spent, self.max_usd)

            choice = (resp.get("choices") or [{}])[0]
            finish_reason = str(choice.get("finish_reason", ""))
            message = choice.get("message") or {}
            content_blocks: list[dict] = []
            if message.get("content"):
                content_blocks.append({"type": "text", "text": str(message["content"])})
            matched_data: dict | None = None
            matched_id = ""
            for tc in message.get("tool_calls") or []:
                fn = tc.get("function") or {}
                tc_id = str(tc.get("id", ""))
                raw_args = fn.get("arguments", "{}")
                try:
                    parsed = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except (json.JSONDecodeError, TypeError):
                    parsed = None
                if parsed is not None:
                    content_blocks.append({
                        "type": "tool_use",
                        "id": tc_id,
                        "name": str(fn.get("name", "")),
                        "input": parsed,
                    })
                    if matched_data is None and fn.get("name") == tool["name"] and isinstance(parsed, dict):
                        matched_data = parsed
                        matched_id = tc_id
            if matched_data is not None:
                return ToolCall(matched_data, total, content_blocks, matched_id, msgs)
            if attempt == 0:
                msgs = msgs + [
                    {"role": "assistant", "content": content_blocks or [{"type": "text", "text": "(no answer)"}]},
                    {"role": "user", "content": f"Answer only by calling the {tool['name']} tool with valid JSON arguments."},
                ]
        raise RuntimeError(f"model returned no valid {tool['name']} call (finish_reason={finish_reason})")


def create_client(
    provider: str,
    env: dict[str, str],
    prices: dict[str, tuple[float, float, float, float]],
    base_url: str = "",
    api_key_env: str = "",
    max_usd: float | None = None,
):
    """Instantiate an Anthropic or OpenAI-compatible client from config and dotenv map."""
    prov = (provider or "anthropic").strip().lower()
    if prov == "anthropic":
        env_name = api_key_env or "ANTHROPIC_API_KEY"
        key = env.get(env_name, "")
        if not key:
            raise ApiFatal(f"{env_name} missing in env file")
        return Claude(key, prices, env.get("ANTHROPIC_WORKSPACE_ID", ""), max_usd=max_usd)
    if prov in {"openai", "openai-compatible"}:
        resolved_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        env_name = api_key_env or "OPENAI_API_KEY"
        key = env.get(env_name, "")
        if not key and not is_local_base_url(resolved_url):
            raise ApiFatal(f"{env_name} missing in env file for endpoint {resolved_url}")
        return OpenAICompatible(key, prices, resolved_url, max_usd=max_usd)
    raise ApiFatal(f"unsupported provider {provider!r}; expected 'anthropic', 'openai', or 'openai-compatible'")
