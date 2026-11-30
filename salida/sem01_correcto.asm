; =====================================================================
; Pseudo-ensamblador generado por el compilador (Practica 4)
; Origen: 88 instrucciones de codigo intermedio (TAC)
; Registro: AX (acumulador y valor de retorno)
; Cada instruccion TAC aparece como comentario sobre su traduccion.
; =====================================================================

.data
    limite    int     0
    factor    float   0.0

.text
_start:
    ; codigo global: inicializacion de variables y llamada a main
    ; limite = 10
    MOV   limite, 10
    ; factor = 1.5
    MOV   factor, 1.5
    CALL  main
    HALT

; ---- funcion factorial (1 parametros) ----
factorial:
    ; temporales de la funcion: t1, t2, t3, t4
    LOCAL n, int
    POP   n
    ; t1 = n <= 1
    MOV   AX, n
    CMP   AX, 1
    SETLE AX
    MOV   t1, AX
    ; ifFalse t1 goto L1
    CMP   t1, 0
    JE    L1
    ; return 1
    MOV   AX, 1
    RET
L1:
    ; t2 = n - 1
    MOV   AX, n
    SUB   AX, 1
    MOV   t2, AX
    ; param t2
    PUSH  t2
    ; t3 = call factorial, 1
    CALL  factorial
    MOV   t3, AX
    ; t4 = n * t3
    MOV   AX, n
    MUL   AX, t3
    MOV   t4, AX
    ; return t4
    MOV   AX, t4
    RET
    ; endfunc factorial
    RET

; ---- funcion promedio (3 parametros) ----
promedio:
    ; temporales de la funcion: t5, t6
    LOCAL a, int
    LOCAL b, int
    LOCAL c, int
    POP   c
    POP   b
    POP   a
    ; decl float suma
    LOCAL suma, float
    ; t5 = a + b
    MOV   AX, a
    ADD   AX, b
    MOV   t5, AX
    ; suma = t5 + c
    MOV   AX, t5
    ADD   AX, c
    MOV   suma, AX
    ; t6 = suma / 3
    MOV   AX, suma
    DIV   AX, 3
    MOV   t6, AX
    ; return t6
    MOV   AX, t6
    RET
    ; endfunc promedio
    RET

; ---- funcion reiniciar (0 parametros) ----
reiniciar:
    ; limite = 0
    MOV   limite, 0
    ; endfunc reiniciar
    RET

; ---- funcion main (0 parametros) ----
main:
    ; temporales de la funcion: t7, t8, t9, t10, t11, t12, t13, t14, t15, t16, t17, t18, t19, t20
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
    ; t7 = b * 2
    MOV   AX, b
    MUL   AX, 2
    MOV   t7, AX
    ; c = a + t7
    MOV   AX, a
    ADD   AX, t7
    MOV   c, AX
    ; t8 = c > 10
    MOV   AX, c
    CMP   AX, 10
    SETGT AX
    MOV   t8, AX
    ; t9 = a != 0
    MOV   AX, a
    CMP   AX, 0
    SETNE AX
    MOV   t9, AX
    ; t10 = t8 && t9
    MOV   AX, t8
    AND   AX, t9
    MOV   t10, AX
    ; ifFalse t10 goto L3
    CMP   t10, 0
    JE    L3
    ; c = c - 1
    MOV   AX, c
    SUB   AX, 1
    MOV   c, AX
    ; goto L2
    JMP   L2
L3:
    ; c = 0
    MOV   c, 0
L2:
L4:
    ; t11 = a > 0
    MOV   AX, a
    CMP   AX, 0
    SETGT AX
    MOV   t11, AX
    ; ifFalse t11 goto L5
    CMP   t11, 0
    JE    L5
    ; a = a - 1
    MOV   AX, a
    SUB   AX, 1
    MOV   a, AX
    ; goto L4
    JMP   L4
L5:
    ; decl int total
    LOCAL total, int
    ; total = 0
    MOV   total, 0
    ; decl int i
    LOCAL i, int
    ; i = 0
    MOV   i, 0
L6:
    ; t12 = i < limite
    MOV   AX, i
    CMP   AX, limite
    SETLT AX
    MOV   t12, AX
    ; ifFalse t12 goto L7
    CMP   t12, 0
    JE    L7
    ; t13 = i % 3
    MOV   AX, i
    MOD   AX, 3
    MOV   t13, AX
    ; total = total + t13
    MOV   AX, total
    ADD   AX, t13
    MOV   total, AX
    ; i = i + 1
    MOV   AX, i
    ADD   AX, 1
    MOV   i, AX
    ; goto L6
    JMP   L6
L7:
    ; decl float p
    LOCAL p, float
    ; param c
    PUSH  c
    ; param b
    PUSH  b
    ; param 4
    PUSH  4
    ; t14 = call promedio, 3
    CALL  promedio
    MOV   t14, AX
    ; p = t14 * factor
    MOV   AX, t14
    MUL   AX, factor
    MOV   p, AX
    ; decl int bits
    LOCAL bits, int
    ; bits = total << 2
    MOV   AX, total
    SHL   AX, 2
    MOV   bits, AX
    ; decl int listo
    LOCAL listo, int
    ; t15 = p < 2.0
    MOV   AX, p
    CMP   AX, 2.0
    SETLT AX
    MOV   t15, AX
    ; t16 = !t15
    MOV   AX, t15
    NOT   AX
    MOV   t16, AX
    ; t17 = bits >= 8
    MOV   AX, bits
    CMP   AX, 8
    SETGE AX
    MOV   t17, AX
    ; listo = t16 || t17
    MOV   AX, t16
    OR    AX, t17
    MOV   listo, AX
    ; decl char letra
    LOCAL letra, char
    ; letra = 'g'
    MOV   letra, 'g'
    ; t18 = letra == 'g'
    MOV   AX, letra
    CMP   AX, 'g'
    SETEQ AX
    MOV   t18, AX
    ; ifFalse t18 goto L8
    CMP   t18, 0
    JE    L8
    ; call reiniciar, 0
    CALL  reiniciar
L8:
    ; param b
    PUSH  b
    ; t19 = call factorial, 1
    CALL  factorial
    MOV   t19, AX
    ; t20 = t19 + bits
    MOV   AX, t19
    ADD   AX, bits
    MOV   t20, AX
    ; return t20
    MOV   AX, t20
    RET
    ; endfunc main
    RET
