#!/usr/bin/env python3
"""Send files through the official BridgeZX client with target/IP safeguards.

Named devices live under the "devices" key of the official BridgeZX config.
A device is identified by the MAC of its Wi-Fi module; its IP is only the last
address where that MAC was verified, so a DHCP change cannot rebind a name.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Callable, Sequence


EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_UNCERTAIN = 4
EXIT_WRONG_MACHINE = 5
EXIT_INTERRUPTED = 130

_DEVICE_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
_ARP_LINE = re.compile(
    r"(\d+\.\d+\.\d+\.\d+)\D.*?\b((?:[0-9a-f]{1,2}[:-]){5}[0-9a-f]{1,2})\b", re.I
)


class UsageError(ValueError):
    """The local invocation cannot safely start a transfer."""


@dataclass(frozen=True)
class BridgeZXAPI:
    default_port: int
    ready_status: Any
    load_config: Callable[[], dict[str, Any]]
    save_config: Callable[[dict[str, Any]], None]
    remember_ip: Callable[[str], None]
    probe: Callable[..., Any]
    send_queue: Callable[..., Any]
    build_remote_path_map: Callable[..., Any]
    progress: Callable[[str], None]
    finish_progress: Callable[[], None]
    neighbours: Callable[[], dict[str, str]]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Send files to ZX Spectrum through the official BridgeZX engine."
    )
    parser.add_argument("sources", nargs="*", help="Local files/directories to send")
    parser.add_argument("--client-root", help="BridgeZX repo root or client directory")
    parser.add_argument(
        "--device", help="Registered machine name; with --ip, (re)binds it"
    )
    parser.add_argument(
        "--ip", help="Spectrum IP (default: the device's last verified IP)"
    )
    parser.add_argument("--port", type=int, help="BridgeZX TCP port")
    parser.add_argument("--target", choices=("classic", "next"))
    parser.add_argument("--destination", metavar="REMOTE_PATH")
    parser.add_argument(
        "--ordered",
        action="store_true",
        help="Send each source as a separate operation in argument order",
    )
    parser.add_argument("--quiet", action="store_true")
    management = parser.add_mutually_exclusive_group()
    management.add_argument(
        "--devices", action="store_true", help="List registered machines and exit"
    )
    management.add_argument(
        "--forget", metavar="NAME", help="Remove a registered machine and exit"
    )
    return parser


def _add_client_root(value: str) -> None:
    root = Path(value).expanduser().resolve()
    for candidate in (root, root / "client"):
        if (candidate / "bridgezx" / "__init__.py").is_file():
            sys.path.insert(0, str(candidate))
            return
    raise UsageError(
        f"BridgeZX client not found under {root}; expected bridgezx/__init__.py "
        "or client/bridgezx/__init__.py"
    )


def _arp_table() -> dict[str, str]:
    """Best-effort IPv4 -> MAC map from the OS neighbour cache; empty if unavailable."""
    commands = (
        (["arp", "-a"],) if os.name == "nt" else (["arp", "-an"], ["ip", "-4", "neigh"])
    )
    for command in commands:
        try:
            output = subprocess.run(
                command, capture_output=True, text=True, errors="replace", timeout=5
            ).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        table = {}
        for ip, raw in _ARP_LINE.findall(output):
            mac = ":".join(part.zfill(2) for part in re.split("[:-]", raw.lower()))
            if mac not in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff"):
                table[ip] = mac
        if table:
            return table
    return {}


def _load_bridgezx(client_root: str | None) -> BridgeZXAPI:
    selected_root = client_root or os.environ.get("BRIDGEZX_CLIENT_ROOT")
    if selected_root:
        _add_client_root(selected_root)
    try:
        from bridgezx import constants
        from bridgezx.config import load_config, remember_ip, save_config
        from bridgezx.transfer import (
            ProbeStatus,
            build_remote_path_map,
            default_progress_printer,
            finish_progress_line,
            probe,
            send_queue,
        )
    except ImportError as exc:
        missing = getattr(exc, "name", None)
        detail = f" (missing {missing})" if missing else ""
        raise UsageError(
            "BridgeZX Python client is unavailable, incomplete, or incompatible"
            f"{detail}; provide a current client through --client-root or "
            "BRIDGEZX_CLIENT_ROOT"
        ) from exc
    return BridgeZXAPI(
        default_port=constants.LAIN_PORT,
        ready_status=ProbeStatus.READY,
        load_config=load_config,
        save_config=save_config,
        remember_ip=remember_ip,
        probe=probe,
        send_queue=send_queue,
        build_remote_path_map=build_remote_path_map,
        progress=default_progress_printer,
        finish_progress=finish_progress_line,
        neighbours=_arp_table,
    )


def _selected_ip(explicit: str | None, api: BridgeZXAPI) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    config = api.load_config()
    last = str(config.get("last_ip") or "").strip()
    if last:
        return last
    history = config.get("ip_history") or []
    if history:
        candidate = str(history[0]).strip()
        if candidate:
            return candidate
    raise UsageError("No BridgeZX IP given and no IP exists in BridgeZX history")


def _devices(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    found = config.get("devices")
    if not isinstance(found, dict):
        return {}
    return {
        str(name): entry for name, entry in found.items() if isinstance(entry, dict)
    }


def _device_name(raw: str) -> str:
    name = raw.strip().lower()
    if not _DEVICE_NAME.fullmatch(name):
        raise UsageError(
            "Device names use a-z, 0-9, '-' and '_' (at most 32 characters)"
        )
    return name


def _select_machine(
    args: argparse.Namespace, api: BridgeZXAPI, config: dict[str, Any]
) -> tuple[str, str | None]:
    """Return (ip, device name or None); the registry outranks the shared last_ip."""
    devices = _devices(config)
    name = _device_name(args.device) if args.device is not None else None
    explicit = (args.ip or "").strip()
    if args.ip is not None and not explicit:
        raise UsageError("--ip cannot be blank")
    if name is None and not explicit and devices:
        last = str(config.get("last_ip") or "").strip()
        only = next(iter(devices)) if len(devices) == 1 else None
        # A lone device is the default only while the shared last_ip agrees with it.
        if only is None or last not in ("", devices[only].get("ip")):
            raise UsageError(
                f"No machine selected; registered: {', '.join(sorted(devices))}"
                + (f"; last BridgeZX IP: {last}" if last else "")
                + "; supply --device or --ip"
            )
        name = only
    if explicit:
        return explicit, name
    if name is not None:
        ip = str(devices.get(name, {}).get("ip") or "").strip()
        if not ip:
            known = ", ".join(sorted(devices)) or "none"
            raise UsageError(
                f"No known IP for device '{name}' (registered: {known}); supply --ip"
            )
        return ip, name
    return _selected_ip(None, api), None


def _verify(
    name: str | None,
    ip: str,
    target: str,
    mac: str | None,
    devices: dict[str, dict[str, Any]],
    *,
    explicit_ip: bool,
) -> tuple[str | None, str | None]:
    """Return the device name and any identity check failure."""
    owner = next((n for n, d in devices.items() if mac and d.get("mac") == mac), None)
    if name is None:
        return owner, None
    if owner not in (None, name):
        return name, f"{ip} is device '{owner}', not '{name}'"
    known = devices.get(name)
    if known:
        stored = known.get("mac")
        if stored and mac and stored != mac:
            return name, (
                f"{ip} is another machine (MAC {mac}), not '{name}' (MAC {stored}); "
                f"supply the current IP of '{name}', or --forget {name} if its Wi-Fi "
                "module was replaced"
            )
        if not (stored and mac) and not explicit_ip:
            return name, f"cannot verify '{name}' at its remembered IP; supply its current --ip"
        if not (stored and mac) and known.get("target") not in (None, target):
            return name, (
                f"{ip} runs the {target} server but '{name}' is registered as "
                f"{known['target']} and no MAC is available to confirm the machine; "
                f"supply its current IP, or --forget {name} to register it again"
            )
    return name, None


def _moved_hint(
    api: BridgeZXAPI, ip: str, name: str | None, known: dict[str, Any] | None
) -> str:
    """Explain a silent IP from the neighbour cache; never probes another address."""
    mac = (known or {}).get("mac")
    if not mac:
        return ""
    table = api.neighbours()
    elsewhere = sorted(
        address for address, seen in table.items() if seen == mac and address != ip
    )
    if elsewhere:
        return (
            f"'{name}' (MAC {mac}) may have moved to {elsewhere[0]}; "
            f"confirm the displayed IP before retrying with --device {name} --ip {elsewhere[0]}"
        )
    if table.get(ip, mac) != mac:
        return f"{ip} now belongs to another host; '{name}' has changed IP"
    return ""


def _save_device(
    api: BridgeZXAPI, name: str, ip: str, mac: str | None, target: str
) -> None:
    config = api.load_config()
    devices = _devices(config)
    for other, entry in devices.items():
        if other != name and entry.get("ip") == ip:
            entry["ip"] = ""  # one IP, one owner: a stale binding must not be reused
    devices[name] = {
        "ip": ip,
        "mac": mac or devices.get(name, {}).get("mac"),
        "target": target,
        "seen": date.today().isoformat(),
    }
    config["devices"] = devices
    api.save_config(config)


def _manage(args: argparse.Namespace, api: BridgeZXAPI) -> int:
    if args.sources:
        raise UsageError(
            "--devices and --forget take no sources; did you mean --device?"
        )
    config = api.load_config()
    devices = _devices(config)
    if args.forget is not None:
        name = _device_name(args.forget)
        if name not in devices:
            raise UsageError(f"Unknown device '{name}'")
        del devices[name]
        config["devices"] = devices
        api.save_config(config)
        print(f"forgotten: {name}")
    for name, entry in sorted(devices.items()):
        print(
            f"{name}: ip={entry.get('ip') or 'unknown'} target={entry.get('target')} "
            f"mac={entry.get('mac') or 'unknown'} seen={entry.get('seen')}"
        )
    if not devices:
        print("(no devices registered)")
    return 0


def _resolve_sources(values: Sequence[str], api: BridgeZXAPI) -> list[str]:
    sources: list[str] = []
    for value in values:
        if not value.strip():
            raise UsageError("Source path cannot be blank")
        path = Path(value).expanduser().resolve()
        if not path.exists():
            raise UsageError(f"Source not found: {path}")
        if not (path.is_file() or path.is_dir()):
            raise UsageError(f"Source is not a file or directory: {path}")
        sources.append(str(path))

    # The BridgeZX planner owns recursive filtering, limits, naming, and
    # collision checks. Validate every source before any ordered transfer starts.
    try:
        api.build_remote_path_map(sources)
    except (OSError, ValueError) as exc:
        raise UsageError(str(exc)) from exc
    return sources


def _send_operation(
    api: BridgeZXAPI,
    ip: str,
    port: int,
    sources: Sequence[str],
    *,
    destination: str | None,
    detected_target: str,
    quiet: bool,
) -> tuple[int, str]:
    try:
        result = api.send_queue(
            ip,
            list(sources),
            port=port,
            progress=None if quiet else api.progress,
            destination=destination,
            target=detected_target,
            expected_target=detected_target,
        )
    except KeyboardInterrupt as exc:
        if not quiet:
            api.finish_progress()
        message = str(exc).strip()
        if message:
            return EXIT_INTERRUPTED, f"uncertain: {message}"
        return EXIT_INTERRUPTED, "interrupted: transfer cancelled"
    if not quiet:
        api.finish_progress()
    if result.ok:
        return 0, str(result.message)
    if result.outcome_unknown:
        return EXIT_UNCERTAIN, f"uncertain: {result.message}"
    return EXIT_ERROR, f"error: {result.message}"


def run(args: argparse.Namespace, api: BridgeZXAPI) -> int:
    if args.devices or args.forget is not None:
        return _manage(args, api)
    if not args.sources:
        raise UsageError("No sources given")
    try:
        config = api.load_config()
        devices = _devices(config)
        ip, name = _select_machine(args, api, config)
        sources = _resolve_sources(args.sources, api)
    except KeyboardInterrupt:
        print("interrupted: transfer preparation cancelled", file=sys.stderr)
        return EXIT_INTERRUPTED
    port = args.port if args.port is not None else api.default_port

    where = f"{ip}:{port}" + (f", device '{name}'" if name else "")
    try:
        probe_result = api.probe(ip, port=port)
        ready = probe_result.status == api.ready_status
        mac = api.neighbours().get(ip) if ready else None
    except KeyboardInterrupt:
        print("interrupted: probe cancelled", file=sys.stderr)
        return EXIT_INTERRUPTED
    if not ready:
        print(f"error: {probe_result.message} ({where})", file=sys.stderr)
        known = devices.get(name) if name else None
        if known and not args.ip:
            print(
                f"note: '{name}' was last verified at {ip} on {known.get('seen')}",
                file=sys.stderr,
            )
        hint = _moved_hint(api, ip, name, known)
        if hint:
            print(f"note: {hint}", file=sys.stderr)
        return EXIT_ERROR

    detected = str(probe_result.target or "").strip()
    if detected not in {"classic", "next"}:
        print("error: BridgeZX probe did not identify Classic or Next", file=sys.stderr)
        return EXIT_ERROR
    if args.target and args.target != detected:
        print(
            f"error: requested {args.target}, but BridgeZX detected {detected} "
            f"at {ip}:{port}",
            file=sys.stderr,
        )
        return EXIT_ERROR
    name, problem = _verify(name, ip, detected, mac, devices, explicit_ip=bool((args.ip or "").strip()))
    if problem:
        print(f"error: machine identity check failed, nothing sent: {problem}", file=sys.stderr)
        return EXIT_WRONG_MACHINE

    api.remember_ip(ip)
    if name:
        try:
            _save_device(api, name, ip, mac, detected)
        except Exception as exc:
            print(f"warning: device '{name}' was not saved: {exc}", file=sys.stderr)
    else:
        print(
            f"note: {ip} is not a registered device; add --device <name> to remember it",
            file=sys.stderr,
        )
    version = f" {probe_result.version}" if probe_result.version else ""
    device = f", device '{name}'" if name else ""
    print(f"ready: {ip}:{port} ({detected}{version}{device})")
    print(f"destination: {args.destination or '(server directory)'}")

    operations = [[source] for source in sources] if args.ordered else [sources]
    completed = 0
    for operation in operations:
        code, message = _send_operation(
            api,
            ip,
            port,
            operation,
            destination=args.destination,
            detected_target=detected,
            quiet=args.quiet,
        )
        print(message, file=sys.stdout if code == 0 else sys.stderr)
        if code:
            if args.ordered:
                print(f"failed source: {operation[0]}", file=sys.stderr)
                print(
                    f"ordered sequence stopped after {completed} of {len(operations)} operations",
                    file=sys.stderr,
                )
            return code
        completed += 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        api = _load_bridgezx(args.client_root)
        return run(args, api)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
