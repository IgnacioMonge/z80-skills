"""Assemble the forward decoders and run them at the compressor's reported delta."""

import argparse
import os
from pathlib import Path
from random import Random
import re
import shutil
import subprocess
import tempfile

from z80 import Z80Machine


ASM = Path(__file__).resolve().parents[1] / "z80"
ORG, DEST, STACK, STOP = 0x1000, 0x2000, 0xFE00, 0x1100
NOISE = Random(128).randbytes(32640)
SAMPLES = (
    b"X",
    bytes(range(256)),
    b"A" * 512,
    b"ababcabcabc!bcabcabc",
    bytes(range(256)) * 3,
    b"ZX" * 256 + bytes(range(256)),
    bytes(range(256)) + b"!" * 1800 + bytes(range(256)),
    NOISE[:32512] + NOISE[:128],
    NOISE + NOISE[:128],
    NOISE + b"!" + NOISE[:128],
)


def assemble(name, temp, marker=None, short=False):
    binary = temp / "decoder.bin"
    setup = f"    define TRAMAZX_END {marker}\n" if marker else ""
    if short:
        setup += "    define TRAMAZX_SHORT\n"
    source = "dzx0_classic" if marker else name
    subprocess.run(
        ["sjasmplus", "--nologo", "--msg=war", f"--raw={binary}", "-"],
        cwd=ASM,
        input=f'{setup}    org {ORG}\n    include "{source}.asm"\n    assert {name} == {ORG}\n',
        text=True,
        check=True,
    )
    return binary.read_bytes()


def check(code, raw, packed, delta, dictionary=b"", *, compact=False):
    cpu = Z80Machine()
    end = DEST + len(raw)
    cpu.pc, cpu.sp = ORG, STACK
    cpu.ix, cpu.iy = 0x1234, 0x5678
    cpu.hl, cpu.de = end + delta - len(packed), DEST
    assert cpu.hl >= DEST
    cpu.memory[:] = b"\xa5" * 65536
    cpu.set_memory_block(ORG, code)
    if dictionary:
        cpu.set_memory_block(DEST - len(dictionary), dictionary)
    cpu.set_memory_block(cpu.hl, packed)
    cpu.set_memory_block(STACK, STOP.to_bytes(2, "little"))
    expected = bytearray(cpu.memory)
    expected[DEST:end] = raw
    cpu.set_breakpoint(STOP)
    cpu.ticks_to_stop = budget = 10_000_000
    for _ in range(30):
        cpu.run()
        if cpu.pc == STOP:
            break
    assert (cpu.pc, cpu.sp, cpu.hl, cpu.de) == (STOP, STACK + 2, end + delta, end)
    assert (cpu.ix, cpu.iy) == (0x1234, 0x5678)
    if compact:
        assert not cpu.f & 1
    # Only the two scratch words below the return address may also change.
    expected[STACK - 4 : STACK] = cpu.memory[STACK - 4 : STACK]
    assert cpu.memory == expected
    return budget - cpu.ticks_to_stop


def hard_link(path, link):
    try:
        os.link(path, link)
    except OSError:  # FAT has no hard links. Repeat the check with the same path.
        return path
    return link


def check_dictionary(exe, temp):
    a, b, d = (temp / name for name in ("a", "b", "dict"))
    a.write_bytes(NOISE[:1024])
    b.write_bytes(NOISE[16:1040])
    subprocess.run([exe, "--train", "1000", d, a, b], check=True)
    dictionary = d.read_bytes()
    assert 0 < len(dictionary) <= 1000
    subprocess.run([exe, "-f", "--train", "1000", d, b, a], check=True)
    assert d.read_bytes() == dictionary
    packed = temp / "out"
    for name, flags, marker, short in (
        ("dzx0_classic", [], None, False),
        ("dzx0_v2", ["--v2"], None, False),
        ("tramazx_compact", ["--compact", "2"], "2&255", False),
        # An expression must reach every use of the marker as a single value.
        ("tramazx_compact", ["--compact", "17", "--short"], "16|1", True),
    ):
        code = assemble(name, temp, marker, short)
        if short:
            assert len(code) == 69
        for raw in (
            dictionary[:200],
            dictionary[-200:],
            NOISE[4096:4300],
            b"x" * 255,
            b"X" + dictionary[-10:] + b"X" + dictionary[-10:],
        ):
            a.write_bytes(raw)
            msg = subprocess.check_output(
                [exe, "-f", *flags, "--dict", d, a, packed], text=True
            )
            delta = int(re.search(r"\(delta (\d+)\)", msg)[1])
            if raw == dictionary[:200]:
                assert (
                    packed.stat().st_size < 16
                )  # A real match before the output buffer.
            check(
                code,
                raw,
                packed.read_bytes(),
                delta,
                dictionary,
                compact=marker is not None,
            )
    a_link, d_link = hard_link(a, temp / "a_link"), hard_link(d, temp / "d_link")
    for bad in (
        ["-f", "--dict", d, a, d],
        ["-f", "--dict", d, a, d_link],
        ["-f", "--train", "1000", a, a, b],
        ["-f", "--train", "1000", a_link, a, b],
        ["--train", "1000", d, a, b],
        ["--train", "1000", "-f", d, a, b],
        ["--train", "0", packed, a, b],
        ["--dict", d, a, packed],
    ):
        assert subprocess.run([exe, *bad], capture_output=True, cwd=temp).returncode
        assert d.read_bytes() == dictionary and a.read_bytes() == raw
    # A leftover file named like an option must not be read in its place.
    (temp / "-f").write_bytes(raw)
    for bad in (["--train", "1000", "new", a, b, "-f"], ["--dict", "-f", a, "new"]):
        assert subprocess.run([exe, *bad], capture_output=True, cwd=temp).returncode
        assert not (temp / "new").exists()
    (temp / "-f").unlink()
    print(
        "Dictionary training, boundary matches, overlap and 69-byte short reader passed"
    )


