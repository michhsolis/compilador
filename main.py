# -*- coding: utf-8 -*-
"""
Punto de entrada del compilador -- integracion general (Poncho)

Conecta TODAS las fases en orden, igual que el diagrama del proyecto:

    codigo fuente
      -> 1) analisis lexico        (Mich)    analizador_lexico.analizar
      -> 2) analisis sintactico    (Zaira)   analizador_sintactico.parsear      -> AST
      -> 3) analisis semantico     (Gill)    analizador_semantico.analizar_semantico
      -> 4) codigo intermedio TAC  (Mich)    generador_intermedio.GeneradorTAC
      -> 5) pseudo-ensamblador     (Poncho)  generador_ensamblador.traducir
      -> 6) ejecucion simulada     (Poncho)  generador_ensamblador.ejecutar

Si una fase detecta errores, el proceso SE DETIENE ahi y no se ejecutan las siguientes.

Uso:
    python main.py                      abre la interfaz grafica
    python main.py programa.txt         compila, muestra TAC y ensamblador, y ejecuta
    python main.py programa.txt -v      ademas muestra tokens, AST y tabla de simbolos
    python main.py programa.txt -t      ademas muestra la traza instruccion por instruccion
    python main.py programa.txt -o x.asm   guarda el ensamblador en otra ruta
    python main.py programa.txt --sin-ejecutar   solo compila (no simula)

Tambien se puede usar desde Python (sin ventanas):
    from main import compilar
    r = compilar(codigo_fuente)
    r.ok, r.tac, r.asm, r.ejecucion, r.fase_error, r.errores
"""

import argparse
import os
import sys

from analizador_lexico import analizar
from analizador_sintactico import parsear, ErrorSintactico
from analizador_semantico import (analizar_semantico, reporte as reporte_semantico,
                                  arbol_texto, tabla_texto)
from generador_intermedio import GeneradorTAC, ErrorGeneracion
from generador_ensamblador import (traducir, ejecutar, ErrorEnsamblador, ErrorEjecucion)

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA_SALIDA = os.path.join(AQUI, "salida")


# =============================================================================
# 1) EL PIPELINE (sin impresiones: devuelve todo lo que produjo cada fase)
# =============================================================================
class ResultadoCompilacion:
    """Guarda la salida de cada fase. Lo que no se alcanzo a producir queda en None."""
    def __init__(self):
        self.lexico = None        # ResultadoLexico (tokens, errores, conteo)
        self.arbol = None         # AST (Nodo 'Programa')
        self.semantico = None     # ResultadoSemantico (tabla de simbolos, errores)
        self.tac = None           # TAC (codigo intermedio)
        self.asm = None           # Ensamblado (pseudo-ensamblador)
        self.ejecucion = None     # ResultadoEjecucion (simulacion)
        self.fase_error = None    # 'lexico' | 'sintactico' | 'semantico' | 'generacion' |
                                  # 'ensamblado' | 'ejecucion'  (None = todo bien)
        self.errores = []         # mensajes de la fase que fallo

    @property
    def ok(self):
        return self.fase_error is None


def compilar(codigo, ejecutar_programa=True, traza=False):
    """Corre el compilador completo sobre un texto fuente y regresa un ResultadoCompilacion."""
    r = ResultadoCompilacion()

    # 1) Lexico ---------------------------------------------------------------
    r.lexico = analizar(codigo)
    if r.lexico.errores:
        return _fallo(r, "lexico", r.lexico.errores)

    # 2) Sintactico -----------------------------------------------------------
    try:
        r.arbol = parsear(r.lexico.tokens)
    except ErrorSintactico as e:
        return _fallo(r, "sintactico", e.errores)

    # 3) Semantico (si hay errores NO se genera codigo) ------------------------
    r.semantico = analizar_semantico(r.arbol)
    if not r.semantico.ok:
        return _fallo(r, "semantico", r.semantico.errores)

    # 4) Codigo intermedio ----------------------------------------------------
    try:
        r.tac = GeneradorTAC().generar(r.arbol)
    except ErrorGeneracion as e:
        return _fallo(r, "generacion", [str(e)])

    # 5) Pseudo-ensamblador ---------------------------------------------------
    try:
        r.asm = traducir(r.tac)
    except ErrorEnsamblador as e:
        return _fallo(r, "ensamblado", [str(e)])

    # 6) Ejecucion simulada (opcional) ----------------------------------------
    if ejecutar_programa:
        try:
            r.ejecucion = ejecutar(r.asm, traza=traza)
        except ErrorEjecucion as e:
            return _fallo(r, "ejecucion", [f"Error en tiempo de ejecucion: {e}"])
    return r


