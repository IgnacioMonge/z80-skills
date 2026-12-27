# TramaZX for PC and ZX Spectrum

**English** · [Español](README.es.md)

TramaZX compresses on the PC. The ZX needs just **62 to 72 bytes of Z80
assembly**. The default output is forward ZX0 Classic v1. **Compact changes
the end marker** and needs the matching reader. All streams are headerless.

[Download TramaZX for Windows with Z80 sources and tests](https://github.com/IgnacioMonge/z80-skills/releases/download/v0.11.1/TramaZX-PC-Z80.zip)

## When to use TramaZX or original ZX0

| Situation | First experiment | Decision |
|---|---|---|
| The project already fits and works with ZX0 | Keep the original ZX0 build as the control | Keep the current pipeline if the practical result is a tie. |
| You want to save bytes with the existing ASM | Try TramaZX Classic or `--v2` without a dictionary | Identify the reader version and direction. Compare identical inputs, overlap margins and cycles. |
| The loader reads backwards, accepts external ZX0 files or requires identical output | Keep the existing compressor and contract | TramaZX only writes forward streams. Valid encodings of the same block can differ. |
| Many small blocks share a reader you control | Start with `--compact 2` | Each block benefits from a shorter marker. Charge each additional reader once. |
| Large pages or long-distance matches | Also compare `--compact 16` and original ZX0 | Choose one N per reader by total cost. A shorter marker can make distant copies more expensive. |
| Related sprites, fonts or frames share a buffer | Try `--train` and `--dict`, with and without Compact | Each block remains independently accessible. Keep the dictionary immediately before the output. |
| A resource changes every frame | Measure worst-case read, paging and decode time | Keep the previous reader if the candidate misses the deadline. |

Count the payload **plus** stored dictionary, tables, readers, call sites and
padding. Charge each copy once. Report peak RAM, stack and T-states separately.
Rebuild the TAP, NEX or bank layout before claiming final savings. A block can
grow, and a smaller group of streams can still occupy the same number of banks.

In Z80 Skills, ask “Use `shrink-z80` in `compress` mode to compare ZX0 and
TramaZX on these assets.” Use `optimize-z80` when a frame deadline or the
cost of paging also matters.

## Compress on the PC

In the Windows package, open PowerShell next to `tramazx.exe`. The program
needs no Python, z88dk or MinGW DLLs. From source, follow the build section
and use `.\build\tramazx.exe` in the examples.

```powershell
.\tramazx.exe pantalla.scr
.\tramazx.exe -f banco.bin banco.zx0
.\tramazx.exe --v2 musica.bin musica.zx0
.\tramazx.exe --compact 2 pieza.bin pieza.tzc
.\tramazx.exe --compact 16 pagina.bin pagina.tzc
```

Put the options before the files. Input size is 1 to 65,535 bytes.
Omitting the output appends `.zx0` or `.tzc`.
Use `-f` to replace an existing output. A forward Classic build that calls
`z88dk-zx0 -f input output` can use the same syntax. Check the actual reader.
The extension cannot identify the version, marker or dictionary. The program
reports the compressed length and the overlap margin `(delta N)`.

When migrating from the Compact prototype, keep the same marker and
dictionary to reuse existing streams. You can still name an output `.fz`
explicitly. With the new ASM replace `FZ_END`, `FZ_SHORT` and `dzx0_compact`
with `TRAMAZX_END`, `TRAMAZX_SHORT` and `tramazx_compact`, respectively.

## ASM readers

| PC option | SjASMPlus source | Entry | Bytes |
|---|---|---|---:|
| Default | `z80/dzx0_classic.asm` | `dzx0_classic` | 69 |
| `--v2` | `z80/dzx0_v2.asm` | `dzx0_v2` | 68 |
| `--compact N` | `z80/dzx0_classic.asm` with `DEFINE TRAMAZX_END N` | `tramazx_compact` | 72 (71 for N=255) |
| `--compact N --short` | Same, also set `DEFINE TRAMAZX_SHORT` | `tramazx_compact` | 69 (62 for N=2) |

This example displays a 6,912-byte screen packed by the first command.

```asm
    org $8000
    ld hl,datos
    ld de,$4000
    call dzx0_classic
    ret
    include "z80/dzx0_classic.asm"
datos:
    incbin "pantalla.scr.zx0"
```

For Compact use `call tramazx_compact` and define `TRAMAZX_END` **before** the
same `include`. Keep `compact.inc` next to the ASM file. Use the same N from
2 to 255 on the PC and ZX. For v2 change both the call and the source file.
Assemble only the selected reader for each group.

To use two Compact readers in one program, give each a module and undefine
its settings afterwards. Otherwise the second reader inherits `TRAMAZX_SHORT`
and can corrupt its output. Call `piezas.tramazx_compact` for the first and
`paginas.tramazx_compact` for the second.

```asm
    module piezas
    define TRAMAZX_END 2
    define TRAMAZX_SHORT
    include "z80/dzx0_classic.asm"
    undefine TRAMAZX_SHORT
    undefine TRAMAZX_END
    endmodule
    module paginas
    define TRAMAZX_END 16
    include "z80/dzx0_classic.asm"
    undefine TRAMAZX_END
    endmodule
```

- **Calling convention**. HL points to the stream and DE to the output.
  Both return just past their ranges. AF and BC change, as does AF' for
  Classic and Compact except with `--compact 2 --short`. IX and IY survive.
  Reserve four bytes of stack beyond the return address.
- **Interrupts**. Classic and Compact keep live data in AF'. An interrupt
  handler that uses AF' must save and restore it. v2 and Compact with
  `--compact 2 --short` never touch AF'. In the 0.11.1 package every Compact
  reader uses AF'.
- **Memory**. Start with disjoint ranges. For forward overlap place the
  stream at `destination + original_size + delta - packed_size` using the
  delta reported for that specific stream. The current encoder includes any
  expansion in the margin so the stream starts at or above DE. Compact can
  report zero. With the 0.11.1 package, check `packed_size <= original_size + delta`
  before using that buffer. Check mapping, address wrap, code and stack.
- **Trusted input**. These readers omit bounds checks. Preserve the loader's
  input, output, directory and bank checks. A mismatch can overwrite memory.

## Shared dictionary and short reader

Train once on related pieces. Pack each original separately with the same
dictionary. This example assumes pieces up to 1,024 bytes **that pass**
`--short`.

```powershell
.\tramazx.exe --train 1000 piezas.dict rey.bin dama.bin torre.bin
.\tramazx.exe --compact 17 --short --dict piezas.dict rey.bin rey.tzc
.\tramazx.exe --compact 17 --short --dict piezas.dict dama.bin dama.tzc
```

```asm
    org $8000
    ld hl,rey
    ld de,pieza
    call tramazx_compact
    ret
    define TRAMAZX_END 17
    define TRAMAZX_SHORT
    include "z80/dzx0_classic.asm"
rey:
    incbin "rey.tzc"
diccionario:
    incbin "piezas.dict"
pieza:
    ds 1024
```

- `--train` takes a limit from 4 to 32,512 bytes, an output and at least two
  samples. It picks fragments up to 96 bytes from shared four-byte sequences
  and skips flat runs of a single value. The result can be shorter than the
  limit. The command fails if it finds no useful shared sequences.
- `--dict` also accepts a hand-made file. Its limit is 32,512 bytes for
  Compact and 32,640 for Classic or v2. Block and dictionary together must
  fit in 65,535 bytes. Every mode needs the same prefix on the ZX as on the
  PC, even when using a standard ZX0 reader.
- Keep the dictionary intact and mapped through `DE-1` for every call. Reuse
  the output buffer in any order. If a single dictionary byte changes,
  repack **all** dependent blocks.
- `--short` checks each Elias value (at most 255) and each distance (at most
  `128 × (N − 1)`). It leaves the encoded bytes unchanged. Fail the build
  on rejection. Remove `--short` and `TRAMAZX_SHORT` for that reader to use
  the full reader with the same N. Block size alone cannot guarantee
  short-reader compatibility.

### Fitting the dictionary to available RAM

Use `--train` for fast iteration. For a tighter budget, put the intended
reader options **before** `--train-best`. Pass the same 4–32,512 byte limit,
output and sample list as for `--train`. Train on each unique stored block
once. For example, with 768 bytes available immediately before the buffer,
run the following commands and repeat the second for every other piece.

```powershell
.\tramazx.exe --compact 17 --short --train-best 768 small.dict rey.bin dama.bin torre.bin
.\tramazx.exe --compact 17 --short --dict small.dict rey.bin rey-small.tzc
```

The PC compares the fast dictionary with candidates based on how many bits
shared five-byte sequences cost. It also tries trimming a larger draft using
the copies the encoder actually chose. It recompresses the samples and picks
the lowest **dictionary size plus packed bytes** among valid candidates,
preferring a smaller prefix on ties. With `--short`, a single incompatible
stream disqualifies that candidate. If the usual candidates fail and the
largest block plus the limit exceeds the short window, the trainer tries
a smaller prefix. It reports the sample and reason for the last rejection
if no candidate qualifies.

For a final build with a tight prefix budget, use `--train-max` in place
of `--train-best`. The Windows download includes this option starting
with version 0.11.1.

```powershell
.\tramazx.exe --compact 14 --short --train-max 576 pieces.dict rey.bin dama.bin torre.bin
.\tramazx.exe --compact 14 --short --dict pieces.dict --train-max 568 smaller.dict rey.bin dama.bin torre.bin
.\tramazx.exe --compact 14 --short --dict smaller.dict rey.bin rey-max.tzc
```

Max starts with the Best result at the same limit. It prices matches from
both ends of each sample, tries byte changes and moves sequences nearer
the output to shorten copy distances. It keeps the best measured result
after recompressing the samples. At the same limit and flags the combined
size cannot exceed Best.

The second command is optional. If you skip it, pass `pieces.dict` in the
third. To try a smaller limit, pass the previous dictionary with `--dict` and
choose a different output file. Max tries cutting bytes from the front to
preserve distances relative to `DE` and from the interior to remove less
useful sections. It compares those cuts
with the Best result and refines the best candidate. Max can also start
from a manual seed when the samples share no usable four-byte sequences.
Measure the streams again and repack **all** blocks with the chosen dictionary.

Training can take minutes and uses several CPU cores. Save the dictionary
alongside the assets and use `--dict` for routine builds. Keep the marker
and `TRAMAZX_SHORT` setting in sync with the reader.

The ASM, stack and output buffer stay the same. Compare the printed totals
for several limits. The search is heuristic, and individual blocks can
grow or take longer. Check page padding and the worst decode time separately.
A smaller prefix saves space only where it lives. Recheck the memory map
before claiming resident RAM savings.

## How compression works

The PC computes costs from the end of the block. It compares literal runs,
copies of different lengths and chains that reuse the previous distance,
even for a single byte. It breaks bit-cost ties by using fewer commands.
Uniform blocks take linear time to parse. Other highly repetitive inputs
can take quadratic time. The executable never calls another compressor.

Classic and v2 support distances up to 32,640 bytes. Compact replaces the
end code 256 with the high code N and shifts every high code at or above N
up by one. The maximum distance becomes 32,512 bytes.

## Results on NetChess ZX

### Identical inputs for all 293 blocks

The test recompressed 435,987 bytes from the original ZX0 build of
`5ec7c0e6`, without a dictionary. The control used `z88dk-zx0` v1.5 with
fast mode disabled. N was 2 for About and 3D and 16 for 8 KiB pages.

| Group | Blocks | Original ZX0 | TramaZX Classic | TramaZX Compact | Compact savings |
|---|---:|---:|---:|---:|---:|
| About | 13 | 2,832 | 2,832 | 2,813 | 19 |
| Next bundle | 40 | 64,260 | 64,251 | 64,215 | 45 |
| 3D images | 240 | 51,019 | 51,019 | 50,650 | 369 |
| **Total bytes** | **293** | **118,111** | **118,102** | **117,678** | **433** |

Classic wins on 9 blocks and ties on 284. Compact wins on 287 and ties on
6. Maximum deltas are 3 and 2, respectively. Decoding each block once took
27,214,679 T-states for ZX0, 27,053,212 for Classic and 27,348,085 for
Compact in CPU emulation without contention. This table excludes reader
code and padding.

The Compact time used the game's three readers with `compact.inc` from
version 0.11.1. The current file saves one byte in each reader and 0.31% of
the total time on a macOS rebuild of `5ec7c0e6`.

### Three complete builds

| Measure in bytes | ZX0 | Compact | Compact with dictionary |
|---|---:|---:|---:|
| 240 unique images | 51,019 | 50,650 | 41,387 |
| 3D assets with background, coordinates and padding | 75,039 | 74,422 | 64,998 |
| 3D kernel with tables and optional dictionary | 5,645 | 5,649 | 6,645 |
| 293 linked streams | 118,111 | 117,686 | 108,960 |
| **Next NEX** | **213,504** | **213,504** | **197,120** |
| Classic, TAP + OVL + DAT | 101,376 | 101,376 | 101,376 |

Both Compact builds used the readers of version 0.11.1. The current full
reader is one byte smaller. The third build used Compact 17, a 1,000-byte
dictionary and a 69-byte piece reader. Page 37 holds the dictionary followed
by a reusable 1 KiB buffer. There are 11 bytes left before the kernel state
and 538 bytes at the end of the 3D asset area. Linking changes a startup page
that already includes the dictionary cost. This accounts for the different
stream totals in the two tables.

All 288 references to 240 images remain. Dropping bank 39 reduced the NEX
from 13 to 12 banks, saving **16,384 bytes**. Aggregate decode time rose
0.92% to 27,465,850 T-states. This emulation result for that specific build
excludes I/O and contention. Gameplay timing and physical hardware remain
separate checks.

### Dictionary budget on the same 240 images

The PC benchmark holds Compact 17 and the 69-byte reader fixed. The layout
includes the background, coordinates and page padding. The dictionary lives
separately. Times count one decode per image in CPU emulation.

| Training | Dictionary (B) | Streams (B) | Layout (B) | Total T-states | Slowest image |
|---|---:|---:|---:|---:|---:|
| `--train` | 1,000 | 41,387 | 64,998 | 8,791,773 | 51,234 |
| `--train-best` | 1,000 | 40,688 | 64,429 | 8,841,520 | 52,484 |
| `--train-best` | 768 | 41,303 | 64,986 | 8,828,699 | 51,419 |

At 768 bytes the prefix needs **232 fewer bytes** than in the third build.
The streams shrink by 84 bytes overall, though 99 of them grow. This test
measures the compression and layout only. The effect on resident RAM, the
boot page and the final NEX requires a separate linked build.

### Smaller prefixes with Compact 14

All 240 images used marker 14 and the same **69-byte** short reader. The
last column counts all 293 streams and one copy of the dictionary. It
includes 2,813 bytes for About and 64,215 for the Next bundle. Readers and
padding are excluded from this column.

| Training | Dictionary (B) | 3D streams (B) | 3D layout (B) | 3D T-states | Slowest image | 293 + dictionary (B) |
|---|---:|---:|---:|---:|---:|---:|
| `--train-best` | 768 | 41,244 | 64,953 | 8,817,191 | 51,374 | 109,040 |
| `--train-max` | 576 | 41,195 | 64,896 | 8,949,582 | 51,515 | 108,799 |
| Max from 576 | 568 | 41,201 | 64,890 | 8,946,715 | 51,271 | 108,797 |
| Max from 568 | 560 | 41,221 | 64,881 | 8,940,376 | 51,146 | 108,809 |
| Max from 560 | 556 | 41,242 | 64,889 | 8,946,606 | 51,185 | 108,826 |
| `--train-best` | 1,000 | 40,639 | 64,398 | 8,830,132 | 52,439 | 108,667 |
| `--train-max` | 696 | 40,627 | 64,334 | 8,904,423 | 50,455 | 108,351 |
| `--train-max` | 704 | 40,550 | 64,263 | 8,888,380 | 50,657 | 108,282 |
| Max from 704 | 688 | 40,585 | 64,294 | 8,902,104 | 50,993 | 108,301 |
| Max from 688 | 680 | 40,563 | 64,273 | 8,902,592 | 50,608 | 108,271 |
| Max from 680 | 672 | 40,595 | 64,299 | 8,910,992 | 50,609 | 108,295 |
| Max from 672 | 668 | 40,620 | 64,316 | 8,914,564 | 50,672 | 108,316 |
| `--train-max` | 768 | 40,266 | 63,890 | 8,887,790 | 51,249 | 108,062 |

“Max from 576” means the 576-byte dictionary was passed to `--dict` before
`--train-max`. To reproduce either sequence, train once without a dictionary
and reuse the result of each step in the next one.

- **576 → 568 → 560 → 556** saves 212 prefix bytes and 2 stream bytes
  over Best 768. The four asset banks have 647 bytes free. Total image
  decode time increases by 1.47%.
- **704 → 688 → 680 → 672 → 668** saves 332 prefix bytes and 19 stream
  bytes over Best 1,000. The banks have 1,220 bytes free and decode time
  increases by 0.96%.

Maximum image delta remains 1 in both sequences. These were the smallest
prefixes that met the target in these tests. Trying 552 from 560 and 664
from 672 exceeded the stream budgets by 13 and 5 bytes. Training from scratch
at 568 and 688 also exceeded them by 36 and 14 bytes.

The savings apply to the set. Moving from Best 768 to Max 556 makes 91 of
the 240 images larger, by up to 27 bytes. A **560-byte** prefix saves 21
stream bytes over 556 and reduces peak latency. With **768 bytes** available,
Max saves 978 stream bytes over Best at the same limit and leaves 1,646
bytes free. Against original ZX0, the Max profiles in the table shrink 289
streams and tie on 4. The tests used emulation and did not relink the NEX.

## Build and verify

Run from this directory with GCC and C++17 on Windows. Only the emulation
tests need SjASMPlus, Python 3.11 and the `z80` package.

```powershell
New-Item -ItemType Directory -Force build | Out-Null
g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -static -s tramazx.cpp -o build/tramazx.exe
g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -static -s tests/optimal.cpp -o build/optimal.exe
.\build\optimal.exe
& 'C:/Program Files/Python311/python.exe' -B tests/asm.py --compressor build/tramazx.exe
```

On a POSIX shell with GCC, build with
`g++ -std=c++17 -O3 -pthread tramazx.cpp -o tramazx`. Use `./tramazx` in the examples.

`tests/optimal.cpp` checks both parsing directions against independent
enumeration of legal commands on small inputs. `tests/asm.py` runs the readers,
checking `--short` bounds, dictionary use, stack, pointers, writes and overlap.

The optional 293-block test requires a trusted NetChess ZX checkout with
sources and original ZX0 build products at `5ec7c0e6`. It reads
`build/SHATRANJ.DAT`, `release/Next/SHATRANJ.nex` and
`build/nex/board3d/assets/`. Substitute your own paths.

```powershell
& 'C:/Program Files/Python311/python.exe' -B tests/netchess.py C:/dev/NetChessZX --compressor build/tramazx.exe --reference C:/z88dk/bin/z88dk-zx0.exe --csv build/NetChess-293.csv
```

Omit `--reference` to use only the embedded ZX0 streams. The test adapts
the game's three readers in memory, checks their output and records sizes,
cycles and the SHA-256 of each input. For all 240 pieces it checks the
Compact 17 and 14 dictionaries above with the short reader and verifies
the four-bank limit. The `piece_bytes_*` columns exclude the dictionary.

The PC code uses the repository's MIT license. The Z80 readers derived from
ZX0 by Einar Saukas and Urusergi retain the
[three-clause BSD license](z80/LICENSE-zx0).