def training_costs(exe, temp, files, marker, limit):
    d, out = temp / "trained", temp / "tile.tzc"
    flags = ["--compact", str(marker), "--short"]
    code = assemble("tramazx_compact", temp, marker, short=True)
    assert len(code) == 69
    costs = []
    for mode in (["--train"], [*flags, "--train-best"], [*flags, "--train-max"]):
        train = [exe, "-f", *mode, str(limit), d]
        report = subprocess.check_output([*train, *files], text=True)
        dictionary = d.read_bytes()
        assert 4 <= len(dictionary) <= limit
        subprocess.run([*train, *reversed(files)], check=True)
        assert dictionary == d.read_bytes()
        total = len(dictionary)
        for path in files:
            msg = subprocess.check_output(
                [exe, "-f", *flags, "--dict", d, path, out], text=True
            )
            stream = out.read_bytes()
            check(
                code,
                path.read_bytes(),
                stream,
                int(re.search(r"\(delta (\d+)\)", msg)[1]),
                dictionary,
                compact=True,
            )
            total += len(stream)
        if "--train" not in mode:
            assert (
                f"Packed samples: {total - len(dictionary)} bytes ({total} with dictionary)"
                in report
            )
        costs.append(total)
    print("Dictionary cost including prefix", costs)
    return costs


def check_training(exe, temp):
    # Small independent tiles share runs and noisy details at different offsets.
    files = [temp / f"tile{i}" for i in range(8)]
    for i, path in enumerate(files):
        path.write_bytes(
            bytes([i]) + NOISE[i : i + 48] + bytes(20) + NOISE[96 + i : 144 + i]
        )
    costs = training_costs(exe, temp, files, 17, 64)
    assert costs[2] <= costs[1] < costs[0], costs
    # The only common non-flat word has four bytes. Keep the fast candidate.
    d = temp / "trained"
    flags = ["--compact", "17", "--short"]
    a, b = files[:2]
    b.write_bytes(b"b1234")
    for mode in ("--train-best", "--train-max"):
        a.write_bytes(b"a1234")
        for opts in ([], ["--v2"], ["--compact", "2"]):
            subprocess.run([exe, "-f", *opts, mode, "4", d, a, b], check=True)
            assert d.read_bytes() == b"1234"
        a.write_bytes(b"x" * 300 + b"1234")
        for bad in (
            [*flags, mode, "4", d, a, b],
            ["--short", mode, "4", d, a, b],
            [mode, "4", a, a, b],
            [mode, "4", d, a],
            [mode, "3", d, a, b],
        ):
            assert subprocess.run([exe, "-f", *bad], capture_output=True).returncode
            assert d.read_bytes() == b"1234" and a.read_bytes() == b"x" * 300 + b"1234"
        a.write_bytes(bytes(65535))
        full = [exe, "-f", mode, "4", d, a, b]
        assert subprocess.run(full, capture_output=True).returncode
        assert d.read_bytes() == b"1234"


