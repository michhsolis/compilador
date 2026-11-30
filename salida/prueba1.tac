func main:  (0 parametros)
    decl int a
    a = 5
    decl int b
    b = 3
    decl int c
    t1 = b * 2
    c = a + t1
    t2 = c > 10
    t3 = a != 0
    t4 = t2 && t3
    ifFalse t4 goto L2
    c = c - 1
    goto L1
L2:
    c = 0
L1:
L3:
    t5 = a > 0
    ifFalse t5 goto L4
    a = a - 1
    goto L3
L4:
    return c
endfunc main