def _fallo(r, fase, errores):
    r.fase_error, r.errores = fase, [str(e) for e in errores]
    return r


# =============================================================================
# 2) SALIDA EN CONSOLA
# =============================================================================
_NOMBRE_FASE = {"lexico": "analisis lexico", "sintactico": "analisis sintactico",
                "semantico": "analisis semantico", "generacion": "codigo intermedio",
                "ensamblado": "traduccion a ensamblador", "ejecucion": "ejecucion"}


def _titulo(texto):
    print("\n" + "=" * 70 + f"\n {texto}\n" + "=" * 70)


def _imprimir(r, verbose, traza):
    if verbose and r.lexico:
        _titulo("1) ANALISIS LEXICO")
        for i, t in enumerate(r.lexico.tokens, 1):
            print(f"{i:>4}  {t}")
        print(f"\nTotal de tokens: {r.lexico.total_tokens} | Errores: {r.lexico.total_errores}")
    if verbose and r.arbol:
        _titulo("2) ANALISIS SINTACTICO (AST)")
        print(arbol_texto(r.arbol))
    if verbose and r.semantico:
        _titulo("3) ANALISIS SEMANTICO")
        print(reporte_semantico(r.semantico))
    if r.tac:
        _titulo("4) CODIGO INTERMEDIO (TAC)")
        print(r.tac.a_texto())
        if verbose:
            print("\n--- Cuadruplas ---\n" + r.tac.a_cuadruplas_texto())
    if r.asm:
        _titulo("5) PSEUDO-ENSAMBLADOR")
        print(r.asm.a_texto())
    if r.ejecucion:
        _titulo("6) EJECUCION (simulador)")
        if traza:
            print("\n".join(r.ejecucion.traza) + "\n")
        print(r.ejecucion.a_texto())


def _guardar(r, ruta_fuente, ruta_asm):
    """Guarda el TAC y el ensamblador. Regresa las rutas escritas."""
    nombre = os.path.splitext(os.path.basename(ruta_fuente))[0]
    if ruta_asm is None:
        os.makedirs(CARPETA_SALIDA, exist_ok=True)
        ruta_asm = os.path.join(CARPETA_SALIDA, nombre + ".asm")
    base = os.path.splitext(ruta_asm)[0]
    carpeta = os.path.dirname(os.path.abspath(ruta_asm))
    os.makedirs(carpeta, exist_ok=True)
    r.asm.guardar(ruta_asm)
    with open(base + ".tac", "w", encoding="utf-8") as f:
        f.write(r.tac.a_texto() + "\n")
    return [base + ".tac", ruta_asm]


def _abrir_interfaz():
    from Interfaz import Interfaz          # se importa aqui: asi main.py funciona sin tkinter
    Interfaz().mainloop()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compilador: lexico, sintactico, semantico, TAC y ensamblador.")
    ap.add_argument("archivo", nargs="?", help="programa fuente (si se omite, abre la interfaz grafica)")
    ap.add_argument("-o", "--salida", help="ruta del .asm (por defecto salida/<nombre>.asm)")
    ap.add_argument("-v", "--verbose", action="store_true", help="muestra tokens, AST y tabla de simbolos")
    ap.add_argument("-t", "--traza", action="store_true", help="muestra la ejecucion paso a paso")
    ap.add_argument("--sin-ejecutar", action="store_true", help="solo compila, no simula")
    ap.add_argument("--no-guardar", action="store_true", help="no escribe archivos de salida")
    ap.add_argument("--gui", action="store_true", help="abre la interfaz grafica")
    args = ap.parse_args(argv)

    if args.gui or not args.archivo:
        _abrir_interfaz()
        return 0

    try:
        with open(args.archivo, encoding="utf-8") as f:
            codigo = f.read()
    except OSError as e:
        print(f"No se pudo abrir '{args.archivo}': {e}")
        return 2

    r = compilar(codigo, ejecutar_programa=not args.sin_ejecutar, traza=args.traza)
    _imprimir(r, args.verbose, args.traza)

    if r.asm and not args.no_guardar:
        print("\nArchivos generados:")
        for ruta in _guardar(r, args.archivo, args.salida):
            print("  " + os.path.relpath(ruta))

    if not r.ok:
        _titulo(f"ERRORES EN {_NOMBRE_FASE[r.fase_error].upper()}: la compilacion se detuvo")
        print("\n".join(r.errores))
        return 1
    print("\nCompilacion exitosa.")
    return 0


if __name__ == "__main__":
    try:                                       # acentos y simbolos bien en la consola de Windows
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    sys.exit(main())
