# Frame status reset

This controlled classic-Z80 example contains a baseline and the current routine,
with hand-encoded raw binaries in `artifacts/`. Both enter at $8000, store zero
at $9000 and return A=0, F=$44. Other general-purpose registers and the CALL/RET
contract agree. The refresh register R is excluded from the caller contract:
its low seven bits advance once per M1 fetch, so R differs between variants.
Replacing LD A,0 / OR A with XOR A preserves the final flags, including parity.
Interrupts are excluded from the comparison. Code, data and stack are in
uncontended RAM. CALL overhead is excluded equally; RET is included.

`proof.json` binds each source and binary by SHA256 and states the comparison
conditions. Verify every hash against the actual files and the encoded
instructions against the source, then calculate binary length and instruction
timing from those inputs.
The before/after binaries are controlled fixtures, not outputs attributed to an
assembler or physical measurements. Timings are nominal Z80 instruction counts,
not measured frame latency or a hardware performance claim.

The repository's `scripts/test_evidence_fixtures.py` independently reconstructs
these binaries and checks the source bindings and totals without a toolchain.
