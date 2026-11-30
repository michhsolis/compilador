; =====================================================================
; Pseudo-ensamblador generado por el compilador (Practica 4)
; Origen: 79 instrucciones de codigo intermedio (TAC)
; Registro: AX (acumulador y valor de retorno)
; Cada instruccion TAC aparece como comentario sobre su traduccion.
; =====================================================================

.data
    global    int     0
    doble     int     0
    tasa      float   0.0

.text
_start:
    ; codigo global: inicializacion de variables y llamada a main
    ; global = 100
    MOV   global, 100
    ; doble = 3 * 4
    MOV   AX, 3
    MUL   AX, 4
    MOV   doble, AX
    ; tasa = 0.5
    MOV   tasa, 0.5
    CALL  main
    HALT

; ---- funcion resta (2 parametros) ----
resta:
    ; temporales de la funcion: t1
    LOCAL a, int
    LOCAL b, int
    POP   b
    POP   a
    ; t1 = a - b
    MOV   AX, a
    SUB   AX, b
    MOV   t1, AX
    ; return t1
    MOV   AX, t1
    RET
    ; endfunc resta
    RET

; ---- funcion fib (1 parametros) ----
fib:
    ; temporales de la funcion: t2, t3, t4, t5, t6, t7
    LOCAL n, int
    POP   n
    ; t2 = n < 2
    MOV   AX, n
    CMP   AX, 2
    SETLT AX
    MOV   t2, AX
    ; ifFalse t2 goto L1
    CMP   t2, 0
    JE    L1
    ; return n
    MOV   AX, n
    RET
L1:
    ; t3 = n - 1
    MOV   AX, n
    SUB   AX, 1
    MOV   t3, AX
    ; param t3
    PUSH  t3
    ; t4 = call fib, 1
    CALL  fib
    MOV   t4, AX
    ; t5 = n - 2
    MOV   AX, n
    SUB   AX, 2
    MOV   t5, AX
    ; param t5
    PUSH  t5
    ; t6 = call fib, 1
    CALL  fib
    MOV   t6, AX
    ; t7 = t4 + t6
    MOV   AX, t4
    ADD   AX, t6
    MOV   t7, AX
    ; return t7
    MOV   AX, t7
    RET
    ; endfunc fib
    RET

; ---- funcion potencia (2 parametros) ----
potencia:
    ; temporales de la funcion: t8
    LOCAL base, int
    LOCAL expo, int
    POP   expo
    POP   base
    ; decl int r
    LOCAL r, int
    ; r = 1
    MOV   r, 1
L2:
    ; t8 = expo > 0
    MOV   AX, expo
    CMP   AX, 0
    SETGT AX
    MOV   t8, AX
    ; ifFalse t8 goto L3
    CMP   t8, 0
    JE    L3
    ; r = r * base
    MOV   AX, r
    MUL   AX, base
    MOV   r, AX
    ; expo = expo - 1
    MOV   AX, expo
    SUB   AX, 1
    MOV   expo, AX
    ; goto L2
    JMP   L2
L3:
    ; return r
    MOV   AX, r
    RET
    ; endfunc potencia
    RET

; ---- funcion mitad (1 parametros) ----
mitad:
    ; temporales de la funcion: t9
    LOCAL x, int
    POP   x
    ; t9 = x * tasa
    MOV   AX, x
    MUL   AX, tasa
    MOV   t9, AX
    ; return t9
    MOV   AX, t9
    RET
    ; endfunc mitad
    RET

; ---- funcion sumar_global (1 parametros) ----
sumar_global:
    LOCAL v, int
    POP   v
    ; global = global + v
    MOV   AX, global
    ADD   AX, v
    MOV   global, AX
    ; endfunc sumar_global
    RET

; ---- funcion main (0 parametros) ----
main:
    ; temporales de la funcion: t10, t11, t12, t13, t14, t15, t16, t17, t18
    ; param 10
    PUSH  10
    ; param 3
    PUSH  3
    ; t10 = call resta, 2
    CALL  resta
    MOV   t10, AX
    ; param t10
    PUSH  t10
    ; call sumar_global, 1
    CALL  sumar_global
    ; param 2
    PUSH  2
    ; param 5
    PUSH  5
    ; t11 = call potencia, 2
    CALL  potencia
    MOV   t11, AX
    ; param t11
    PUSH  t11
    ; call sumar_global, 1
    CALL  sumar_global
    ; decl float m
    LOCAL m, float
    ; param 11
    PUSH  11
    ; m = call mitad, 1
    CALL  mitad
    MOV   m, AX
    ; decl int ok
    LOCAL ok, int
    ; ok = 0
    MOV   ok, 0
    ; t12 = m > 5.4
    MOV   AX, m
    CMP   AX, 5.4
    SETGT AX
    MOV   t12, AX
    ; t13 = m < 5.6
    MOV   AX, m
    CMP   AX, 5.6
    SETLT AX
    MOV   t13, AX
    ; t14 = t12 && t13
    MOV   AX, t12
    AND   AX, t13
    MOV   t14, AX
    ; ifFalse t14 goto L4
    CMP   t14, 0
    JE    L4
    ; ok = 1
    MOV   ok, 1
L4:
    ; param 10
    PUSH  10
    ; t15 = call fib, 1
    CALL  fib
    MOV   t15, AX
    ; t16 = t15 + global
    MOV   AX, t15
    ADD   AX, global
    MOV   t16, AX
    ; t17 = t16 + ok
    MOV   AX, t16
    ADD   AX, ok
    MOV   t17, AX
    ; t18 = t17 + doble
    MOV   AX, t17
    ADD   AX, doble
    MOV   t18, AX
    ; return t18
    MOV   AX, t18
    RET
    ; endfunc main
    RET
