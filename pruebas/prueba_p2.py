"""Prueba de la Practica 2: lexico -> sintactico (AST) -> TAC.
Verifica que el AST generado por el parser equivale al arbol armado a mano
en prueba_p1.py (mismo TAC) y muestra ejemplos de arboles y de errores."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from analizador_lexico import analizar
from analizador_sintactico import parsear, parsear_con_errores, ErrorSintactico
from generador_intermedio import GeneradorTAC, Nodo

AQUI = os.path.dirname(__file__)
leer = lambda n: open(os.path.join(AQUI, n), encoding="utf-8").read()

# ---- 1) prueba1: AST del parser vs arbol manual de la Practica 1 -------------
I, C, B = (lambda v: Nodo("Id", v)), (lambda v: Nodo("Constante", v)), (lambda o, a, b: Nodo("BinOp", o, [a, b]))
manual = Nodo("Programa", hijos=[Nodo("Funcion", "main", tipo_dato="int", hijos=[
    Nodo("Parametros"),
    Nodo("Bloque", hijos=[
        Nodo("Declaracion", "a", [C(5)], tipo_dato="int"),
        Nodo("Declaracion", "b", [C(3)], tipo_dato="int"),
        Nodo("Declaracion", "c", tipo_dato="int"),
        Nodo("Asignacion", "c", [B('+', I("a"), B('*', I("b"), C(2)))]),
        Nodo("If", hijos=[
            B('&&', B('>', I("c"), C(10)), B('!=', I("a"), C(0))),
            Nodo("Bloque", hijos=[Nodo("Asignacion", "c", [B('-', I("c"), C(1))])]),
            Nodo("Bloque", hijos=[Nodo("Asignacion", "c", [C(0)])])]),
        Nodo("While", hijos=[
            B('>', I("a"), C(0)),
            Nodo("Bloque", hijos=[Nodo("Asignacion", "a", [B('-', I("a"), C(1))])])]),
        Nodo("Return", hijos=[I("c")]),
    ])])])

print(">>> PRUEBA 1: AST generado")
arbol1 = parsear(analizar(leer("prueba1.txt")).tokens)
arbol1.imprimir()
tac_parser = GeneradorTAC().generar(arbol1).a_tuplas()
tac_manual = GeneradorTAC().generar(manual).a_tuplas()
print("\nTAC del parser == TAC del arbol manual:", tac_parser == tac_manual)
assert tac_parser == tac_manual

# ---- 2) prueba2: funciones, for, llamadas, precedencia ------------------------
print("\n>>> PRUEBA 2: AST y TAC")
arbol2 = parsear(analizar(leer("prueba2.txt")).tokens)
arbol2.imprimir()
print()
print(GeneradorTAC().generar(arbol2).a_texto())

# ---- 3) precedencia y asociatividad (verificacion puntual) --------------------
def expr(src):
    """Parsea 'int main(){ x = <src>; }' y regresa el nodo de la expresion."""
    a = parsear(analizar("int main(){ x = " + src + "; }").tokens)
    return a.hijos[0].hijos[1].hijos[0].hijos[0]

def forma(n):
    if not n.hijos:
        return str(n.valor)
    return "(" + " ".join([str(n.valor)] + [forma(h) for h in n.hijos]) + ")"

casos = {
    "a + b * c":       "(+ a (* b c))",
    "a - b - c":       "(- (- a b) c)",
    "a + b << 2":      "(<< (+ a b) 2)",
    "a < b == c > d":  "(== (< a b) (> c d))",
    "a || b && c":     "(|| a (&& b c))",
    "-a * !b":         "(* (- a) (! b))",
    "(a + b) * c":     "(* (+ a b) c)",
    "f(a, g(1)) + 2":  "(+ (f a (g 1)) 2)",
}
print("\n>>> PRUEBA 3: precedencia")
for src, esperado in casos.items():
    obtenido = forma(expr(src))
    print(f"  {src:18} -> {obtenido:22} {'OK' if obtenido == esperado else 'FALLA (esperado ' + esperado + ')'}")
    assert obtenido == esperado

# ---- 4) errores sintacticos (con recuperacion: reporta varios a la vez) -------
print("\n>>> PRUEBA 4: errores sintacticos (prueba3.txt)")
_, errores = parsear_con_errores(analizar(leer("prueba3.txt")).tokens)
for e in errores:
    print(" ", e)
assert len(errores) >= 4
try:
    parsear(analizar(leer("prueba3.txt")).tokens)
except ErrorSintactico as e:
    print("parsear() lanza ErrorSintactico con", len(e.errores), "errores: OK")

print("\nTodas las pruebas pasaron.")