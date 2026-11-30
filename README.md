# Compilador — Proyecto final

Equipo: **Mich · Zaira · Gill · Poncho**

Compilador de un lenguaje tipo C (`int`, `float`, `char`, `string`, `void`; funciones, `if/else`,
`while`, `for`, operadores aritméticos, lógicos, relacionales y de desplazamiento) que va desde el
código fuente hasta un **pseudo-ensamblador** que además se puede **ejecutar en un simulador**.

## Cómo se usa

```bash
python main.py                          # abre la interfaz gráfica
python main.py pruebas/prueba1.txt      # compila por consola: TAC + ensamblador + ejecución
python main.py pruebas/prueba1.txt -v   # además: tokens, AST y tabla de símbolos
python main.py pruebas/prueba1.txt -t   # además: traza de la ejecución instrucción por instrucción
python main.py programa.txt -o x.asm    # guarda el ensamblador en otra ruta
python main.py programa.txt --sin-ejecutar
```

Por consola se generan `salida/<nombre>.tac` y `salida/<nombre>.asm`.
En la interfaz gráfica: botones **Generar ASM**, **Ejecutar** y **Guardar ASM**
(pestañas *Ensamblador (ASM)* y *Ejecución*).

Desde Python, sin ventanas:

```python
from main import compilar
r = compilar(codigo_fuente)
r.ok, r.tac, r.asm, r.ejecucion        # salida de cada fase
r.fase_error, r.errores                # si alguna fase falla, el proceso se detiene ahí
```

## Flujo del compilador

```
 código fuente
      │
      ▼
 [1] analizador_lexico.py        (Mich)    →  tokens (lexema, categoría, línea, columna)
      ▼
 [2] analizador_sintactico.py    (Zaira)   →  AST
      ▼
 [3] analizador_semantico.py     (Gill)    →  AST validado + tabla de símbolos
      ▼                                        (con errores NO continúa)
 [4] generador_intermedio.py     (Mich)    →  TAC (código de tres direcciones)
      ▼
 [5] generador_ensamblador.py    (Poncho)  →  pseudo-ensamblador (.asm)
      ▼
 [6] generador_ensamblador.py    (Poncho)  →  ejecución en el simulador
```

`main.py` (Poncho) conecta las seis fases y detiene el proceso en la primera que reporte errores.

## Máquina objetivo (pseudo-ensamblador)

Un registro acumulador `AX` (también lleva el valor de retorno), memoria direccionada por nombre,
pila de argumentos (`PUSH`/`POP`) y pila de llamadas (`CALL`/`RET`). Cada llamada crea un marco con
sus variables locales, por lo que la **recursividad funciona**. `int` se comporta como 32 bits y la
división entera trunca como en C.

| Grupo | Instrucciones |
|---|---|
| Datos | `MOV d, s` · `PUSH s` · `POP d` · `LOCAL v, tipo` |
| Aritmética | `ADD SUB MUL DIV MOD SHL SHR` (`op AX, s`) · `NEG AX` |
| Lógica | `AND OR` (`op AX, s`) · `NOT AX` (resultado 1 ó 0) |
| Comparación | `CMP a, b` y `SETLT SETLE SETGT SETGE SETEQ SETNE d` |
| Saltos | `JMP L` · `JE L` · `JNE L` |
| Funciones | `CALL f` · `RET` · `HALT` · `NOP` |

### Correspondencia TAC → ensamblador

Nombres de operación exactamente como los emite `generador_intermedio.py`.

