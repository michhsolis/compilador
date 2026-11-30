# -*- coding: utf-8 -*-
"""
Pruebas de la Practica 4 (TAC -> pseudo-ensamblador) y de la integracion completa.
Ejecutar desde cualquier lado:   python pruebas/prueba_p4.py

1. Extremo a extremo: codigo fuente -> lexico -> sintactico -> semantico -> TAC -> ASM -> ejecucion.
   Los valores esperados se calcularon compilando los MISMOS programas con gcc (C), asi que
   comprueban que el ensamblador conserva la semantica del programa original.
2. El proceso se detiene en la fase que falla (lexico, sintactico, semantico, ejecucion).
3. El .asm guardado como texto se puede volver a cargar y ejecutar igual.
4. El traductor acepta el TAC como lista de tuplas (formato acordado con Mich).
5. Protecciones del simulador: ciclo infinito y recursividad infinita.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))

from main import compilar
from generador_ensamblador import (traducir, ejecutar, ErrorEjecucion, ErrorEnsamblador)

fallos = 0


def comprobar(nombre, condicion, detalle=""):
    global fallos
    print(("  [OK]    " if condicion else "  [FALLO] ") + nombre + (f"  -> {detalle}" if detalle and not condicion else ""))
    if not condicion:
        fallos += 1


def leer(ruta):
    with open(os.path.join(AQUI, ruta), encoding="utf-8") as f:
        return f.read()


# ---- 1) Extremo a extremo: valor de retorno de main (verificado con gcc) -------------------
print("1) Programas completos (valor esperado = resultado de compilar el mismo codigo con gcc)")
ESPERADOS = {
    "prueba1.txt": 10,
    "semantico/sem01_correcto.txt": 42,
    "ensamblador/asm01_aritmetica.txt": 859,
    "ensamblador/asm02_logicos.txt": 1123,
    "ensamblador/asm03_control.txt": 161,
    "ensamblador/asm04_funciones.txt": 207,
}
for archivo, esperado in ESPERADOS.items():
    r = compilar(leer(archivo))
    obtenido = r.ejecucion.valor_retorno if r.ok else r.errores
    comprobar(f"{archivo}: main devuelve {esperado}", r.ok and obtenido == esperado, f"obtenido {obtenido}")

# ---- 2) El proceso se detiene en la fase que falla ---------------------------------------------
print("\n2) Las fases con errores detienen la compilacion")
CASOS = [
    ("lexico", "int main() { int x = 3 @ 2; return x; }"),
    ("sintactico", leer("prueba3.txt")),
    ("semantico", leer("semantico/sem02_no_declaradas.txt")),
    ("ejecucion", leer("ensamblador/asm05_div_cero_ejecucion.txt")),
]
for fase, codigo in CASOS:
    r = compilar(codigo)
    comprobar(f"error en fase '{fase}'", r.fase_error == fase, f"fase_error={r.fase_error}")
    if fase in ("lexico", "sintactico", "semantico"):
        comprobar(f"  ...y NO se genero TAC ni ensamblador", r.tac is None and r.asm is None)
    else:
        comprobar(f"  ...pero el ensamblador SI se genero (el error fue al ejecutar)", r.asm is not None)

# ---- 3) Guardar y recargar el .asm ---------------------------------------------------------------
print("\n3) El archivo .asm es autosuficiente (se puede cargar y ejecutar desde texto)")
r = compilar(leer("ensamblador/asm04_funciones.txt"))
texto = r.asm.a_texto()
comprobar("ejecutar desde el texto da el mismo resultado", ejecutar(texto).valor_retorno == 207)
comprobar("el texto incluye cada instruccion TAC como comentario", "; t1 = " in texto or "; return" in texto)
comprobar("variables globales en seccion .data", ".data" in texto and "global" in texto)

# ---- 4) Contrato con Mich: TAC como lista de tuplas -------------------------------------------------
print("\n4) El traductor acepta el TAC en formato de tuplas (op, arg1, arg2, res)")
tuplas = [("FUNC_BEGIN", "main", 0, None), ("ADD", "2", "3", "t1"), ("MUL", "t1", "4", "t2"),
          ("RETURN", "t2", None, None), ("FUNC_END", "main", None, None)]
comprobar("(2 + 3) * 4 = 20", ejecutar(traducir(tuplas)).valor_retorno == 20)
try:
    traducir([("FUNC_BEGIN", "main", 0, None), ("XYZ", "a", "b", "c"), ("FUNC_END", "main", None, None)])
    comprobar("operacion TAC desconocida lanza ErrorEnsamblador", False)
except ErrorEnsamblador:
    comprobar("operacion TAC desconocida lanza ErrorEnsamblador", True)

# ---- 5) Protecciones del simulador ---------------------------------------------------------------------------
print("\n5) Protecciones del simulador")
r = compilar("int main() { int x = 0; while (1) { x = x + 1; } return x; }", ejecutar_programa=False)
try:
    ejecutar(r.asm, max_pasos=5000)
    comprobar("ciclo infinito se detiene", False)
except ErrorEjecucion as e:
    comprobar("ciclo infinito se detiene", "limite" in str(e))
r = compilar("int f(int n) { return f(n + 1); } int main() { return f(0); }", ejecutar_programa=False)
try:
    ejecutar(r.asm)
    comprobar("recursividad infinita se detiene", False)
except ErrorEjecucion as e:
    comprobar("recursividad infinita se detiene", "pila" in str(e))

print("\n" + ("TODAS LAS PRUEBAS PASARON" if fallos == 0 else f"{fallos} PRUEBA(S) FALLARON"))
sys.exit(1 if fallos else 0)
