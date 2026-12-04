# Z80N (ZX Spectrum Next) Extensions

Load ONLY when the target matrix includes ZX Spectrum Next / Z80N (`+zxn`,
`z80n`). Never allow Z80N opcodes into classic 48K or 128K code paths without
explicit `#ifdef` isolation or separate build targets; multi-target projects
must still pass every declared classic target ceiling from the same build.

DMA, Copper, Layer 2 hardware-sprite driver recipes, and Next hardware
programming models remain outside this CPU-opcode reference. Count any paging,
MMU slot, or driver setup separately.

## High-Value Size And Speed Opcodes

Nominal Z80N costs below exclude contention/waits (28 MHz turbo or Next wait
states still require target measurement); byte sizes and encodings were checked
with `sjasmplus --zxnext`:

| Instruction | Opcode bytes | Size / nominal T | Replaces / use case | Trap / boundary |
| :--- | :--- | :--- | :--- | :--- |
| `ADD HL,A` / `ADD DE,A` / `ADD BC,A` | `ED 31` / `ED 32` / `ED 33` | 2 B / 8 T | Adds 8-bit `A` into 16-bit pair without `LD D,0; ADD HL,DE` | Unsigned 8-bit `A` only; `H/N/C` rules match Z80N spec |
| `ADD HL,nn` / `ADD DE,nn` / `ADD BC,nn` | `ED 34` / `ED 35` / `ED 36` + `lo hi` | 4 B / 16 T | Adds 16-bit immediate to pair without loading scratch reg | 4 bytes; compare against `LD rr,nn; ADD HL,rr` when repeated |
| `PUSH imm16` | `ED 8A hi lo` | 4 B / 23 T | Pushes constant onto stack without clobbering `HL`/`BC`/`DE` | **Big-endian immediate** (`hi` then `lo`), opposite of all Z80 immediates |
| `SWAPNIB` | `ED 23` | 2 B / 8 T | Swaps low and high 4-bit nibbles of `A`; flags unchanged | `A` only |
| `MIRROR A` | `ED 24` | 2 B / 8 T | Reverses bits 0..7 of `A`; flags unchanged | `A` only |
| `TEST imm8` | `ED 27 n` | 3 B / 11 T | Updates `S/Z/H/P/V/N/C` from `A & n` without modifying `A` | Overwrites flags; check live `C` |
| `MUL D,E` | `ED 30` | 2 B / 8 T | Unsigned `DE = D * E`; flags unchanged | Clobbers `DE`; deletes `__mulint` only on Next-only builds |
| `PIXELDN` | `ED 93` | 2 B / 8 T | Advances ULA screen address in `HL` down one scanline | ULA bitmap layout only; not Layer 2 |
| `PIXELAD` | `ED 94` | 2 B / 8 T | Computes ULA bitmap address in `HL` from `(D=Y, E=X)` | ULA layout only; verify `D`/`E` range |
| `SETAE` | `ED 95` | 2 B / 8 T | Builds pixel bitmask in `A` from `E & 7` | Pair with `PIXELAD`; ULA bit order |
| `JP (C)` | `ED 98` | 2 B / 13 T | Reads `(C)`, jumps inside 64-byte aligned jump table (`(PC & $C000) \| ((in & $3F) << 8)`-class dispatch) | Requires strict table alignment and pinned I/O port contract |
| `LDIX` / `LDIRX` / `LDPIRX` | `ED A4` / `ED B4` / `ED B7` | 2 B / 16..21 T | Transparent sprite/tile copies skipping transparent `$E3` (`A` compare) | Verify Next transparency byte (`A`) and block length setup |
| `LDWS` | `ED A5` | 2 B / 14 T | Column-major Layer 2 write step (`(DE) <- (HL); inc d; inc l`) | Page wrap on `L` / `D`; check row/bank bounds |
| `OUTINB` | `ED 90` | 2 B / 16 T | `OUT (C),(HL); INC HL` without decrementing `B` | Preserves `B` (fixed 16-bit port), unlike `OUTI` |
| `NEXTREG r,n` / `NEXTREG r,A` | `ED 91 r n` / `ED 92 r` | 4 B / 20 T; 3 B / 17 T | Writes NextReg directly without `BC=$243B/$253B` setup | Next-only hardware registers |

## Critical Pitfall: Big-Endian `PUSH imm16`

`PUSH nn` (`ED 8A`) encodes its 16-bit operand in **big-endian** order (`hi`
first, `lo` second), unlike `LD HL,nn` (`21 lo hi`). Self-modifying code,
custom assemblers, or byte-patchers that treat the last two bytes of `ED 8A` as
little-endian silently push byte-swapped values onto the stack.

```asm
; example: z80n-encoding-checks
    add hl,a
    push $1234
    swapnib
    test $80
    pixeldn
    mul d,e
```

`scripts/test_technique_examples.py` verifies with `sjasmplus --zxnext` that
this block assembles to `ED 31 ED 8A 12 34 ED 23 ED 27 80 ED 93 ED 30`, proving
the big-endian `12 34` immediate layout of `PUSH $1234`.