| TAC | Ensamblador |
|---|---|
| `ASSIGN` (`r = a`) | `MOV r, a` |
| `ADD SUB MUL DIV MOD SHL SHR AND OR` (`r = a op b`) | `MOV AX, a` · `op AX, b` · `MOV r, AX` |
| `LT LE GT GE EQ NE` | `MOV AX, a` · `CMP AX, b` · `SETcc AX` · `MOV r, AX` |
| `NEG NOT` | `MOV AX, a` · `NEG/NOT AX` · `MOV r, AX` |
| `LABEL` / `GOTO` | `L1:` / `JMP L1` |
| `IF_FALSE a L` / `IF_TRUE a L` | `CMP a, 0` · `JE L` / `JNE L` |
| `PARAM a` | `PUSH a` |
| `CALL f, n, r` | `CALL f` · `MOV r, AX` |
| `RETURN a` | `MOV AX, a` · `RET` |
| `FUNC_BEGIN` + `FORMAL`s | `f:` · `LOCAL p, tipo` · `POP p` (en orden inverso) |
| `FUNC_END` | `RET` |
| `DECL` | `LOCAL v, tipo` (en función) o sección `.data` (global) |

Convenciones: los argumentos se apilan con `PUSH` y **la función llamada los desapila**;
el código global (inicialización de variables) va en `_start`, que llama a `main` y termina con `HALT`.

## Ejemplo completo (`pruebas/prueba1.txt`)

Código fuente:

```c
int main() {
    int a = 5;
    int b = 3;
    int c;
    c = a + b * 2;
    if (c > 10 && a != 0) { c = c - 1; } else { c = 0; }
    while (a > 0) { a = a - 1; }
    return c;
}
```

Fragmento del TAC y su traducción (completo en `salida/prueba1.tac` y `salida/prueba1.asm`):

```
TAC                      ASM
t1 = b * 2              MOV AX, b / MUL AX, 2 / MOV t1, AX
c = a + t1              MOV AX, a / ADD AX, t1 / MOV c, AX
t2 = c > 10             MOV AX, c / CMP AX, 10 / SETGT AX / MOV t2, AX
ifFalse t4 goto L2      CMP t4, 0 / JE L2
return c                MOV AX, c / RET
```

Resultado de la simulación: `main` devuelve **10** (`a=0, b=3, c=10`).

## Pruebas

```bash
python pruebas/prueba_p1.py     # práctica 1
python pruebas/prueba_p2.py     # práctica 2
python pruebas/prueba_p3.py     # práctica 3
python pruebas/prueba_p4.py     # práctica 4: extremo a extremo + ensamblador
```

`prueba_p4.py` ejecuta programas de `pruebas/` y de `pruebas/ensamblador/` y compara el resultado
con el que da **gcc** al compilar el mismo código (los valores esperados salen de ahí).
También comprueba que cada fase con errores detiene el proceso.

## Limitaciones conocidas

* El lenguaje no tiene entrada/salida: el resultado observable es el valor que devuelve `main`
  (y las variables finales que muestra el simulador).
* El TAC no distingue bloques: si una variable interna **oculta** a otra del mismo nombre en un bloque
  anidado y la externa se usa después, ambas comparten el nombre. Redeclarar el mismo nombre en bloques
  consecutivos (p. ej. dos `for (int i ...)`) sí funciona.
* `FUNC_BEGIN` no incluye el tipo de retorno: una función `float` que retorna una expresión entera
  entrega un entero, y se convierte a `float` al guardarse en una variable `float`.
* La división entre cero con variables se detecta al ejecutar (el semántico solo detecta la constante `0`).

## Participación — Poncho (Práctica 4 e integración)

* **Módulo atendido:** traducción TAC → ensamblador e integración general.
* **Archivos aportados:** `generador_ensamblador.py` (traductor + simulador), `main.py` (punto de entrada),
  `pruebas/prueba_p4.py`, `pruebas/ensamblador/*`, `salida/*`, este README.
* **Cambios en código de otros:** únicamente `Interfaz.py` (botones *Generar ASM*, *Ejecutar* y *Guardar ASM*,
  dos pestañas nuevas al final, y `generar_tac` ahora guarda el TAC en `self.tac`). No se modificó ninguna otra fase.
* **Pruebas:** 6 programas completos verificados contra gcc, 4 tipos de error detenidos en su fase,
  recarga del `.asm` desde texto, protección contra ciclos y recursión infinitos.
* **Coordinación:** con Mich (formato TAC: nombres de operación, temporales `tN`, etiquetas `LN`) y con
  Zaira y Gill (orden y contrato de las fases en `main.py`).
