    decl int limite
    limite = 10
    decl float factor
    factor = 1.5
func factorial:  (1 parametros)
    formal n
    t1 = n <= 1
    ifFalse t1 goto L1
    return 1
L1:
    t2 = n - 1
    param t2
    t3 = call factorial, 1
    t4 = n * t3
    return t4
endfunc factorial
func promedio:  (3 parametros)
    formal a
    formal b
    formal c
    decl float suma
    t5 = a + b
    suma = t5 + c
    t6 = suma / 3
    return t6
endfunc promedio
func reiniciar:  (0 parametros)
    limite = 0
endfunc reiniciar
func main:  (0 parametros)
    decl int a
    a = 5
    decl int b
    b = 3
    decl int c
    t7 = b * 2
    c = a + t7
    t8 = c > 10
    t9 = a != 0
    t10 = t8 && t9
    ifFalse t10 goto L3
    c = c - 1
    goto L2
L3:
    c = 0
L2:
L4:
    t11 = a > 0
    ifFalse t11 goto L5
    a = a - 1
    goto L4
L5:
    decl int total
    total = 0
    decl int i
    i = 0
L6:
    t12 = i < limite
    ifFalse t12 goto L7
    t13 = i % 3
    total = total + t13
    i = i + 1
    goto L6
L7:
    decl float p
    param c
    param b
    param 4
    t14 = call promedio, 3
    p = t14 * factor
    decl int bits
    bits = total << 2
    decl int listo
    t15 = p < 2.0
    t16 = !t15
    t17 = bits >= 8
    listo = t16 || t17
    decl char letra
    letra = 'g'
    t18 = letra == 'g'
    ifFalse t18 goto L8
    call reiniciar, 0
L8:
    param b
    t19 = call factorial, 1
    t20 = t19 + bits
    return t20
endfunc main
