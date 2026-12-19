#!/usr/bin/env python3
"""Read-only preflight for Z80/Spectrum optimization analysis."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

COMMON_SCRIPTS = Path(__file__).resolve().parents[2] / "shrink-z80" / "scripts"
if str(COMMON_SCRIPTS) not in sys.path:
    sys.path.append(str(COMMON_SCRIPTS))

from scan_common import EXCLUDE_DIRS, GENERATED_DIRS, HOST_ONLY_DIRS, TOP_LEVEL_FILES, walk_files  # noqa: E402

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11 fallback for simple policy files.
    tomllib = None

SOURCE_EXTS = {".c", ".h", ".asm", ".s", ".inc", ".cfg", ".ld", ".opt", ".rul"}
MTIME_SKEW_SECONDS = 2.0
ARTIFACT_GLOBS = {
    "maps": ["*.map"],
    "symbols": ["*.sym", "*.noi", "*.sld"],
    "listings": ["*.lst", "*.lis"],
    "generated_asm": ["*.asm", "*.opt"],
    "size_reports": ["size_report*.json", "*size*.json"],
    "overlay_sizes": ["overlay_sizes*.json"],
    "logs": ["*.log"],
    "taps": ["*.tap", "*.TAP"],
    "snapshots": ["*.sna", "*.z80", "*.szx"],
    "binaries": ["*.bin", "*.ovl", "*.OVL", "*.dat", "*.DAT"],
    "sdcc_dumps": ["*.adb", "*.adb.json", "*.dump", "*.ic", "*.graph"],
}
CORE_IGNORE_DIRS = EXCLUDE_DIRS | {".mex"}
GENERATED_OUTPUT_DIRS = GENERATED_DIRS | {"dist"}
SOURCE_IGNORE_DIRS = GENERATED_OUTPUT_DIRS | {"release"}
BUILD_FILES = {name.lower() for name in TOP_LEVEL_FILES}


def run(cmd, cwd, timeout=5):
    try:
        p = subprocess.run(
            cmd, cwd=str(cwd), text=True, capture_output=True, timeout=timeout
        )
        return {
            "ok": p.returncode == 0,
            "code": p.returncode,
            "out": p.stdout.strip(),
            "err": p.stderr.strip(),
            "cmd": cmd,
        }
    except Exception as e:
        return {"ok": False, "code": None, "out": "", "err": str(e), "cmd": cmd}


def rel(p: Path, root: Path) -> str:
    try:
        return p.relative_to(root).as_posix()
    except Exception:
        return str(p)


def inventory(root: Path):
    sources = []
    artifacts = {key: [] for key in ARTIFACT_GLOBS}
    for path in walk_files(root, CORE_IGNORE_DIRS):
        relative = path.relative_to(root)
        dirs = {part.lower() for part in relative.parts[:-1]}
        if SOURCE_IGNORE_DIRS.isdisjoint(dirs):
            sources.append(path)
        for key, globs in ARTIFACT_GLOBS.items():
            if not any(fnmatch(path.name, glob) for glob in globs):
                continue
            if key == "generated_asm" and GENERATED_OUTPUT_DIRS.isdisjoint(dirs):
                continue
            artifacts[key].append(relative.as_posix())
    return sources, {key: sorted(paths)[:120] for key, paths in artifacts.items()}


def is_host_only(p: Path, root: Path) -> bool:
    try:
        parts = p.relative_to(root).parts[:-1]
    except ValueError:
        parts = p.parts[:-1]
    return any(part.lower() in HOST_ONLY_DIRS for part in parts)


def detect_sources(root: Path, files: list[Path]):
    exts = {".c": 0, ".h": 0, ".asm": 0, ".s": 0, ".inc": 0, ".py": 0}
    newest = None
    for p in files:
        e = p.suffix.lower()
        if e in exts:
            exts[e] += 1
        if (e in SOURCE_EXTS or e == ".mk" or p.name.lower() in BUILD_FILES) and not is_host_only(p, root):
            m = p.stat().st_mtime
            if newest is None or m > newest[1]:
                newest = (p, m)
    return exts, newest


def freshness(root: Path, artifacts, newest_source):
    if newest_source is None:
        return {
            "status": "unknown",
            "method": "mtime_heuristic",
            "reason": "no source files detected",
        }
    candidates = []
    for key in ("maps", "size_reports", "overlay_sizes", "taps", "snapshots", "binaries"):
        for r in artifacts.get(key, []):
            p = root / r
            if p.exists():
                candidates.append((key, p, p.stat().st_mtime))
    if not candidates:
        return {
            "status": "missing",
            "method": "mtime_heuristic",
            "reason": "no build artifacts detected",
            "newest_source": rel(newest_source[0], root),
        }
    newest_art = max(candidates, key=lambda x: x[2])
    stale = (newest_source[1] - newest_art[2]) > MTIME_SKEW_SECONDS
    return {
        "status": "mtime_stale" if stale else "mtime_fresh_or_unknown",
        "method": "mtime_heuristic",
        "newest_source": rel(newest_source[0], root),
        "newest_artifact": rel(newest_art[1], root),
        "message": "MTIME BASELINE STALE, rebuild required for proven deltas"
        if stale
        else "mtime heuristic only; rebuild current worktree for PROVEN deltas",
    }


def load_policy(root: Path):
    for name in (".z80opt.toml", "z80opt.toml"):
        path = root / name
        if not path.is_file():
            continue
        try:
            if tomllib:
                return {
                    "status": "declared",
                    "path": rel(path, root),
                    "data": tomllib.loads(path.read_text(encoding="utf-8")),
                }
            return {
                "status": "declared_unparsed",
                "path": rel(path, root),
                "data": {},
                "warning": "tomllib unavailable",
            }
        except Exception as e:
            return {
                "status": "invalid",
                "path": rel(path, root),
                "data": {},
                "error": str(e),
            }
    return {"status": "inferred", "path": None, "data": {}}


def _path_tokens(root: Path, files: list[Path]) -> tuple[set[str], set[str]]:
    dirs: set[str] = set()
    stems: set[str] = set()
    for p in files:
        r = rel(p, root).lower()
        parts = Path(r).parts
        dirs.update(parts[:-1])
        stems.update(tok for tok in re.split(r"[^a-z0-9+]+", r) if tok)
    return dirs, stems


def content_hints(files: list[Path]):
    hints = set()
    hardware = set()
    abi = set()
    toolchain = set()
    scan_exts = {".asm", ".s", ".inc", ".c", ".h", ".cfg", ".ld", ".lst", ".lis"}
    for p in files:
        recipe = p.name.lower() in BUILD_FILES or p.suffix.lower() == ".mk"
        if not recipe and p.suffix.lower() not in scan_exts:
            continue
        try:
            with p.open(encoding="utf-8", errors="ignore") as stream:
                t = stream.read(200000).lower()
        except OSError:
            continue
        if recipe:
            if p.suffix.lower() in {".cmd", ".bat"}:
                t = re.sub(r"(?m)^[ \t]*(?:@?rem\b|::).*", "", t)
            else:
                t = re.sub(r"(?<!\S)#.*", "", t)
        if re.search(r"\bout\s*\(\s*(?:0xfe|\$fe|254)\b|\+zx\b|\bspectrum\b|\besxdos\b|\bdivmmc\b", t):
            hints.add("zx-spectrum")
        if re.search(r"\bout\s*\(\s*(?:0xfe|\$fe|254)\b", t):
            hints.add("graphics-render")
            hardware.add("border-or-beeper")
        if re.search(r"\bim\s+2\b|\bim2\b", t):
            hints.add("interrupts")
            hardware.add("im2")
        if re.search(r"#pragma\s+output\b|\bz88dk\b|\+zx\b|\+zxn\b", t):
            hints.add("c-heavy")
            toolchain.add("z88dk")
        if re.search(r"__z88dk_fastcall|__smallc|__z88dk_callee|__sdcccall\b|__naked\b", t):
            abi.add("custom-abi")
        if "__z88dk_fastcall" in t:
            abi.add("fastcall")
        if "__z88dk_callee" in t:
            abi.add("callee")
        if "__sdcccall" in t:
            abi.add("sdcccall")
        if "__naked" in t:
            abi.add("naked")
        if "__preserves_regs" in t:
            abi.add("preserves-regs")
        if re.search(r"(?:callee_saves|--callee-saves)\b", t):
            abi.add("callee-saves")
        if re.search(r"\b(?:sdcc|zsdcc)\b|--dump-i-code|--dump-graphs|--peep-file", t):
            toolchain.add("sdcc")
        if re.search(r"\bsjasmplus\b|\bdevice\s+zxspectrum|\bsldopt\b", t):
            toolchain.add("sjasmplus")
        if re.search(r"\bpasmo\b", t):
            toolchain.add("pasmo")
        if re.search(r"\brasm\b", t):
            toolchain.add("rasm")
        if re.search(r"\b(?:0xfffd|65533|0xbffd|49149|psg)\b|\$(?:fffd|bffd)\b|\bay-3-8912\b", t):
            hardware.add("ay")
        if re.search(r"\bin\s+a\s*,\s*\(\s*(?:0xfe|\$fe|254)\b|\bkeyboard\b", t):
            hardware.add("keyboard")
        if re.search(r"\bin\s+a\s*,\s*\(\s*(?:0xff|\$ff|255)\b|\bfloating[- ]bus\b", t):
            hardware.add("floating-bus")
        if re.search(r"\borg\s+(?:0x8000|\$8000|32768)\b", t):
            hints.add("asm-heavy")
        if re.search(r"\b(?:cpm|bdos|bios)\b|(?<![0-9a-f])(?:0x0005|\$0005)\b", t):
            hints.add("cpm")
        if re.search(r"\b(?:msx|vdp)\b", t):
            hints.add("msx")
        if re.search(r"\b(?:amstrad|cpc)\b", t):
            hints.add("cpc")
        if re.search(r"(?<![\w+])\+(?:2a|3)\b|\bplus3\b", t):
            hardware.add("128k-family")
        if re.search(r"\b(?:nextreg|zxnext|specnext)\b|(?<![\w+])\+zxn\b|\bz80n\b", t):
            hints.add("next")
        if re.search(
            r"\b(?:zx0|dzx0\w*|tramazx(?:_compact|_end|_short)?|zx7|zx2|zx5|upkr|salvador|"
            r"lzsa[12]?|apultra|lz48|lz49|exomizer)\b|\.tzc\b", t
        ):
            hints.add("compression")
        if re.search(r"\b(?:clib_opt_printf|clib_malloc_heap_size|clib_stdio_heap_size|clib_exit_stack_size|crt_enable_restart)\b", t):
            hints.add("z88dk-crt-pragmas")
        if re.search(r"\b_bitint\s*\(", t):
            hints.add("bitint")
        if re.search(r"\brc2014\b", t):
            hints.add("rc2014")
    return hints, hardware, abi, toolchain


def detect_target(dirs, tokens, artifacts, hints, policy):
    declared = str(policy.get("data", {}).get("target", "") or "").strip()
    if declared and declared != "unknown":
        return {"target": declared, "source": "policy"}
    if "next" in hints:
        return {"target": "next", "source": "hints"}
    if "zx-spectrum" in hints or "spectrum" in tokens or artifacts.get("taps"):
        return {"target": "zx-spectrum", "source": "hints"}
    if "next" in dirs or tokens & {"zxnext", "specnext", "zxn"}:
        return {"target": "next", "source": "hints"}
    for target in ("msx", "cpc", "cpm", "rc2014"):
        if target in hints or target in tokens:
            return {"target": target, "source": "hints"}
    return {
        "target": declared or "unknown",
        "source": "policy" if declared else "inferred",
    }


RELEASE_FORBIDDEN_TAGS = {
    "undocumented",
    "smc",
    "sp_abuse",
    "interrupt_windows",
}


def policy_rejects(policy):
    data = policy.get("data") if isinstance(policy, dict) else {}
    if not isinstance(data, dict):
        return []
    forbidden = data.get("forbidden", {})
    if not isinstance(forbidden, dict):
        forbidden = {}
    rejected = {str(k).strip().lower() for k, v in forbidden.items() if v is True}
    explicit_allowed = {str(k).strip().lower() for k, v in forbidden.items() if v is False}
    constraints = data.get("constraints", {})
    if isinstance(constraints, dict):
        maint = str(constraints.get("maintainability", "") or "").strip().lower()
        if maint == "release":
            rejected |= (RELEASE_FORBIDDEN_TAGS - explicit_allowed)
    return sorted(rejected)


def detect_build_hints(root: Path, files: list[Path], policy):
    data = policy.get("data", {}) if isinstance(policy.get("data"), dict) else {}
    build = data.get("build", {}) if isinstance(data.get("build", {}), dict) else {}
    recipes = sorted(p.name for p in files if p.parent == root and p.name.lower() in BUILD_FILES)
    tools = {}
    for name in (
        "make",
        "zcc",
        "z80asm",
        "sdcc",
        "sjasmplus",
        "pasmo",
        "rasm",
        "appmake",
        "z88dk-z80nm",
        "z88dk-dis",
        "z88dk-ticks",
        "fuse",
        "zesarux",
        "profile2map",
        "salvador",
        "tramazx",
        "upkr",
        "strop",
        "upeepz80",
    ):
        tools[name] = bool(shutil.which(name))
    return {
        "policy_command": str(build.get("command", "") or ""),
        "files": recipes,
        "tools": tools,
        "note": "hints only; preflight does not run builds",
    }

def detect_profile(tokens, artifacts, sources, hints):
    profile = list(hints)
    if "spectrum" in tokens or "zx" in tokens or artifacts.get("taps"):
        profile.append("zx-spectrum")
    if sources.get(".c", 0) and (sources.get(".asm", 0) or sources.get(".s", 0)):
        profile.append("mixed-c-asm")
    elif sources.get(".c", 0):
        profile.append("c-heavy")
    elif sources.get(".asm", 0) or sources.get(".s", 0):
        profile.append("asm-heavy")
    if "overlay" in tokens or "overlays" in tokens or artifacts.get("overlay_sizes"):
        profile.append("overlays-banking")
    if tokens & {"uart", "mqtt", "serial", "wifi", "esp", "esp8266", "esp32"}:
        profile.append("transport-io")
    if tokens & {"screen", "sprite", "sprites", "render", "display", "bitmap"}:
        profile.append("graphics-render")
    return sorted(set(profile)) or ["unknown"]


def recommend_references(target, hints, toolchain_hints, abi_hints, build_hints):
    recs = {}
    if target.get("target") == "next" or "next" in hints:
        recs["references/z80n-next.md"] = "Next/Z80N target or hints detected"
    if "compression" in hints:
        recs["references/asset-representation.md"] = "compression or codec hints detected"
    if "sdcc" in toolchain_hints or "z88dk" in toolchain_hints or abi_hints:
        recs["references/z88dk-sdcc-abi.md"] = "z88dk/SDCC toolchain or ABI hints detected"
    tools = build_hints.get("tools", {}) if isinstance(build_hints, dict) else {}
    if (
        any(tools.get(name) for name in ("fuse", "zesarux", "profile2map", "strop", "upeepz80", "rasm"))
        or "sdcc" in toolchain_hints
        or "rasm" in toolchain_hints
    ):
        recs["references/toolchain.md"] = "compiler flags or profiling/optimizer tools detected"
    if "bitint" in hints:
        recs["references/traps.md"] = "_BitInt(N) non-native width runtime bloat risk"
    return [{"ref": ref, "reason": recs[ref]} for ref in sorted(recs)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    git_branch = run(["git", "branch", "--show-current"], root)
    git_status = run(["git", "status", "--short", "--branch"], root)
    files, artifacts = inventory(root)
    sources, newest_source = detect_sources(root, files)
    dirs, tokens = _path_tokens(root, files)
    policy = load_policy(root)
    hints, hardware_hints, abi_hints, toolchain_hints = content_hints(files)
    target = detect_target(dirs, tokens, artifacts, hints, policy)
    profiles = detect_profile(tokens, artifacts, sources, hints)
    forced_profile = str(policy.get("data", {}).get("profile", "") or "").strip()
    if forced_profile and forced_profile != "auto":
        profiles = sorted(set(profiles + [forced_profile]))
    build_hints = detect_build_hints(root, files, policy)
    recommended = recommend_references(
        target, hints, toolchain_hints, abi_hints, build_hints
    )
    data = {
        "root": str(root),
        "branch": git_branch.get("out", "") if git_branch["ok"] else None,
        "git_status_ok": git_status["ok"],
        "git_status": git_status.get("out", ""),
        "git_error": git_status.get("err", "") if not git_status["ok"] else "",
        "policy": policy,
        "target": target,
        "policy_rejects": policy_rejects(policy),
        "sources": sources,
        "artifacts": artifacts,
        "freshness": freshness(root, artifacts, newest_source),
        "build_hints": build_hints,
        "profile_hints": profiles,
        "content_hints": sorted(hints),
        "hardware_hints": sorted(hardware_hints),
        "abi_hints": sorted(abi_hints),
        "toolchain_hints": sorted(toolchain_hints),
        "recommended_references": recommended,
        "guardrails": ["do not assume Spectrum hardware"]
        if target["target"] in {"unknown", "pure-z80"}
        else [],
        "process_traps": []
        if git_status["ok"]
        else [
            {
                "command": git_status["cmd"],
                "failure": git_status["err"],
                "workaround": "use narrower git commands or absolute git path",
            }
        ],
    }
    if args.json:
        print(json.dumps(data, indent=2))
        return
    print(f"root: {data['root']}")
    print(f"branch: {data['branch']}")
    print(
        f"policy: {data['policy']['status']} target={data['target']['target']} source={data['target']['source']}"
    )
    if data["policy"].get("warning"):
        print("policy warning: " + data["policy"]["warning"])
    if data["policy"].get("error"):
        print("policy error: " + data["policy"]["error"])
    if data["policy_rejects"]:
        print("policy rejects: " + ", ".join(data["policy_rejects"]))
    if data["guardrails"]:
        print("guardrails: " + ", ".join(data["guardrails"]))
    print("profiles: " + ", ".join(data["profile_hints"]))
    print(
        "freshness: "
        + data["freshness"]["status"]
        + " - "
        + data["freshness"].get("message", data["freshness"].get("reason", ""))
    )
    build = data["build_hints"]
    if build["policy_command"]:
        print("build command: " + build["policy_command"])
    if build["files"]:
        print("build files: " + ", ".join(build["files"]))
    available_tools = [k for k, v in build["tools"].items() if v]
    if available_tools:
        print("build tools on PATH: " + ", ".join(available_tools))
    if data["recommended_references"]:
        print("recommended references:")
        for item in data["recommended_references"]:
            print(f"  - {item['ref']}: {item['reason']}")
    print("sources: " + ", ".join(f"{k}={v}" for k, v in data["sources"].items() if v))
    for key, vals in data["artifacts"].items():
        if vals:
            print(f"{key}: {len(vals)}")
            for v in vals[:8]:
                print(f"  - {v}")
    if data["process_traps"]:
        print("process traps:")
        for t in data["process_traps"]:
            print(f"  - {t['failure']}")


if __name__ == "__main__":
    main()
