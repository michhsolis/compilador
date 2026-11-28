"""Prueba de la Practica 1: lexico + TAC.
Como el sintactico aun no esta integrado, el arbol de prueba se arma a mano."""
import os, sys
# Agrega la carpeta superior ( al path para poder importar los modulos
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from analizador_lexico import analizar, formatear_resultado
from generador_intermedio import GeneradorTAC, Nodo

# Lee el codigo fuente de ejemplo que esta junto a este archivo
ruta = os.path.join(os.path.dirname(__file__), "prueba1.txt")
codigo = open(ruta, encoding="utf-8").read()

print(">>> ANALISIS LEXICO")
res = analizar(codigo)
print(formatear_resultado(res))

# Atajos para escribir el arbol mas corto:
#   I("a") = variable a      C(5) = constante 5      B('+', x, y) = x + y
# Arbol equivalente a prueba1.txt 
I, C, B = (lambda v: Nodo("Id", v)), (lambda v: Nodo("Constante", v)), (lambda o, a, b: Nodo("BinOp", o, [a, b]))
arbol = Nodo("Programa", hijos=[
    Nodo("Funcion", "main", tipo_dato="int", hijos=[
        Nodo("Parametros"),
        Nodo("Bloque", hijos=[
            Nodo("Declaracion", "a", [C(5)], tipo_dato="int"),
            Nodo("Declaracion", "b", [C(3)], tipo_dato="int"),
            Nodo("Declaracion", "c", tipo_dato="int"),
            Nodo("Asignacion", "c", [B('+', I("a"), B('*', I("b"), C(2)))]),
            Nodo("If", hijos=[
                B('&&', B('>', I("c"), C(10)), B('!=', I("a"), C(0))),
                Nodo("Bloque", hijos=[Nodo("Asignacion", "c", [B('-', I("c"), C(1))])]),
                Nodo("Bloque", hijos=[Nodo("Asignacion", "c", [C(0)])]),
            ]),
            Nodo("While", hijos=[
                B('>', I("a"), C(0)),
                Nodo("Bloque", hijos=[Nodo("Asignacion", "a", [B('-', I("a"), C(1))])]),
            ]),
            Nodo("Return", hijos=[I("c")]),
        ]),
    ])
])

# Genera el TAC a partir del arbol y lo muestra en dos formatos
print("\n>>> CODIGO INTERMEDIO (TAC)")
tac = GeneradorTAC().generar(arbol)
print(tac.a_texto())
print("\n>>> CUADRUPLAS")
print(tac.a_cuadruplas_texto())