def check_refinement(exe, temp):
    # Short shared runs with different neighbours exercise the edit search.
    files = [temp / f"sprite{i}" for i in range(24)]
    for i, path in enumerate(files):
        rng = Random(400 + i)
        runs = rng.choices(range(0, 96, 8), k=20)
        path.write_bytes(
            bytes([i])
            + b"".join(bytes(rng.randrange(6)) + NOISE[j : j + 8] for j in runs)
        )
    # Smaller sets train on a single thread.
    assert sum(path.stat().st_size for path in files) >= 4096
    costs = training_costs(exe, temp, files, 14, 96)
    assert costs[2] < costs[1] <= costs[0], costs

    seed, out = temp / "trained", temp / "reduced"
    original = seed.read_bytes()
    link = hard_link(seed, temp / "seed_link")
    flags = [exe, "-f", "--compact", "14", "--short", "--dict"]
    train = [*flags, seed, "--train-max", "92"]

    def packed_size(dictionary):
        out.write_bytes(dictionary)
        total = out.stat().st_size
        for path in files:
            subprocess.check_output([*flags, out, path])
            total += path.with_suffix(".tzc").stat().st_size
        return total

    bound = min(packed_size(original[4:]), packed_size(original[:48] + original[52:]))
    subprocess.check_output([*train, out, *files])
    reduced = out.read_bytes()
    assert 0 < len(reduced) <= 92 and packed_size(reduced) <= bound
    subprocess.check_output([*train, out, *reversed(files)])
    assert out.read_bytes() == reduced
    for bad in (
        [*train, seed],
        [*train, link],
        [*flags, seed, "--train-best", "92", out],
        [*flags, temp / "missing", "--train-max", "92", out],
    ):
        assert subprocess.run([*bad, *files], capture_output=True).returncode
        assert seed.read_bytes() == original and out.read_bytes() == reduced


def check_training_edges(exe, temp):
    a, b, d, seed = (temp / name for name in ("left", "right", "out.dict", "seed"))
    # The first literal is mandatory. The three following bytes can all use the seed.
    a.write_bytes(b"xabc")
    b.write_bytes(b"yabc")
    seed.write_bytes(b"abc")
    train = [exe, "-f", "--dict", seed, "--train-max", "4"]
    subprocess.run([*train, d, a, b], check=True)
    assert d.read_bytes() == seed.read_bytes() == b"abc"
    for path in (temp, temp / "missing" / "out"):
        # Path errors must precede reading even the first sample.
        bad = subprocess.run([*train, path, temp / "absent", b], capture_output=True)
        assert bad.returncode and b"output path" in bad.stderr

    flags = [exe, "-f", "--compact", "2", "--short"]
    code = assemble("tramazx_compact", temp, 2, short=True)
    # A 32-byte prefix leaves room for all 96 sample bytes in the short window.
    rng = Random(0)
    parts = [rng.randbytes(8) for _ in range(12)]
    files = [temp / f"part{i}" for i in range(4)]
    for path in files:
        rng.shuffle(parts)
        path.write_bytes(b"".join(parts))
    subprocess.run([*flags, "--train-best", "64", d, *files], check=True)
    assert len(d.read_bytes()) == 32

    for limit in (200, 80):
        a.write_bytes(b"a" + bytes(range(limit)))
        b.write_bytes(b"b" + bytes(range(limit)))
        for mode in ("--train-best", "--train-max"):
            subprocess.run([*flags, mode, str(limit), d, a, b], check=True)
            dictionary = d.read_bytes()
            if limit == 200:
                assert 0 < len(dictionary) < limit
            else:
                # The combined length exceeds 128, yet the original prefix is valid.
                assert len(dictionary) == limit
            for path in (a, b):
                msg = subprocess.check_output([*flags, "--dict", d, path], text=True)
                delta = int(re.search(r"\(delta (\d+)\)", msg)[1])
                check(
                    code,
                    path.read_bytes(),
                    path.with_suffix(".tzc").read_bytes(),
                    delta,
                    dictionary,
                    compact=True,
                )
    b.write_bytes(b"x" * 300 + bytes(range(80)))
    failure = subprocess.run(
        [*flags, "--train-best", "4", d, a, b], capture_output=True
    )
    assert (
        failure.returncode
        and b"sample 2" in failure.stderr
        and b"Elias" in failure.stderr
    )
    assert d.read_bytes() == dictionary


