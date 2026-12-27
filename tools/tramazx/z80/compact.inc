; Replaces XOR A / SUB C / RET Z in a Classic reader. See LICENSE-zx0.
; Needs B = 0. Clears carry: a reader that shifts it in needs SCF after this.
    assert (TRAMAZX_END) >= 2 && (TRAMAZX_END) <= 255
    xor a
    sub c
    cp 256-(TRAMAZX_END)
    ret z
    IFNDEF TRAMAZX_SHORT
    IF (TRAMAZX_END) < 255
    adc a,b             ; codes above the marker are one too high
    ENDIF
    ENDIF
