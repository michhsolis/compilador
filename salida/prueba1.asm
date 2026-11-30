; =====================================================================
; Pseudo-ensamblador generado por el compilador (Practica 4)
; Origen: 25 instrucciones de codigo intermedio (TAC)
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
    ; temporales de la funcion: t1, t2, t3, t4, t5
    ; decl int a
    LOCAL a, int
    ; a = 5
    MOV   a, 5
    ; decl int b
    LOCAL b, int
    ; b = 3
    MOV   b, 3
    ; decl int c
    LOCAL c, int
    ; t1 = b * 2
    MOV   AX, b
    MUL   AX, 2
    MOV   t1, AX
    ; c = a + t1
    MOV   AX, a
    ADD   AX, t1
    MOV   c, AX
    ; t2 = c > 10
    MOV   AX, c
    CMP   AX, 10
    SETGT AX
    MOV   t2, AX
    ; t3 = a != 0
    MOV   AX, a
    CMP   AX, 0
    SETNE AX
    MOV   t3, AX
    ; t4 = t2 && t3
    MOV   AX, t2
    AND   AX, t3
    MOV   t4, AX
    ; ifFalse t4 goto L2
    CMP   t4, 0
    JE    L2
    ; c = c - 1
    MOV   AX, c
    SUB   AX, 1
    MOV   c, AX
    ; goto L1
    JMP   L1
L2:
    ; c = 0
    MOV   c, 0
L1:
L3:
    ; t5 = a > 0
    MOV   AX, a
    CMP   AX, 0
    SETGT AX
    MOV   t5, AX
    ; ifFalse t5 goto L4
    CMP   t5, 0
    JE    L4
    ; a = a - 1
    MOV   AX, a
    SUB   AX, 1
    MOV   a, AX
    ; goto L3
    JMP   L3
L4:
    ; return c
    MOV   AX, c
    RET
    ; endfunc main
    RET
