"""Time 293 NetChess streams and verify the 69-byte reader on 240 unique images."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from z80 import Z80Machine
from asm import assemble, check


READERS = {
    "About": ("overlay/about/entry_about.asm", "about", 107),
    "Bundle": ("next/overlay_loader_next.asm", "next", 112),
    "3D": ("next/board3d_bank.asm", "b3", 69),
}


def reader(root, work, name, marker=None):
    path, prefix, size = READERS[name]
    source = (root / "asm" / path).read_text(encoding="utf-8")
    start = source.index(f"{prefix}_dzx0_standard:")
    last = f"jr {prefix}_dzx0_elias_loop"
    end = source.index(last, start) + len(last)
    body = source[start:end]
    if marker:
        # Model only the decoder change. Keep the project's room and carry checks.
        patch = Path(__file__).resolve().parents[1] / "z80/compact.inc"
        body, count = re.subn(
            r"(?m)^    xor a\s+sub c\s+ret z[^\n]*$",
            f"    define TRAMAZX_END {marker}\n" + patch.read_text(),
            body,
        )
        assert count == 1
        size += 2 if marker == 255 else 4
    (work / "reader.asm").write_text(
        "    org #8000\nabout_output_left equ #7800\n" + body + "\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["sjasmplus", "--raw=reader.bin", "reader.asm"], cwd=work, check=True
    )
    code = (work / "reader.bin").read_bytes()
    assert len(code) == size, (name, len(code))
    return code


def decode_tstates(code, packed, raw, gap):
    cpu = Z80Machine()
    cpu.pc, cpu.sp = 0x8000, 0xFFFE
    cpu.set_memory_block(cpu.pc, code)
    cpu.set_memory_block(cpu.sp, b"\0\0")
    cpu.set_breakpoint(0)
    dest, src = 0x4000, 0x1000
    if gap is not None:
        dest = 0x6616
        src = dest + len(raw) + gap - len(packed)
        cpu.set_memory_block(0x7800, len(raw).to_bytes(2, "little"))
    cpu.de, cpu.hl = dest, src
    cpu.set_memory_block(src, packed)
    cpu.ticks_to_stop = budget = 10_000_000
    while cpu.pc and cpu.ticks_to_stop:
        cpu.run()
    assert cpu.pc == cpu.sp == 0 and not cpu.f & 1
    assert cpu.hl == src + len(packed) and cpu.de == dest + len(raw)
    assert bytes(cpu.memory[dest : cpu.de]) == raw
    return budget - cpu.ticks_to_stop


def word(buf, at):
    return int.from_bytes(buf[at : at + 2], "little")


def layout_size(prefix, sizes):
    # First-fit decreasing, starting in the remaining space after the coordinates.
    pages = [prefix % 8192]
    for size in sorted(sizes, reverse=True):
        assert 0 < size <= 8192
        for i, used in enumerate(pages):
            if used + size <= 8192:
                pages[i] += size
                break
        else:
            pages.append(size)
    return (prefix // 8192 + len(pages) - 1) * 8192 + pages[-1]


def pack_compact(compressor, source, marker, *flags):
    output = source.with_suffix(".tzc")
    msg = subprocess.check_output(
        [compressor, "-f", "--compact", str(marker), *flags, source, output], text=True
    )
    return output.read_bytes(), int(re.search(r"\(delta (\d+)\)", msg)[1])


def check_pieces(
    work, compressor, rows, prefix, marker, trainer, limit, profile, seed=None
):
    sources = [work / f"new_3D_{row['index']}.bin" for row in rows]
    path = work / f"{profile}.dict"
    code = assemble("tramazx_compact", work, marker, short=True)
    flags = [] if trainer == "--train" else ["--compact", str(marker), "--short"]
    if seed:
        flags.extend(["--dict", f"{seed}.dict"])
    # Relative sample names keep the Windows command line below its size limit.
    subprocess.run(
        [
            compressor.resolve(),
            "-f",
            *flags,
            trainer,
            str(limit),
            path.name,
            *(p.name for p in sources),
        ],
        cwd=work,
        check=True,
    )
    dictionary = path.read_bytes()
    assert 0 < len(dictionary) <= limit and len(code) == 69
    sizes = []
    ticks = 0
    for row, source in zip(rows, sources):
        raw = source.read_bytes()
        assert len(raw) <= 1024
        packed, delta = pack_compact(
            compressor, source, marker, "--short", "--dict", path
        )
        cycles = check(code, raw, packed, delta, dictionary)
        row[f"piece_bytes_{profile}"] = len(packed)
        row[f"piece_tstates_{profile}"] = cycles
        row[f"piece_delta_{profile}"] = delta
        ticks += cycles
        sizes.append(len(packed))
    # The kernel stores the dictionary separately from the four asset banks.
    total = layout_size(prefix, sizes)
    assert len(sizes) == 240 and total <= 4 * 16384
    print(
        "3D Compact",
        marker,
        profile,
        "dictionary",
        len(dictionary),
        "streams",
        sum(sizes),
        "including pages and prefix",
        total,
        "T-states",
        ticks,
        "peak",
        max(row[f"piece_tstates_{profile}"] for row in rows),
        "max delta",
        max(row[f"piece_delta_{profile}"] for row in rows),
        flush=True,
    )
    return len(dictionary), sum(sizes), total


def check_layouts(root, assets, codec, compare):
    dat = (root / "build/SHATRANJ.DAT").read_bytes()[assets.ABOUT_PAYLOAD_OFFSET :]
    board = (root / "assets/spectrum/about_board.bin").read_bytes()
    assert len(assets.ABOUT_CHUNK_BYTES) == 13
    at = assets.ABOUT_DIRECTORY_BYTES
    chunks = []
    for i in range(13):
        size = word(dat, 2 * i)
        chunks.append(dat[at : at + size])
        at += size
    assert assets.unpack_about_payload(dat[:at]) == board
    packed, _ = compare("About", chunks, assets.ABOUT_ZX0_DELTA_LIMIT)
    directory = b"".join(len(s).to_bytes(2, "little") for s in packed)
    assert assets.unpack_about_payload(directory + b"".join(packed)) == board

    nex = (root / "release/Next/SHATRANJ.nex").read_bytes()
    (start,) = (
        i
        for i in range(512, len(nex), 16384)
        if nex[i : i + 8] == b"NXZ0" + bytes([1, 13, 40, 16])
    )
    bundle = nex[start : start + 65536]
    raw, base = codec.unpack_pages(bundle)
    pages = []
    for i in range(40):
        at = word(bundle, 8 + 2 * i)
        _, end = codec.decompress_classic_zx0(bundle, at)
        pages.append(bundle[at:end])
    packed, compact = compare("Bundle", pages)
    header = 8 + 2 * len(pages)
    assert max(codec._plan_banks(compact, header)) < 4
    print("Compact Bundle free bytes", 65536 - header - sum(compact))
    sizes = list(map(len, packed))
    banks = codec._plan_banks(sizes, header)
    assert set(banks) == {0, 1, 2, 3}
    rebuilt = bytearray(65536)
    rebuilt[:header] = bundle[:header]
    cursors = [header, 16384, 32768, 49152]
    for i in sorted(range(len(packed)), key=lambda i: -sizes[i]):
        bank = banks[i]
        at = cursors[bank]
        rebuilt[8 + 2 * i : 10 + 2 * i] = at.to_bytes(2, "little")
        rebuilt[at : at + sizes[i]] = packed[i]
        cursors[bank] += sizes[i]
        assert cursors[bank] <= (bank + 1) * 16384
    assert codec.unpack_pages(rebuilt) == (raw, base)
    print("Bundle free bytes", 65536 - header - sum(sizes))

    folder = root / "build/nex/board3d/assets"
    layout = json.loads((folder / "next_3d_layout.json").read_text())
    frames = (folder / "next_3d_frames.bin").read_bytes()
    prefix = layout["sections"]["frames"]["offset"]
    placed = raw[-16384:] + nex[start + 65536 : start + 131072]
    assert placed[prefix : prefix + len(frames)] == frames
    unique = {d["offset"]: d["packed_bytes"] for d in layout["frames"]}
    assert len(unique) == 240
    assert layout_size(prefix, unique.values()) == layout["total_bytes"]
    packed, compact = compare(
        "3D", [frames[i : i + n] for i, n in sorted(unique.items())]
    )
    total = layout_size(prefix, map(len, packed))
    small = layout_size(prefix, compact)
    print("3D bytes including pages and prefix", layout["total_bytes"], total, small)
    assert max(total, small) <= layout["budget_bytes"]
    return prefix


def report(name, rows):
    def total(column):
        return sum(row[column] for row in rows)

    changes = [row["difference_bytes"] for row in rows]
    wins = [i for i, change in enumerate(changes) if change < 0]
    print(
        name,
        len(rows),
        "ZX0",
        total("zx0_bytes"),
        "TramaZX",
        total("tramazx_bytes"),
        "difference",
        sum(changes),
        "wins/ties/losses",
        len(wins),
        changes.count(0),
        sum(change > 0 for change in changes),
        "max delta",
        max(row["delta"] for row in rows),
        "decode T-states",
        total("zx0_tstates"),
        "->",
        total("tramazx_tstates"),
        flush=True,
    )
    if name != "Total" and wins:
        print(name, "zero-based wins", wins)
    changes = [r["compact_bytes"] - r["zx0_bytes"] for r in rows]
    print(
        name,
        "Compact",
        total("compact_bytes"),
        "difference",
        sum(changes),
        "wins/ties/losses",
        sum(x < 0 for x in changes),
        changes.count(0),
        sum(x > 0 for x in changes),
        "max delta",
        max(r["compact_delta"] for r in rows),
        "decode T-states",
        total("compact_tstates"),
        flush=True,
    )


def main(root, compressor, reference, csv_path):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root / "tools"))
    import gen_assets as assets
    import next_bundle_codec as codec

    rows = []

    def compare(name, streams, gap=None):
        code = reader(root, work, name)
        marker = 16 if name == "Bundle" else 2
        compact_code = reader(root, work, name, marker)
        packed = []
        first = len(rows)
        for i, stream in enumerate(streams):
            data, consumed = codec.decompress_classic_zx0(stream)
            assert consumed == len(stream), (name, i)
            # NetChess runs -f, reads delta and checks the full classic v1 round-trip.
            old, old_delta = stream, None
            if reference:
                old, old_delta = assets.compress_zx0(data, reference, work, "reference")
                assert old == stream, (name, i, "different reference stream")
            new, delta = assets.compress_zx0(data, compressor, work, f"new_{name}_{i}")
            source = work / f"new_{name}_{i}.bin"
            compact, compact_delta = pack_compact(compressor, source, marker)
            assert len(new) <= len(old), (name, i, len(new), len(old))
            if gap is not None:
                assert max(old_delta or 0, delta, compact_delta) <= gap
                assert max(len(old), len(compact)) <= len(data), (name, i)
            rows.append(
                dict(
                    group=name,
                    index=i,
                    input_bytes=len(data),
                    zx0_bytes=len(old),
                    tramazx_bytes=len(new),
                    difference_bytes=len(new) - len(old),
                    delta=delta,
                    zx0_delta=old_delta,
                    zx0_tstates=decode_tstates(code, old, data, gap),
                    tramazx_tstates=decode_tstates(code, new, data, gap),
                    compact_end=marker,
                    compact_bytes=len(compact),
                    compact_delta=compact_delta,
                    compact_tstates=decode_tstates(compact_code, compact, data, gap),
                    input_sha256=hashlib.sha256(data).hexdigest(),
                )
            )
            packed.append(new)
        report(name, rows[first:])
        return packed, [r["compact_bytes"] for r in rows[first:]]

    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        prefix = check_layouts(root, assets, codec, compare)
        pieces = [r for r in rows if r["group"] == "3D"]

        def pieces_cost(marker, trainer, limit, profile, seed=None):
            return check_pieces(
                work, compressor, pieces, prefix, marker, trainer, limit, profile, seed
            )

        fast = pieces_cost(17, "--train", 1000, "with_dict")
        for limit in (1000, 768):
            best = pieces_cost(17, "--train-best", limit, f"best_{limit}")
            assert sum(best[:2]) < sum(fast[:2]), (fast, best)
        other = sum(r["compact_bytes"] for r in rows if r["group"] != "3D")
        # Each sequence starts from scratch and reuses the previous dictionary.
        for old, sequences in (
            (768, [(576, 568, 560, 556)]),
            (1000, [(696,), (704, 688, 680, 672, 668), (768,)]),
        ):
            best = pieces_cost(14, "--train-best", old, f"best_14_{old}")
            for limits in sequences:
                seed = None
                for i, new in enumerate(limits):
                    profile = f"max_14_{new}"
                    if i:
                        profile += f"_from{limits[i - 1]}"
                    refined = pieces_cost(14, "--train-max", new, profile, seed)
                    assert refined[0] < best[0] and refined[1] <= best[1], (
                        best,
                        refined,
                    )
                    assert refined[2] <= best[2], (best, refined)
                    print(
                        "293 streams plus one dictionary",
                        other + sum(best[:2]),
                        "->",
                        other + sum(refined[:2]),
                        flush=True,
                    )
                    seed = profile
    assert len(rows) == 293
    report("Total", rows)
    with csv_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(pieces[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable benchmark assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--compressor", type=Path, required=True)
    parser.add_argument(
        "--reference", type=Path, help="also regenerate embedded ZX0 streams"
    )
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args()
    main(args.root.resolve(), args.compressor, args.reference, args.csv)
