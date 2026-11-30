    decl int global
    global = 100
    decl int doble
    doble = 3 * 4
    decl float tasa
    tasa = 0.5
func resta:  (2 parametros)
    formal a
    formal b
    t1 = a - b
    return t1
endfunc resta
func fib:  (1 parametros)
    formal n
    t2 = n < 2
    ifFalse t2 goto L1
    return n
L1:
    t3 = n - 1
    param t3
    t4 = call fib, 1
    t5 = n - 2
    param t5
    t6 = call fib, 1
    t7 = t4 + t6
    return t7
endfunc fib
func potencia:  (2 parametros)
    formal base
    formal expo
    decl int r
    r = 1
L2:
    t8 = expo > 0
    ifFalse t8 goto L3
    r = r * base
    expo = expo - 1
    goto L2
L3:
    return r
endfunc potencia
func mitad:  (1 parametros)
    formal x
    t9 = x * tasa
    return t9
endfunc mitad
func sumar_global:  (1 parametros)
    formal v
    global = global + v
endfunc sumar_global
func main:  (0 parametros)
    param 10
    param 3
    t10 = call resta, 2
    param t10
    call sumar_global, 1
    param 2
    param 5
    t11 = call potencia, 2
    param t11
    call sumar_global, 1
    decl float m
    param 11
    m = call mitad, 1
    decl int ok
    ok = 0
    t12 = m > 5.4
    t13 = m < 5.6
    t14 = t12 && t13
    ifFalse t14 goto L4
    ok = 1
L4:
    param 10
    t15 = call fib, 1
    t16 = t15 + global
    t17 = t16 + ok
    t18 = t17 + doble
    return t18
endfunc main
