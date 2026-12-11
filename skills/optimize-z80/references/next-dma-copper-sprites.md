# ZX Spectrum Next DMA, Copper And Sprites

Load only for a Next target whose bottleneck or candidate involves bulk copies,
fills, sample playback, raster splits, palette or scroll changes mid-frame, or
hardware sprites. This file gives programming contracts and a cost model, not
a driver. Every promoted candidate still needs target evidence: the active
core version, the NextReg/port writes on the real path, and an emulator or
hardware run. Opcode-level Z80N rules live in the [Z80N reference](z80n-next.md),
and clock and core rules in [Next timing](zx-spectrum-models.md#zx-spectrum-next-timing).

Facts are for core 3.03.03 unless marked; core 3.02 differs where stated. Read
NextRegs `$01`/`$0E` before relying on a 3.03-only feature.

## Choosing Copy Hardware

| Mechanism | Cost per byte | Fixed cost | CPU during transfer |
| :--- | :--- | :--- | :--- |
| `LDIR` | 21 T (16 last) | none | busy |
| `LDIRX`/`LDDRX` (Z80N) | 21 T (16 last) | load `A` | busy; adds a transparent key |
| DMA, 3-clock cycles (reset default) | 6 T | programming bytes plus bus handover | frozen in continuous mode |
| DMA, 2-clock cycles (timing byte `$02`) | 4 T | same | frozen in continuous mode |
| DMA fill (blitter, core 3.03) | read skipped, about half a fixed-source copy | blitter setup | frozen in continuous mode |

- A DMA program is usually sent by `OTIR` at 21 T per byte, plus a few T of bus
  handover each way. With a typical 12–16 byte program, the estimated break-even
  against `LDIR` is a few dozen bytes. This estimate is derived, not measured:
  measure it on the target before promoting a short-copy DMA candidate.
- DMA T-states are CPU clocks, so they shrink with the CPU clock. At 3.5 MHz a
  DMA byte touching contended display memory waits like the CPU would.
- Core 3.02 adds one wait to each SRAM read at 28 MHz: 7 clocks per 3-clock
  byte instead of 6.
- At 3.5 MHz a continuous 16K copy (about 98,300 T) is longer than a frame. A
  pulse-mode frame interrupt that arrives while the DMA holds the bus is lost.

## DMA Programming Contract

- Use port `$6B` (zxnDMA mode): a block length of N moves exactly N bytes.
  Port `$0B` switches to Z80 DMA mode, where N moves N + 1 bytes. A length of 0
  moves one byte in both modes. Only the low port byte is decoded, so `OTIR`
  works with any `B`.
- The DMA has no register select. Each base byte (WR0–WR6) announces followers
  that must come next, in a fixed order. A missing follower swallows the next
  base byte. Write each group in one place, and start the program with `$83`
  (disable), or `$C3` when the blitter is used.
- Never set WR4 bit 4 (interrupt control). Without port B address followers,
  the DMA waits for a byte it never takes and ignores everything until a reset
  (`$91` alone locks it).
- End every program with `$CF` (load), then `$87` (enable). WR0/WR4 only fill
  the start registers. Enable without load resumes from the last working
  address, which after a finished block is one byte past its end.
- A reset, and `$C3`, keep the start addresses, length, direction and address
  modes. A program must write every register its transfer needs, and must set
  its own cycle length, because the DMA keeps the last one written.
- DMA addresses pass through the MMU and through Layer 2 write mapping (port
  `$123B`), like CPU addresses. Page the source and destination in first,
  except in blitter physical mode.
- DMA I/O goes through the normal port decoder. A fixed-port transfer to `$5B`
  uploads sprite patterns, to `$57` sprite attributes, and to `$DF` a DAC. The
  DMA cannot reach its own ports while it holds the bus, and NextReg `$D8` I/O
  traps do not fire for its accesses.
- After the `OUT` that starts a transfer, the CPU still fetches the next
  opcode before the DMA takes the bus.
- To poll for the end of a block: write `$BF`, then read port `$6B`. Status bit
  5 reads 0 once the block is done (`$1A` finished, `$3B` running, `$3A` idle).
  A CPU frozen by a continuous transfer can only ever see the finished status.

## Paced Transfers And Bus Ownership

- WR2's prescaler P spaces the bytes for samples and devices. The nominal rate
  is 875 kHz / P. The real period is 4P + 3 T at 3.5 MHz (32P + 3 clocks at
  28 MHz), independent of the CPU clock. P = 0 disables the prescaler; at
  3.5 MHz, P = 1 changes nothing.
- Only burst mode with a prescaler returns the bus between bytes. Continuous,
  byte, and burst-without-prescaler modes hold the bus for the whole block,
  prescaler waits included.
- Auto restart (WR5 `$A2`) in continuous mode never returns the bus. Pair auto
  restart with burst mode and a prescaler.
- In hardware IM2 mode, NextRegs `$CC`–`$CE` let chosen interrupt sources pause
  a transfer after any byte. A transfer started under `DI` with such a source
  already requesting deadlocks: the CPU never takes the interrupt, so the DMA
  never gets the bus back. Start these transfers only with interrupts enabled.
- Reading SD port `$EB`, the DMA waits for each 16-clock SPI exchange and loses
  no bytes, unlike back-to-back CPU `OUT`s.

## Blitter (zxnDDMA, Core 3.03 Only)

Core 3.02 has no blitter and treats these command bytes as ordinary register
writes. Gate every blitter path on the core version.

- `$D7`/`$DB` set address bits 23–16 for port A/B. `$DF` sets every mode flag
  at once: bit 0 physical, 1 2D, 2 transparent, 3 fill, 4 Layer 2 X/Y, 5 hidden
  screen. `$E3`/`$E7`/`$EB`/`$EF` set row length, row count, and the port A and
  B strides, all low byte first. `$F3` sets the transparent colour, and `$F7`
  the fill value.
- The settings persist until `$C3` or the next `$DF`. A later plain transfer
  inherits physical mode, so start every blitter setup with `$C3`.
- Physical mode uses 22-bit SRAM addresses: the bank n start is
  `$40000 + n × $4000`. Bank 5 and page `$0E` are displayed from FPGA block
  RAM, so physical writes to their SRAM twins never show. Copy to the ULA
  screen through the MMU. The Issue 4 board wraps above 2 MB onto the ROM and
  DivMMC area, so check NextReg `$0F` before using upper addresses.
- A stride runs from one row's start to the next row's start, not the gap
  between rows. A 0 row length or row count still moves one byte.
- Transparent skips save no time, because the write cycle is still spent. Fill
  skips the read cycle.
- Layer 2 X/Y mode derives port B from NextReg `$12` (or `$13` with the hidden
  bit) and the mode in NextReg `$70`. Send it after WR4, or use a WR4 without
  address bytes, because a WR4 carrying an address overrides the derived one.

## Copper Contract

- Two 16-bit instructions: `WAIT` (bit 15 = 1, line 0–511 in bits 8–0,
  position h in bits 14–9 meaning dot 8h) and `MOVE` (bit 15 = 0, NextReg
  `$00`–`$7F` in bits 14–8, value in bits 7–0). `MOVE $00` is a NOP. Registers
  `$80`–`$FF` are out of reach.
- Memory is 1,024 instructions (2K). Use NextRegs `$61`/`$62` to set the byte
  address, and `$63` to write whole instructions: high byte first, committed
  atomically on the second write, so a running list never reads half an
  instruction. `$60` writes single bytes, such as one `MOVE` value that the CPU
  changes each frame.
- The list wraps from instruction 1,023 to 0 and has no end instruction. End
  every list with a `WAIT` that never matches, conventionally `$FFFF`.
  Otherwise stale memory runs as code.
- NextReg `$62` bits 7–6 set the mode: 00 stop, 01 run once from 0, 10
  continue, 11 restart at line 0 of every frame. Changing to 01 or 11 restarts
  at instruction 0; rewriting the current mode does nothing.
- `WAIT` compares the line only for equality. A `WAIT` for a line already
  passed stalls until that line in the next frame. Lines use the NextReg `$64`
  numbering, like the line interrupt. A list written for 50 Hz can park
  forever at 60 Hz.
- The Copper's line number advances at dot −12, so the left border of line n
  belongs to line n − 1 (h = 51 at 128K timing). The last reachable h is 55 on
  456-dot lines and 54 on 448-dot lines.
- Registers take effect as the beam reaches each dot. Tilemap settings lag a
  cell or two, sprite attributes one line, and the ULA reads its scroll slightly
  ahead. Write a clean split in the right border of the previous line.
- A `MOVE` takes 2 clocks at 28 MHz (half a dot). A Copper write takes
  precedence over a same-tick CPU NextReg write, which waits one tick. A
  line-interrupt split jitters by up to 44 dots at 3.5 MHz (about 6 when
  waiting in `HALT`); a Copper split lands on the same dot every frame.

## Hardware Sprite Contract

- Patterns (16K, 64 8-bit or 128 4-bit) and the 128-entry attribute table are
  outside the CPU map. Port `$303B` selects the sprite for `$57` and the pattern
  slot for `$5B`. NextReg `$34` selects a sprite for the `$35`–`$39` attribute
  mirrors, independently of `$303B` by default.
- Transparency compares the dot before the palette offset with NextReg `$4B`
  (`$E3` after reset): the whole byte in 8-bit patterns, the low nibble in
  4-bit ones.
- Relative sprites follow the last anchor before them in the table, and are
  visible only while it is. Animating or recolouring the anchor moves the whole
  group, which saves per-frame attribute writes.
- The engine fills one line buffer a line ahead of the beam, from sprite 0
  upward. It has 1,824 clocks per line at 128K/+3 timing (1,792 at 48K).
  Each sprite costs 1 clock, plus 1 per dot of width (16–128) when it has a
  row on the line; transparent and off-screen dots count.
- Near the end of the line, a sprite whose cut-off window the beam has entered
  is dropped, and so is every later sprite on that line. At 128K timing, about
  75 1× sprites fit when all are on the line. Keep the sprites that matter low
  in the table.
- Reading port `$303B` returns, and clears, both the lost-sprites flag (bit 1)
  and the collision flag (bit 0). Both flags are sticky since the last read,
  not per line. Overlapping parts of one object collide every frame.
- Copper `MOVE`s to `$34`–`$37` can reuse sprites below the beam (multiplexing).
  The rewrite must land after the engine has finished the previous band's
  lines and before the next band's first line minus one.

## Evidence

- Cite the DMA program bytes, the NextReg writes (`$07`, `$08`, `$15`, `$62`,
  `$64`, `$C0`, `$CC`–`$CE`), and the core version.
- Validate with a Next-accurate emulator that models DMA bus ownership and the
  Copper, then hardware for timing-critical claims. Novák's figures for 28 MHz
  come from an Issue 5 board on core 3.03.

Source: István Novák, *Unraveling the ZX Spectrum Next*, vol. 1, ch. 5, 16
and 18 (core 3.03.03, 2026), facts paraphrased; no tables, prose or code
copied. The book's companion demos use Klive assembler pragmas (`.dma`,
`.copper`), not standard syntax; check their licence before reusing any code.
