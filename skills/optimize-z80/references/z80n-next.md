# Z80N (ZX Spectrum Next) Extensions

Load ONLY when the target matrix includes ZX Spectrum Next / Z80N (`+zxn`,
`z80n`). Never allow Z80N opcodes into classic 48K or 128K code paths without
explicit `#ifdef` isolation or separate build targets; multi-target projects
must still pass every declared classic target ceiling from the same build.

DMA, Copper and hardware-sprite contracts live in
[Next DMA, Copper and sprites](next-dma-copper-sprites.md); load it only
when they are in the active bottleneck or candidate. Count any paging, MMU
slot, or driver setup separately.

## High-Value Size And Speed Opcodes

Nominal Z80N costs below exclude contention/waits (28 MHz turbo or Next wait
states still require target measurement); byte sizes and encodings were checked
with `sjasmplus --zxnext`:

| Instruction | Opcode bytes | Size / nominal T | Replaces / use case | Trap / boundary |
| :--- | :--- | :--- | :--- | :--- |
| `ADD HL,A` / `ADD DE,A` / `ADD BC,A` | `ED 31` / `ED 32` / `ED 33` | 2 B / 8 T | Adds 8-bit `A` into 16-bit pair without `LD D,0; ADD HL,DE` | Unsigned 8-bit `A` only; wraps `$FFFF`→`$0000`. Carry is **not preserved and not a wrap signal** (see [flag notes](#flag-and-timing-divergence)); other flags unchanged |
| `ADD HL,nn` / `ADD DE,nn` / `ADD BC,nn` | `ED 34` / `ED 35` / `ED 36` + `lo hi` | 4 B / 16 T | Adds 16-bit immediate to pair without loading scratch reg | 4 bytes; no flags affected, carry included; compare against `LD rr,nn; ADD HL,rr` when repeated |
| `BSLA` / `BSRA` / `BSRL` / `BSRF DE,B` | `ED 28` / `ED 29` / `ED 2A` / `ED 2B` | 2 B / 8 T | One-step shift of `DE` by `B & 31`: left zeros, right sign copies, right zeros, right ones | Counts ≥16 empty `DE` (`BSRA`: `$0000`/`$FFFF` by sign); flags unchanged |
| `BRLC DE,B` | `ED 2C` | 2 B / 8 T | Rotates `DE` left by `B & 15` | Rotate right by `16 - n`; flags unchanged |
| `PUSH imm16` | `ED 8A hi lo` | 4 B / 23 T | Pushes constant onto stack without clobbering `HL`/`BC`/`DE` | **Big-endian immediate** (`hi` then `lo`), opposite of all Z80 immediates |
| `SWAPNIB` | `ED 23` | 2 B / 8 T | Swaps low and high 4-bit nibbles of `A`; flags unchanged | `A` only |
| `MIRROR A` | `ED 24` | 2 B / 8 T | Reverses bits 0..7 of `A`; flags unchanged | `A` only |
| `TEST imm8` | `ED 27 n` | 3 B / 11 T | Updates `S/Z/H/P/V/N/C` from `A & n` without modifying `A` | Overwrites flags; check live `C` |
| `MUL D,E` | `ED 30` | 2 B / 8 T | Unsigned `DE = D * E`; flags unchanged | Clobbers `DE`; deletes `__mulint` only on Next-only builds |
| `PIXELDN` | `ED 93` | 2 B / 8 T | Advances ULA screen address in `HL` down one scanline | ULA bitmap layout only; not Layer 2; below row 191 it walks into attributes, so bound the row count |
| `PIXELAD` | `ED 94` | 2 B / 8 T | Computes ULA bitmap address in `HL` from `(D=Y, E=X)` | ULA layout only; verify `D`/`E` range |
| `SETAE` | `ED 95` | 2 B / 8 T | Builds pixel bitmask in `A` from `E & 7` | Pair with `PIXELAD`; ULA bit order |
| `JP (C)` | `ED 98` | 2 B / 13 T | Reads port `BC`, jumps to `(PC & $C000) + (in << 6)`: 256 entries 64 bytes apart inside the current 16K block | `PC` is the address after `JP (C)`; at a block's last bytes it selects the next 16K block. Requires a pinned I/O port contract |
| `LDIX` / `LDIRX` | `ED A4` / `ED B4` | 2 B / 16; 21 per repeat, 16 last | `LDI`/`LDIR` that skip the write when the byte equals `A` (transparent copy) | `A` is any key, not only `$E3`; pointers and `BC` advance on skipped bytes too; test `BC`, not flags |
| `LDDX` / `LDDRX` | `ED AC` / `ED BC` | 2 B / 16; 21 per repeat, 16 last | Same skip-copy with `HL` decreasing and `DE` **increasing**: reversed (mirrored) row copy | Not an `LDD` analogue; test `BC`, not flags |
| `LDPIRX` | `ED B7` | 2 B / 21 per repeat, 16 last | Fills `DE` from an 8-byte pattern at `(HL & ~7) \| (E & 7)`, skipping bytes equal to `A`; `HL` unchanged | Pattern must be 8-byte aligned or the wrong bytes are read |
| `LDWS` | `ED A5` | 2 B / 14 T | Column-major Layer 2 write step (`(DE) <- (HL); inc d; inc l`) | Only `L` increments (source stays in one 256-byte page); flags are those of `INC D`; check row/bank bounds |
| `OUTINB` | `ED 90` | 2 B / 16 T | `OUT (C),(HL); INC HL` without decrementing `B` | Preserves `B` (fixed 16-bit port), unlike `OUTI` |
| `NEXTREG r,n` / `NEXTREG r,A` | `ED 91 r n` / `ED 92 r` | 4 B / 20 T; 3 B / 17 T | Writes NextReg directly without `BC=$243B/$253B` setup | Next-only hardware registers; leaves the `$243B` selection untouched, so ISRs should use it |

## Flag And Timing Divergence

- **`ADD rr,A` carry.** Novák's book (core 3.03.03) reports it always cleared.
  The [SpecNext wiki](https://wiki.specnext.dev/Extended_Z80_instruction_set)
  (oldid 41777) lists it as undefined and "most probably" reset on 3.02.x.
  Never test `C` after it, and never keep a live `C` across it; compare the
  result to detect a wrap.
- **Block-copy flags.** The wiki contradicts itself about the `X` copies: no
  flags, or `LDI`-like flags. Drive loops from `BC`.
- **Undocumented flags.** The Next matches Zilog on every documented flag and
  T-state, but differs on Y/X (`BIT n,(HL)`, `SCF`/`CCF`, `CPI`-family,
  repeating block instructions), on `INI`/`OUTI`-family N/H/C/P/V, and hides
  `WZ` entirely. `LD A,I/R` report IFF2 correctly, unlike NMOS. Reject
  candidates that depend on Y, X, `WZ` or Zilog block-I/O flag formulas.
- **Unlisted ED cells.** `ED B6` behaves like `LDIRX` but is unfinished; do not
  use it. Every other empty ED cell is an 8 T NOP on hardware, so emulator-only
  private opcodes run their operand bytes as code there.
- **Clock and core.** On core 3.03 every instruction keeps Zilog T-states at
  3.5/7/14/28 MHz; core 3.02 adds one wait per memory read at 28 MHz. See the
  [Next timing rules](zx-spectrum-models.md#zx-spectrum-next-timing).

Sources: István Novák, *Unraveling the ZX Spectrum Next*, vol. 1, ch. 2
(core 3.03.03, 2026), facts paraphrased; the SpecNext wiki revision above.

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
    bsla de,b
    brlc de,b
    lddx
    lddrx
```

`scripts/test_technique_examples.py` verifies with `sjasmplus --zxnext` that
this block assembles to `ED 31 ED 8A 12 34 ED 23 ED 27 80 ED 93 ED 30 ED 28
ED 2C ED AC ED BC`, proving the big-endian `12 34` immediate layout of
`PUSH $1234`.
