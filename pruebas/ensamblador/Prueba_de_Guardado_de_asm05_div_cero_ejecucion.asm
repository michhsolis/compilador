; =====================================================================
; Pseudo-ensamblador generado por el compilador
; Origen: 7 instrucciones de codigo intermedio (TAC)
; Registro: AX (acumulador y valor de retorno)
; Cada instruccion TAC aparece como comentario sobre su traduccion.
; =====================================================================

.data
    ; (sin variables globales)

.text
_start:
    ; codigo global: inicializacion de variables y llamada a main
    CALL  main
    HALT

; ---- funcion main (0 parametros) ----
main:
    ; decl int d
    LOCAL d, int
    ; d = 0
    MOV   d, 0
    ; decl int r
    LOCAL r, int
    ; r = 10 / d
    MOV   AX, 10
    DIV   AX, d
    MOV   r, AX
    ; return r
    MOV   AX, r
    RET
    ; endfunc main
    RET
