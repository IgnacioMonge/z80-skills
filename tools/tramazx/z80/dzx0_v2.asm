; ZX0 v2 standard forward decoder by Einar Saukas and Urusergi (68 bytes).
; Copyright (c) 2021, Einar Saukas. BSD-3-Clause, see LICENSE-zx0.
; HL = trusted stream, DE = destination. Both return just past the data.
; Clobbers AF, BC. Uses 4 stack bytes beyond the return address.

dzx0_v2:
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
    pop bc
    ld c,$fe            ; inverted high part, including leading bit
    call .elias_loop
    inc c
    ret z               ; 256 marks the end
    ld b,c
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
    rl b
    jr .elias_loop
