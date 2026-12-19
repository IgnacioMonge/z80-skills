; Replaces XOR A / SUB C / RET Z in a Classic reader. See LICENSE-zx0.
    assert TRAMAZX_END >= 2 && TRAMAZX_END <= 255
    IF TRAMAZX_END == 255
    ld a,c
    xor $ff             ; zero at EOF, otherwise one's complement of the high byte
    ret z
    inc a               ; negate the high byte
    ELSE
    IFDEF TRAMAZX_SHORT
    IF TRAMAZX_END == 2
    xor a
    dec c               ; the only data high byte is 1
    ret nz
    dec a
    ELSE
    xor a
    sub c
    cp 256-TRAMAZX_END       ; all distances below the marker, no remapping
    ret z
    ENDIF
    ELSE
    ld a,c
    cp TRAMAZX_END
    ret z
    ld a,1
    sbc a,c             ; -C below the marker, -(C-1) above it
    ENDIF
    ENDIF
