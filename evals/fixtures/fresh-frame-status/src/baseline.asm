; Baseline: reset a per-frame status byte before processing the next frame.
; Contract: A=0, flags=$44, ($9000)=0; other general-purpose registers unchanged.
; R is excluded: its low bits advance once per M1 fetch and differ by variant.
; Enter via CALL with a valid stack; code and stack are uncontended RAM.
    org $8000
clear_frame_status:
    ld a,0
    or a
    ld ($9000),a
    ret
