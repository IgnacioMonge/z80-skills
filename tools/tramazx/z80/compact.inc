; Replaces XOR A / SUB C / RET Z in a Classic reader. See LICENSE-zx0.
    assert TRAMAZX_END >= 2 && TRAMAZX_END <= 255
    IFDEF TRAMAZX_SHORT
    xor a
    sub c
    cp 256-TRAMAZX_END       ; all distances below the marker, no remapping
    ret z
    ELSE
    ld a,c
    cp TRAMAZX_END
    ret z
    ld a,1
    sbc a,c             ; -C below the marker, -(C-1) above it
    ENDIF
