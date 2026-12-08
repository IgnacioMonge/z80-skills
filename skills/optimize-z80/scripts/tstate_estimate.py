#!/usr/bin/env python3
"""Approximate static Z80 T-state scan for asm/listing snippets.

This is not a profiler. It reports single-pass totals and flags repeated or
conditional instructions that require manual counts/direction. Contention and
data-dependent loops need manual review.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

SIMPLE = {
    "nop": 4,
    "jr": 12,
    "djnz": 13,
    "call": 17,
    "exx": 4,
    "ldi": 16,
    "ldd": 16,
    "cpi": 16,
    "cpd": 16,
    "outi": 16,
    "outd": 16,
    "ini": 16,
    "ind": 16,
    "rlca": 4,
    "rrca": 4,
    "rla": 4,
    "rra": 4,
    "di": 4,
    "ei": 4,
    "halt": 4,
    "rst": 11,
    "cpl": 4,
    "scf": 4,
    "ccf": 4,
    "daa": 4,
    "neg": 8,
    "reti": 14,
    "retn": 14,
    "rld": 18,
    "rrd": 18,
    "swapnib": 8,
    "mirror": 8,
    "pixelad": 8,
    "pixeldn": 8,
    "setae": 8,
    "ldix": 16,
    "lddx": 16,
    "ldws": 14,
}
REPEAT = {
    "ldir", "lddr", "cpir", "cpdr", "otir", "otdr", "inir", "indr",
    "ldirx", "lddrx", "ldpirx",
}
R8 = {"a", "b", "c", "d", "e", "h", "l"}
R16 = {"bc", "de", "hl", "sp"}
IDX = {"ix", "iy"}
IDX8 = {"ixh", "ixl", "iyh", "iyl"}
CONDITIONS = {"nz", "z", "nc", "c", "po", "pe", "p", "m"}
LABEL_RE = re.compile(r"^\s*([A-Za-z_.$@?][\w.$@?]*):\s*")
LISTING_PREFIX_RE = re.compile(
    r"^\s*(?:\d+\s+)?(?:[0-9]{4}|[0-9A-Fa-f]{4}\+?)\s+(?:[0-9A-Fa-f]{2}(?=\s|~|$)(?:\s+[0-9A-Fa-f]{2}(?=\s|~|$))*~?\s*|\s{2,})"
)
LISTING_STRICT_RE = re.compile(
    r"^\s*(?:(?:\d+\s+)?[0-9A-Fa-f]{4}\+?(?:\s+[0-9A-Fa-f]{2}(?=\s|~|$))+~?\s*|\d+\s+[0-9A-Fa-f]{4}\+?\s{2,})"
)
KNOWN_MNEMONICS = (
    set(SIMPLE)
    | REPEAT
    | {"ld", "jp", "push", "pop", "ret", "inc", "dec", "add", "adc", "sbc",
       "and", "or", "xor", "cp", "sub", "bit", "set", "res", "rl", "rr",
       "rlc", "rrc", "sla", "sra", "srl", "sll", "im", "mul", "nextreg",
       "ex", "in", "out"}
)
ANNOTATION_PAIR_RE = re.compile(r"(?<!\d)(\d+)\s*/\s*(\d+)\s*T(?:states?)?\b", re.I)
ANNOTATION_SINGLE_RE = re.compile(r"(?<!\d)(\d+)\s*T(?:states?)?\b", re.I)
ANNOTATION_NAMED_RE = re.compile(
    r"(?:(?:not[- ]?taken\s*[:=]?\s*(\d+)\s*T[^,;]*(?:\s*[,;]\s*|\s+).*?taken\s*[:=]?\s*(\d+)\s*T)|"
    r"(?:taken\s*[:=]?\s*(\d+)\s*T[^,;]*(?:\s*[,;]\s*|\s+).*?not[- ]?taken\s*[:=]?\s*(\d+)\s*T))",
    re.I,
)

# For conditional instructions, annotations use the conventional
# taken/not-taken order.  The static estimator deliberately keeps its
# historical single-pass value; this table is only for opt-in auditing.
CONDITIONAL_TIMINGS = {
    "jr": (12, 7), "djnz": (13, 8), "jp": (10, 10),
    "call": (17, 10), "ret": (11, 5),
}


def _split_colon_statements(text):
    parts = []
    buf = []
    quote = None
    escape = False
    for ch in text:
        if quote:
            buf.append(ch)
            if escape:
                escape = False
            elif ch == "\\" and quote == '"':
                escape = True
            elif ch == quote:
                quote = None
            continue
        if ch in {'"', "'"}:
            # AF' is a register suffix, not an opening string delimiter.
            if ch != "'" or not re.fullmatch(r"\s*ex\s+af\s*,\s*af", "".join(buf), re.I):
                quote = ch
            buf.append(ch)
            continue
        if ch == ":":
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    parts.append("".join(buf))
    return parts


def _strip_listing_prefix(line, is_listing=False):
    if is_listing:
        return LISTING_PREFIX_RE.sub("", line, count=1)
    # Match digit-led address + hex opcode bytes (or line# + 4-hex addr) safely
    # so letter-led labels like "fade ld a,1" are never stripped.
    m = re.match(r"^\s*\d[\w]*\s+(?:[0-9A-Fa-f]{2}(?=\s)\s+)+", line)
    if m and not re.match(r"^\s*[A-Za-z_.$@?]", line.lstrip()):
        return line[m.end():]
    m2 = LISTING_STRICT_RE.match(line)
    if m2 and re.match(r"^\s*\d", line):
        return line[m2.end():]
    return line


def clean_many(line, is_listing=False):
    """Parse one source/listing line into zero or more (op, args) pairs."""
    line = line.split(";", 1)[0]
    line = _strip_listing_prefix(line, is_listing=is_listing).strip()
    if not line:
        return []
    m = LABEL_RE.match(line)
    if m and m.group(1).lower() not in KNOWN_MNEMONICS:
        line = line[m.end():].strip()
    if not line:
        return []
    out = []
    for chunk in _split_colon_statements(line):
        stmt = chunk.strip().lower()
        if not stmt:
            continue
        parts = re.split(r"\s+", stmt, maxsplit=1)
        out.append((parts[0], parts[1] if len(parts) > 1 else ""))
    return out


def clean(line, is_listing=False):
    parsed = clean_many(line, is_listing=is_listing)
    return parsed[0] if parsed else None


def split_args(args):
    parts = [p.strip().lower() for p in args.split(",")]
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], ",".join(parts[1:]).strip()


def is_idx_mem(x):
    return bool(re.search(r"\(\s*(?:ix|iy)(?:\s*[+-][^()]+)?\s*\)", x))


def is_hl_mem(x):
    return bool(re.search(r"\(\s*hl\s*\)", x))


def is_mem(x):
    s = x.strip()
    return s.startswith("(") and s.endswith(")")

def estimate_ld(dst, src):
    if not dst or not src:
        return None
    all_regs = R8 | R16 | IDX | IDX8 | {"i", "r", "af", "af'"}
    if dst in IDX8 or src in IDX8:
        # One prefix selects one index pair and replaces both H and L.
        index = dst[:2] if dst in IDX8 else src[:2]
        registers = (R8 - {"h", "l"}) | {index + "h", index + "l"}
        if dst in registers and src in registers:
            return 8
        if (dst in IDX8 and src and not is_mem(src) and "," not in src
                and src not in all_regs):
            return 11  # Immediate expression; range/encoding belongs to assembler.
        return None
    if (dst == "a" and src in {"i", "r"}) or (src == "a" and dst in {"i", "r"}):
        return 9
    if dst == "(hl)" or src == "(hl)":
        other = src if dst == "(hl)" else dst
        if other in R8:
            return 7
        if dst == "(hl)" and not is_mem(other) and other not in all_regs:
            return 10
        return None
    if is_idx_mem(dst) or is_idx_mem(src):
        if is_idx_mem(dst) and is_idx_mem(src):
            return None
        other = src if is_idx_mem(dst) else dst
        if other in R8:
            return 19
        if is_idx_mem(dst) and not is_mem(other) and other not in all_regs:
            return 19
        return None
    if (dst == "a" and src in {"(bc)", "(de)"}) or (src == "a" and dst in {"(bc)", "(de)"}):
        return 7
    if (dst == "a" and is_mem(src)) or (src == "a" and is_mem(dst)):
        return 13
    if dst == "sp" and src == "hl":
        return 6
    if dst == "sp" and src in IDX:
        return 10
    if dst in R16:
        if is_mem(src) and src not in {"(bc)", "(de)", "(sp)"}:
            return 16 if dst == "hl" else 20
        if not is_mem(src) and src not in all_regs:
            return 10
        return None
    if src in R16:
        if is_mem(dst) and dst not in {"(bc)", "(de)", "(sp)"}:
            return 16 if src == "hl" else 20
        return None
    if dst in IDX:
        if is_mem(src) and src not in {"(bc)", "(de)", "(sp)"}:
            return 20
        if not is_mem(src) and src not in all_regs:
            return 14
        return None
    if src in IDX:
        if is_mem(dst) and dst not in {"(bc)", "(de)", "(sp)"}:
            return 20
        return None
    if dst in R8 and src in R8:
        return 4
    if dst in R8 and not is_mem(src) and src not in all_regs:
        return 7
    return None

def estimate(op, args):
    args = re.sub(r"\s*([(),])\s*", r"\1", args.lower()).strip()
    dst, src = split_args(args)
    if op == "ld":
        return estimate_ld(dst, src)
    if dst in IDX8 or src in IDX8:
        if op in {"inc", "dec"} and dst in IDX8 and not src:
            return 8
        if op in {"add", "adc", "sbc", "and", "or", "xor", "cp", "sub"}:
            if (dst == "a" and src in IDX8) or (dst in IDX8 and not src):
                return 8
        return None
    if op == "jr":
        if src:
            return 12 if dst in {"z", "nz", "c", "nc"} else None
        return 12 if dst and not is_mem(dst) else None
    if op == "jp":
        if src:
            return 10 if dst in CONDITIONS else None
        if dst == "(hl)":
            return 4
        if dst in {"(ix)", "(iy)"}:
            return 8
        return 10 if dst and not is_mem(dst) else None
    if op == "call":
        if src:
            return 17 if dst in CONDITIONS else None
        return 17 if dst and not is_mem(dst) else None
    if op in REPEAT:
        return 16
    if op in {"push", "pop"}:
        if src or not dst:
            return None
        if dst in IDX:
            return 15 if op == "push" else 14
        if dst in {"bc", "de", "hl", "af"}:
            return 11 if op == "push" else 10
        if op == "push" and not is_mem(dst) and dst not in R8 | {"sp", "i", "r"}:
            return 23
        return None
    if op == "ret":
        if src:
            return None
        if not dst:
            return 10
        return 11 if dst in CONDITIONS else None
    if op in SIMPLE:
        return SIMPLE[op]
    if op in {"inc", "dec"}:
        if src or not dst:
            return None
        if dst in R8:
            return 4
        if dst in R16 or dst in IDX:
            return 6 if dst in R16 else 10
        if is_hl_mem(dst):
            return 11
        if is_idx_mem(dst):
            return 23
        return None
    if op in {"add", "adc", "sbc"}:
        all_regs = R8 | R16 | IDX | IDX8 | {"i", "r", "af", "af'"}
        if src:
            if op == "add" and dst in {"hl", "de", "bc"} and src == "a":
                return 8
            if op == "add" and dst == "hl" and src in R16:
                return 11
            if op in {"adc", "sbc"} and dst == "hl" and src in R16:
                return 15
            if op == "add" and dst in IDX and src in {"bc", "de", dst, "sp"}:
                return 15
            if op == "add" and dst in {"hl", "de", "bc"} and not is_mem(src) and src not in all_regs:
                return 16
            if dst != "a":
                return None
            operand = src
        else:
            if not dst:
                return None
            operand = dst
        if operand in R8:
            return 4
        if is_hl_mem(operand):
            return 7
        if is_idx_mem(operand):
            return 19
        if not is_mem(operand) and operand not in all_regs:
            return 7
        return None
    if op in {"and", "or", "xor", "cp", "sub"}:
        operand = src or dst
        if is_hl_mem(operand):
            return 7
        if is_idx_mem(operand):
            return 19
        return 4 if operand in R8 else 7
    if op == "bit":
        if is_hl_mem(args):
            return 12
        if is_idx_mem(args):
            return 20
        return 8
    if op == "sll" and not re.fullmatch(
        r"(?:[abcdehl]|\(hl\)|\((?:ix|iy)(?:\s*[+-]\s*[^(),]+)?\)(?:\s*,\s*[abcdehl])?)",
        args.strip().lower(),
    ):
        return None
    if op in {"set", "res", "rl", "rr", "rlc", "rrc", "sla", "sra", "srl", "sll"}:
        if is_hl_mem(args):
            return 15
        if is_idx_mem(args):
            return 23
        return 8
    if op == "im":
        return 8 if dst in {"0", "1", "2"} and not src else None
    if op == "mul":
        return 8 if (dst == "d" and src == "e") or (dst == "de" and not src) else None
    if op == "nextreg":
        if not dst or not src:
            return None
        return 17 if src == "a" else 20
    if op == "ex":
        if args.strip().lower() in {"de,hl", "af,af'"}:
            return 4
        if "(sp)" in args:
            return 23 if any(x in args for x in ("ix", "iy")) else 19
        return 4
    if op in {"in", "out"}:
        return 12 if "(c)" in args.lower() else 11
    return None


def annotation_status(op, args, comment):
    """Return (status, detail) for an inline T-state annotation."""
    named = ANNOTATION_NAMED_RE.search(comment)
    pair = ANNOTATION_PAIR_RE.search(comment) if not named else None
    single = ANNOTATION_SINGLE_RE.search(comment) if not pair else None
    named_branches = (
        re.search(r"\btaken\b", comment, re.I)
        and re.search(r"\bnot[- ]?taken\b", comment, re.I)
    )
    if named_branches and not named and not pair:
        return "unknown", "named annotation is not computable"
    if named:
        # Named forms are accepted in either order but normalized to the
        # canonical taken/not-taken tuple.
        if named.group(1):
            actual = (int(named.group(2)), int(named.group(1)))
        else:
            actual = (int(named.group(3)), int(named.group(4)))
        pair = actual
    if not pair and not single:
        if re.search(
            r"(?:\d+\s*(?:t[- ]?states?|cycles?)\b|"
            r"\b(?:t[- ]?states?|cycles?|taken|not[- ]?taken)\b\s*[:=]|"
            r"\b(?:taken|not[- ]?taken)\s+\d)",
            comment,
            re.I,
        ):
            return "unknown", "annotation is not computable"
        return None, "no recognizable T-state annotation"
    is_conditional = (
        op == "djnz"
        or (op == "ret" and args.strip().lower() in CONDITIONS)
        or (op in {"jr", "jp", "call"} and "," in args and split_args(args)[0] in CONDITIONS)
    )
    if op in REPEAT:
        expected = (21, 16)
        label_kind = "repeat/final"
    elif is_conditional:
        expected = CONDITIONAL_TIMINGS.get(op)
        label_kind = "taken/not-taken"
    else:
        expected = None
        label_kind = ""
    if expected is None:
        actual = ((int(pair.group(1)), int(pair.group(2))) if hasattr(pair, "group") else pair) if pair else int(single.group(1))
        estimate_value = estimate(op, args)
        if estimate_value is None:
            return "unknown", "opcode has no timing model"
        if isinstance(actual, tuple):
            status = "match" if actual == (estimate_value, estimate_value) else "mismatch"
            return status, "expected fixed %dT" % estimate_value
        return ("match" if actual == estimate_value else "mismatch"), "expected %dT" % estimate_value
    if pair:
        actual = ((int(pair.group(1)), int(pair.group(2))) if hasattr(pair, "group") else pair)
        return ("match" if actual == expected else "mismatch"), f"expected {expected[0]}/{expected[1]}T ({label_kind})"
    actual = int(single.group(1))
    if expected[0] == expected[1] and actual == expected[0]:
        return "match", "expected %dT on either branch" % actual
    return ("partial" if actual in expected else "mismatch"), f"expected {expected[0]}/{expected[1]}T ({label_kind})"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--top-window", type=int, default=12)
    ap.add_argument("--audit-annotations", action="store_true",
                    help="validate inline ; N T or ; N/M T annotations")
    args = ap.parse_args()
    path = Path(args.file)
    is_listing = path.suffix.lower() in {".lst", ".lis"}
    rows = []
    manual_markers = []
    total = 0
    unknown = 0
    audit = []
    for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
        parsed_list = clean_many(line, is_listing=is_listing)
        if not parsed_list:
            continue
        comment = line.split(";", 1)[1] if ";" in line else ""
        for idx, (op, rest) in enumerate(parsed_list):
            if args.audit_annotations and comment and len(parsed_list) == 1:
                status, detail = annotation_status(op, rest, comment)
                if status:
                    audit.append((n, status, line.strip(), detail))
            branch_head, _ = split_args(rest)
            t = estimate(op, rest)
            if op in REPEAT:
                manual_markers.append((n, f"{line.strip()} ; total=21*(iterations-1)+16"))
            elif op == "djnz" or (
                op == "ret" and branch_head in CONDITIONS
            ) or (
                op in {"jr", "jp", "call"} and "," in rest and branch_head in CONDITIONS
            ):
                manual_markers.append((n, f"{line.strip()} ; direction/count required"))
            if t is None:
                unknown += 1
                continue
            rows.append((n, t, line.strip()))
            total += t
    print(f"file: {path}")
    print(f"estimated_static_tstates_single_pass: {total}")
    print(f"estimated_instructions: {len(rows)} unknown_ops: {unknown}")
    if unknown:
        print("warning: total excludes unknown opcodes")
    if manual_markers:
        print("manual_timing_markers:")
        for n, src in manual_markers[:20]:
            print(f"  line {n}: {src}")
    audit_failures = 0
    if args.audit_annotations:
        print("annotation_audit:")
        for n, status, src, detail in audit:
            print(f"  line {n}: {status}: {src} ({detail})")
            if status in {"mismatch", "unknown"}:
                audit_failures += 1
        if not audit:
            print("  none")
    if rows:
        w = max(1, args.top_window)
        windows = []
        for i in range(0, max(1, len(rows) - w + 1)):
            s = sum(r[1] for r in rows[i:i+w])
            windows.append((s, rows[i][0], rows[min(i+w-1, len(rows)-1)][0]))
        for s, a, b in sorted(windows, reverse=True)[:10]:
            print(f"hot_window {s:5d}T lines {a}-{b}")
    print("note: single-pass estimate only; multiply marked loops manually and account for contention, branch direction, and windows crossing labels")
    if audit_failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