def check_short(exe, temp):
    source, packed = temp / "input", temp / "input.tzc"
    for marker, size in ((255, 69), (2, 62)):
        code = assemble("tramazx_compact", temp, marker, short=True)
        assert len(code) == size
        flags = [exe, "-f", "--compact", str(marker)]
        for raw in (bytes(range(255)), b"X" * 256, NOISE[:128] + NOISE[:80]):
            source.write_bytes(raw)
            msg = subprocess.check_output([*flags, "--short", source], text=True)
            stream = packed.read_bytes()
            delta = int(re.search(r"\(delta (\d+)\)", msg)[1])
            check(code, raw, stream, delta, compact=True)
            subprocess.check_output([*flags, source])
            assert packed.read_bytes() == stream
    flags = [exe, "-f", "--compact", "2"]
    for raw, reason in (
        (bytes(range(256)), b"Elias value exceeds 255"),
        (b"X" * 257, b"Elias value exceeds 255"),
        (NOISE[:129] + NOISE[:80], b"distance exceeds 128"),
    ):
        source.write_bytes(raw)
        result = subprocess.run([*flags, "--short", source], capture_output=True)
        assert result.returncode and b"full Compact reader" in result.stderr
        assert reason in result.stderr
        assert packed.read_bytes() == stream
    print("Short reader length, distance, stream identity and rejection checks passed")


def check_failed_write(exe, temp):
    # A full disk must not leave a truncated stream that looks finished.
    if os.name != "posix":
        return
    import resource

    source, packed, link = temp / "large", temp / "large.zx0", temp / "large_link"
    link.symlink_to(packed)
    # The short stream only fails when the file is closed.
    for raw in (NOISE, NOISE[:300]):
        source.write_bytes(raw)
        for output in (packed, link):
            packed.write_bytes(b"previous")
            result = subprocess.run(
                [exe, "-f", source, output],
                capture_output=True,
                restore_signals=False,  # Keep SIGXFSZ ignored so the write returns an error.
                preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (100, 100)),
            )
            assert result.returncode == 1 and b"cannot write output" in result.stderr
            assert not packed.exists() and link.is_symlink()
    packed.write_bytes(b"previous")
    packed.chmod(0o444)
    if not os.access(packed, os.W_OK):  # Root and FAT ignore the mode.
        assert subprocess.run([exe, "-f", source], capture_output=True).returncode
        assert packed.read_bytes() == b"previous"


def main():
    if not __debug__:
        raise SystemExit("Run without -O to enable test assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    # Rejected commands run in the temporary directory.
    parser.add_argument(
        "--compressor",
        required=True,
        type=lambda name: os.path.abspath(shutil.which(name) or name),
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        source = temp / "sample"
        for name, size, flags in (
            ("dzx0_classic", 69, []),
            ("dzx0_v2", 68, ["--v2"]),
            ("tramazx_compact", 72, ["--compact", "2"]),
            ("tramazx_compact", 72, ["--compact", "16"]),
            ("tramazx_compact", 71, ["--compact", "255"]),
        ):
            packed = source.with_suffix(".tzc" if "--compact" in flags else ".zx0")
            code = assemble(name, temp, flags[1] if len(flags) == 2 else None)
            assert len(code) == size, name
            for raw in SAMPLES:
                source.write_bytes(raw)
                result = subprocess.run(
                    [args.compressor, "-f", *flags, source],
                    stdout=subprocess.PIPE,
                    text=True,
                    check=True,
                )
                match = re.search(r"\(delta (\d+)\)", result.stdout)
                assert match, result.stdout
                check(
                    code,
                    raw,
                    packed.read_bytes(),
                    int(match[1]),
                    compact="--compact" in flags,
                )
            print(f"{name}: {size} bytes, {len(SAMPLES)} overlap tests passed")

        link = hard_link(source, temp / "link")
        for args_bad in (
            ["-f", source, source],
            ["-f", source, link],
            ["-f", "--compact", "2", source, "--short"],
            [source, packed],
            ["-f", "--compact", "1", source],
            ["-f", "--compact", "256", source],
            ["-f", "--v2", "--compact", "2", source],
            ["-f", "--compact", "2", "--compact", "3", source],
            ["-f", "--short", source],
            ["-f", "--short", "--v2", source],
        ):
            result = subprocess.run(
                [args.compressor, *args_bad], capture_output=True, cwd=temp
            )
            assert result.returncode != 0 and source.read_bytes() == SAMPLES[-1]
        for size in (0, 65536):
            source.write_bytes(bytes(size))
            result = subprocess.run(
                [args.compressor, "-f", source, packed], capture_output=True
            )
            assert result.returncode != 0
        check_failed_write(args.compressor, temp)
        check_short(args.compressor, temp)
        check_dictionary(args.compressor, temp)
        check_training(args.compressor, temp)
        check_refinement(args.compressor, temp)
        check_training_edges(args.compressor, temp)


if __name__ == "__main__":
    main()
