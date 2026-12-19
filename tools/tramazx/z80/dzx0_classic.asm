; ZX0 Classic v1 standard forward decoder by Einar Saukas (69 bytes).
; Copyright (c) 2021, Einar Saukas. BSD-3-Clause, see LICENSE-zx0.
; HL = trusted stream, DE = destination. Both return just past the data.
; Clobbers AF, BC, AF'. Uses 4 stack bytes beyond the return address.
; DEFINE TRAMAZX_END N for --compact N (73 bytes, 71 for N=255).
; DEFINE TRAMAZX_SHORT only if every block passed --compact N --short (69 bytes, 68 for N=2).
; A dictionary, if used, must end immediately before DE.

    IFDEF TRAMAZX_SHORT
    IFNDEF TRAMAZX_END
    assert 0, Short reader requires TRAMAZX_END
    ENDIF
    ENDIF
    IFDEF TRAMAZX_END
tramazx_compact:
    ELSE
dzx0_classic:
    ENDIF
    ld bc,$ffff         ; initial offset = -1
    push bc
    inc bc
    ld a,$80
.literals:
    call .elias
    ldir
    add a,a
    jr c,.new_offset
    call .elias         ; reuse last offset
.copy:
    ex (sp),hl
    push hl
    add hl,de
    ldir
    pop hl
    ex (sp),hl
    add a,a
    jr nc,.literals
.new_offset:
    call .elias
    ex af,af'
    pop af
    IFDEF TRAMAZX_END
    include "compact.inc"
    ELSE
    xor a
    sub c               ; negate high part
    ret z               ; 256 marks the end
    ENDIF
    ld b,a
    ex af,af'
    ld c,(hl)
    inc hl
    rr b
    rr c                ; bit 0 starts the length
    push bc
    ld bc,1
    call nc,.backtrack
    inc bc
    jr .copy
.elias:
    inc c
.elias_loop:
    add a,a
    jr nz,.skip
    ld a,(hl)
    inc hl
    rla
.skip:
    ret c
.backtrack:
    add a,a
    rl c
    IFNDEF TRAMAZX_SHORT
    rl b
    ENDIF
    jr .elias_loop
