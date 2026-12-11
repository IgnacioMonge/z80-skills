# Spectrum Hardware And esxDOS Checks

Use this file for `spectrum-hw`, `esxdos`, `isr`, `memory`, `map`, overlay, loader, screen, divMMC, dot-command, ZX Spectrum Next, or real-hardware-sensitive audits.

For 128K-family audits, use the existing
[hardware paging contract](../../optimize-z80/references/zx-spectrum-hardware.md#128k--paging)
and [model rules](../../optimize-z80/references/zx-spectrum-models.md).

## Contended memory and timing

- Treat `$4000..$7fff` on 48K Spectrum as contended RAM. Code executing there, or data accessed there, can gain ULA wait states while the display is being drawn.
- Treat bitmap `$4000..$57ff`, attributes `$5800..$5aff`, and any even ULA port access as timing-sensitive when used in raster/audio/UART/input loops.
- Flag ISR, `_fast`, `uart`, `poll`, `audio`, `beep`, `loader`, `draw`, `copy`, `blit`, and delay-loop symbols linked into `$4000..$7fff` as `PERF/UX` or `SUSPICIOUS` until timing is measured on the intended machine.
- Check high byte of I/O port addresses. On Spectrum, high bytes `$40..$7f` can create contention-like effects even when the port itself is not screen RAM.
- Snow is a real hardware class, not emulator noise. If `I` is put in `$40..$7f`, screen corruption can appear on affected machines.

## Firmware, system variables, and RST 8

- Treat `$5b00..$5bff` printer buffer, `$5c00..$5cff` system variables, `FRAMES` `$5c78`, UDG/font areas, and stream/channel structures as firmware contracts.
- If code calls `RST 8`, esxDOS, ROM print/error paths, dot-command APIs, or divMMC services, re-check any scratch use of printer buffer/system variables.
- Do not mark printer-buffer hijacking as a bug when the project never calls ROM/esxDOS paths that touch it and documents the contract. Mark it as `ROBUSTNESS` if later firmware calls could alias it.
- `FRAMES` or `LD A,R` can be acceptable for cheap visual randomness or timing jitter. It is not acceptable for security, protocol nonces, or deterministic replay unless the weakness is intended.

## divMMC, dot commands, and overlays

- Treat divMMC/esxDOS paging as a bank/firmware boundary. Any assumption that an overlay slot, ROM page, or scratch area remains loaded across RST8/file calls needs proof.
- For dot commands and loaders, ask whether interrupts are masked or routed through firmware while divMMC is paged. Do not assume stock ROM IM1.
- File handles, current drive, errno-like state, and persistent firmware state survive across calls. Audit early exits for leaked handles or half-updated state.
- Overlay-heavy projects with one fixed slot must prove every call into that slot is preceded by the correct load, and every non-local exit preserves the caller's stack level.

## Interrupt and machine-model traps

- `HALT` after `DI` is only a deliberate stop or NMI-wakeup construct. If normal IRQ wakeup is expected, it is a bug.
- `EI` enables maskable interrupts after the following instruction. `EI; RET`, `EI; JP`, and `EI; HALT` are contracts, not ordinary sequencing.
- `LD A,I` and `LD A,R` copy IFF2 into P/V, but if interrupted during the instruction, P/V can report disabled. Do not use this as a sole interrupt-state proof on NMOS/real Spectrum-sensitive code.
- Repeated block instructions can be interrupted between internal iterations. Audit shared buffers and ISR-visible partial state.

## ZX Spectrum Next hazards

Apply only when the target matrix includes the Next. Facts are for core 3.03.03,
and 3.02 can differ. Opcode traps are in the [Z80N reference](../../optimize-z80/references/z80n-next.md),
and clock rules in [Next timing](../../optimize-z80/references/zx-spectrum-models.md#zx-spectrum-next-timing).

- **NextReg selection race.** Port `$243B` holds one global register selection.
  An ISR that selects through `$243B`, including to read a NextReg, can make a
  foreground `$243B`/`$253B` pair access the wrong register. Use `NEXTREG` for
  ISR writes, because it leaves the selection alone. Make any foreground
  select-then-access pair that an ISR can interleave atomic.
- **Hardware IM2 exits.** NextReg `$C0` bit 0 selects hardware IM2: a source
  holds `/INT` until it is acknowledged, and it supplies its own vector. A
  handler that leaves through `RET` or `RETN` keeps its source in service.
  Every lower-priority source then stays blocked for good, so require `RETI`.
- **Pulse-mode sharing.** In pulse mode, one short `/INT` pulse serves every
  source and can be missed. A handler that serves several sources must read
  their status bits. Long handlers should re-enable interrupts early.
- **Stackless NMI.** With NextReg `$C0` bit 3 set, an NMI writes nothing to
  the stack, though SP still drops by 2. The return address goes only to
  NextRegs `$C2`/`$C3`, and only the first `RETN` reads it from there. A `RETI`
  or a manual pop in that handler returns through stale stack bytes.
- **`$7FFD` versus the MMU.** A `$7FFD` write rewrites MMU slots 0, 1, 6 and 7
  (NextRegs `$50`, `$51`, `$56`, `$57`). Any MMU setup written before a later
  `$7FFD` write is lost. Flag ROM or helper paging calls placed between them.
- **Who beats the MMU.** The boot ROM, Multiface, DivMMC and Layer 2 mapping
  override RAM paged into slots 0–1. Only the top 16K is safe from all of
  them. Stacks, ISRs and IM2 vectors below `$C000` need proof that none of
  these overlays can be active.
- **Layer 2 write mapping.** While port `$123B` maps Layer 2 writes, every write
  into the mapped window lands in Layer 2, stack pushes included. An ISR that
  fires in that window with SP inside it corrupts the picture and loses its
  return address.
- **Soft-reset residue.** A soft reset restores the MMU and most video, sound
  and interrupt registers. It keeps the machine type and timing (NextReg `$03`)
  and most peripheral settings. Hardware IM2 mode, the line interrupt and
  NextReg `$68` bit 4 return to defaults. Code that relies on any register's
  power-on value without writing it is a `ROBUSTNESS` finding.
- **Off by default.** TurboSound needs NextReg `$08` bit 1. DAC writes are
  ignored until NextReg `$08` bit 3 is set. The TurboSound chip select also
  sets the pan, and each AY chip keeps its own selected register.
- **SPI and SD.** Each port `$EB` exchange takes 16 T at every speed. An access
  before the exchange ends is lost silently, so two adjacent `OUT (C),r` fail.
  `OTIR`/`INIR` (21 T per byte) and the DMA are safe. A read returns the
  previous exchange's byte and starts a new exchange.
- **UART.** The 512-byte receive buffer fills in about 44 ms at 115,200 baud.
  Flag any poll path that can stop draining for longer. Wi-Fi `+IPD` payloads
  must be counted by length, never searched for delimiters.
- **DMA bus ownership.** Auto-restart in continuous mode never returns the bus.
  The CPU cannot stop it, except through an interrupt the DMA was told to yield
  to. Require burst mode with a prescaler for any auto-restarting transfer.
  The full DMA, Copper and sprite contracts are in the
  [optimize reference](../../optimize-z80/references/next-dma-copper-sprites.md).
- **Audio headroom.** The mixer rests at 1,536, and the jack keeps only 12
  bits. Summed sources reaching 4,096 wrap and crackle on the jack but not on
  HDMI, so an HDMI-only check cannot clear this.

Source: István Novák, *Unraveling the ZX Spectrum Next*, vol. 1, ch. 3–5 and
21–29 (core 3.03.03, 2026), facts paraphrased. Promote a finding only with
project evidence: the code path, NextReg/port writes, and the active core.

## Self-modifying and generated code

- Locate every patch site, generated routine, compiled sprite, opcode overlay, and table-written jump.
- Prove code is in writable RAM, not ROM or a paged-out overlay.
- Prove the patched bytes survive linker relocation, overlay reload, decompression, and divMMC/ROM paging.
- For DI-protected patch windows, prove no called path re-enables interrupts and no NMI-relevant state is left inconsistent.

## Evidence to cite

- `.map`/`.sym`: final addresses for hot symbols and scratch regions.
- `.lst`/generated `.asm`: exact instructions, wait-state-relevant layout, and generated SDCC register use.
- Emulator/hardware run: ZEsarUX/Fuse with contention enabled, breakpoints/watchpoints on `$5b00..$5cff`, overlay slot, stack, RST8, and screen RAM.
