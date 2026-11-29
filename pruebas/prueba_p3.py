# -*- coding: utf-8 -*-
"""
Pruebas de la Práctica 3 (analizador semántico) conectada al léxico y al sintáctico.
Ejecutar desde la carpeta del compilador:   python pruebas/prueba_p3.py

1. prueba1.txt del equipo: debe pasar sin errores (y se muestra el AST decorado).
2. Cada archivo de pruebas/semantico/ se compara con las categorías de error esperadas.
3. Se comprueba que validar() lanza ErrorSemantico, para que main.py detenga la compilación.
"""
import os
import sys
from collections import Counter

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from analizador_lexico import analizar
from analizador_sintactico import parsear
from analizador_semantico import analizar_semantico, validar, ErrorSemantico, reporte, arbol_texto

# Errores esperados en cada archivo: {categoria: cantidad}
ESPERADO = {
    "sem01_correcto.txt": {},
    "sem02_no_declaradas.txt": {"Variable no declarada": 3},
    "sem03_tipos_incompatibles.txt": {"Tipos incompatibles": 4},
    "sem04_alcance.txt": {"Fuera de alcance": 3, "Redeclaracion": 1},
    "sem05_control_flujo.txt": {"Control de flujo": 2, "Tipos incompatibles": 2},
    "sem06_retorno_funciones.txt": {"Retorno de funcion": 4},
    "sem07_division_cero.txt": {"Division por cero": 3},
    "sem08_operandos_no_numericos.txt": {"Operando no numerico": 3, "Tipos incompatibles": 2},
    "sem09_llamadas.txt": {"Llamada a funcion": 3, "Tipos incompatibles": 1},
}


def arbol_de(ruta):
    with open(ruta, encoding="utf-8") as f:
        return parsear(analizar(f.read()).tokens)


def main():
    fallas = 0

    # 1. Programa de ejemplo del equipo
    ruta = os.path.join(RAIZ, "pruebas", "prueba1.txt")
    if os.path.exists(ruta):
        print("=" * 70, "\nprueba1.txt (programa del equipo)\n" + "=" * 70)
        arbol = arbol_de(ruta)
        res = analizar_semantico(arbol)
        print(arbol_texto(arbol))
        print(reporte(res))
        if not res.ok:
            fallas += 1
            print("  ** FALLA: prueba1.txt deberia ser correcto")

    # 2. Casos del semántico
    carpeta = os.path.join(RAIZ, "pruebas", "semantico")
    for nombre, esperado in ESPERADO.items():
        res = analizar_semantico(arbol_de(os.path.join(carpeta, nombre)))
        obtenido = dict(Counter(e.categoria for e in res.errores))
        ok = obtenido == esperado
        fallas += not ok
        print("=" * 70)
        print(f"{nombre}: {'OK' if ok else 'FALLA'}   errores={len(res.errores)}")
        for e in res.errores:
            print("   ", e)
        if not ok:
            print(f"    esperado={esperado}  obtenido={obtenido}")

    # 3. validar() debe lanzar la excepción
    try:
        validar(arbol_de(os.path.join(carpeta, "sem02_no_declaradas.txt")))
        print("validar(): FALLA, no lanzo ErrorSemantico")
        fallas += 1
    except ErrorSemantico as e:
        print("=" * 70, f"\nvalidar(): OK, lanzo ErrorSemantico con {len(e.errores)} errores")

    print("=" * 70)
    print("TODAS LAS PRUEBAS PASARON" if fallas == 0 else f"{fallas} PRUEBA(S) FALLARON")
    return fallas


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
