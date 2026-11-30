# -*- coding: utf-8 -*-
"""
Generador de pseudo-ensamblador y simulador -- Practica 4 (Poncho)

Entrada : el TAC que produce generador_intermedio.GeneradorTAC (Mich).
Salida  : un programa en pseudo-ensamblador (texto legible) y, ademas, un
          simulador que lo EJECUTA para comprobar que conserva la semantica.

Uso desde main.py / Interfaz.py:

    from generador_ensamblador import traducir, ejecutar

    asm = traducir(tac)          # -> Ensamblado   (asm.a_texto() es el archivo .asm)
    res = ejecutar(asm)          # -> ResultadoEjecucion (valor de retorno de main)

-----------------------------------------------------------------------------
MAQUINA OBJETIVO (pseudo-ensamblador acordado para el proyecto)
-----------------------------------------------------------------------------
  * Un registro acumulador AX (tambien lleva el valor de retorno de las funciones).
  * Memoria con nombre: cada variable/temporal se direcciona por su nombre.
  * Una pila de argumentos (PUSH/POP) y una pila de llamadas (CALL/RET).
  * Cada llamada a funcion crea un marco nuevo con sus variables locales,
    por eso la recursividad funciona.
  * Banderas: CMP guarda los dos valores comparados; JE/JNE y SETcc los consultan.

Conjunto de instrucciones:

  Datos       MOV d, s        d <- s
              PUSH s          mete s en la pila de argumentos
              POP d           saca de la pila y lo guarda en d
              LOCAL v, tipo   declara la variable local v (inicia en 0)
  Aritmetica  ADD SUB MUL DIV MOD SHL SHR   op d, s     d <- d op s   (d es AX)
              NEG d                         d <- -d
  Logica      AND OR   d, s   d <- 1 si ambos (o alguno) son distintos de 0, si no 0
              NOT d           d <- 1 si d es 0, si no 0
  Comparacion CMP a, b        guarda (a, b)
              SETLT SETLE SETGT SETGE SETEQ SETNE d     d <- 1 o 0 segun el ultimo CMP
  Saltos      JMP L           salto incondicional
              JE  L           salta si el ultimo CMP comparo valores iguales
              JNE L           salta si fueron distintos
  Funciones   CALL f          llama a f (la funcion desapila sus propios argumentos)
              RET             regresa (el valor de retorno queda en AX)
              HALT            termina el programa
              NOP             no hace nada

Correspondencia TAC -> ensamblador (nombres de operacion tal como los emite Mich):
  ASSIGN -> MOV                      ADD SUB MUL DIV MOD SHL SHR -> MOV AX,a / op AX,b / MOV r,AX
  LT LE GT GE EQ NE -> MOV AX,a / CMP AX,b / SETcc AX / MOV r,AX
  AND OR -> MOV AX,a / op AX,b / MOV r,AX      NEG NOT -> MOV AX,a / op AX / MOV r,AX
  LABEL -> etiqueta:                 GOTO -> JMP
  IF_FALSE -> CMP a,0 / JE           IF_TRUE -> CMP a,0 / JNE
  PARAM -> PUSH                      CALL -> CALL f / MOV r,AX
  RETURN -> MOV AX,a / RET           FUNC_BEGIN -> f: + LOCAL/POP de los parametros
  FORMAL -> (se integra en FUNC_BEGIN)   FUNC_END -> RET
  DECL -> LOCAL (dentro de funcion) o seccion .data (variable global)
"""

import math
import re
from ast import literal_eval

# =============================================================================
# 1) UTILIDADES COMUNES (las usan el traductor y el simulador)
# =============================================================================
REGISTRO = "AX"                      # unico registro de la maquina
ETIQUETA_INICIO = "_start"           # punto de entrada del programa
MAX_INT, MIN_INT = 2 ** 31 - 1, -2 ** 31   # el tipo int se comporta como 32 bits

_RE_TEMPORAL = re.compile(r"^t\d+$")
_RE_ETIQ_TAC = re.compile(r"^L\d+$")


class ErrorEnsamblador(Exception):
    """El TAC trae algo que no sabemos traducir (operacion o formato invalido)."""
    pass


class ErrorEjecucion(Exception):
    """Error en tiempo de ejecucion durante la simulacion (ej. division entre cero)."""
    pass


def es_literal(op):
    """True si el operando es una constante y no una variable.
    Constantes: numeros (5, 3.14), caracteres ('a'), cadenas ("hola") y pi."""
    if op is None:
        return False
    op = str(op)
    return op[:1].isdigit() or op[:1] in ".'\"" or op == "pi"


def _quitar_comentario(linea):
    """Quita el '; comentario' final respetando comillas (un ';' dentro de
    'x' o "x" NO es comentario)."""
    comilla = None
    i = 0
    while i < len(linea):
        c = linea[i]
        if comilla:
            if c == "\\":
                i += 1
            elif c == comilla:
                comilla = None
        elif c in "'\"":
            comilla = c
        elif c == ";":
            return linea[:i]
        i += 1
    return linea


def _dividir_operandos(texto):
    """'AX, b' -> ['AX', 'b'] (respeta comas dentro de comillas)."""
    partes, actual, comilla, i = [], "", None, 0
    while i < len(texto):
        c = texto[i]
        if comilla:
            actual += c
            if c == "\\" and i + 1 < len(texto):
                i += 1
                actual += texto[i]
            elif c == comilla:
                comilla = None
        elif c in "'\"":
            comilla = c
            actual += c
        elif c == ",":
            partes.append(actual.strip())
            actual = ""
        else:
            actual += c
        i += 1
    if actual.strip():
        partes.append(actual.strip())
    return partes


# =============================================================================
# 2) EL PROGRAMA ENSAMBLADO
# =============================================================================
class Ensamblado:
    """Programa en pseudo-ensamblador: una lista de lineas de texto."""
    def __init__(self, lineas, total_tac=0):
        self.lineas = lineas
        self.total_tac = total_tac          # cuantas instrucciones TAC se tradujeron

    def a_texto(self):
        """El archivo .asm completo (listo para mostrarse o guardarse)."""
        return "\n".join(self.lineas) + "\n"

    def guardar(self, ruta):
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(self.a_texto())

    @property
    def total_instrucciones(self):
        """Instrucciones reales de maquina (sin comentarios, etiquetas ni directivas)."""
        return len(_ProgramaCargado(self.a_texto()).instrucciones)

    def __len__(self):
        return len(self.lineas)


# =============================================================================
# 3) EL TRADUCTOR  (TAC -> pseudo-ensamblador)
# =============================================================================
_ARITMETICAS = {"ADD": "ADD", "SUB": "SUB", "MUL": "MUL", "DIV": "DIV", "MOD": "MOD",
                "SHL": "SHL", "SHR": "SHR", "AND": "AND", "OR": "OR"}
_COMPARACIONES = {"LT": "SETLT", "LE": "SETLE", "GT": "SETGT",
                  "GE": "SETGE", "EQ": "SETEQ", "NE": "SETNE"}
_UNARIAS = {"NEG": "NEG", "NOT": "NOT"}


class GeneradorEnsamblador:
    def __init__(self):
        self.out = []              # lineas de salida
        self._globales = []        # (nombre, tipo) declarados fuera de funciones
        self._inicio = []          # codigo suelto fuera de funciones (inicializa globales)
        self._funciones = []       # lista de listas de lineas (una por funcion)
        self._destino = None       # lista donde se escribe en este momento
        self._temporales = set()   # temporales vistos en la funcion actual
        self._funcs_tac = set()    # nombres de funciones del programa

    # --------------------------------------------------------------- nombres
    @staticmethod
    def _var(nombre):
        """Evita que una variable del usuario se llame igual que el registro."""
        n = str(nombre)
        return "_u_" + n if n.upper() == REGISTRO else n

    def _op(self, operando):
        """Operando de TAC -> operando de ensamblador (constantes tal cual)."""
        return str(operando) if es_literal(operando) else self._var(operando)

    def _func(self, nombre):
        """Etiqueta de una funcion (evita choques con L1, L2... y con _start)."""
        n = str(nombre)
        return "fn_" + n if _RE_ETIQ_TAC.match(n) or n == ETIQUETA_INICIO else n

    # ------------------------------------------------------------- emision
    def _linea(self, texto):
        self._destino.append(texto)

    def _ins(self, op, *operandos):
        txt = f"    {op:<6}" + ", ".join(operandos)
        self._linea(txt.rstrip())

    def _nota(self, instr_tac):
        """Pone como comentario la instruccion TAC que se esta traduciendo."""
        self._linea(f"    ; {str(instr_tac).strip()}")

    def _ver_temporal(self, *nombres):
        for n in nombres:
            if n is not None and _RE_TEMPORAL.match(str(n)):
                self._temporales.add(str(n))

    # --------------------------------------------------------- punto de entrada
    def generar(self, tac):
        """Recibe un TAC (o una lista de tuplas op,arg1,arg2,res) y regresa un Ensamblado."""
        instrs = [i.a_tupla() if hasattr(i, "a_tupla") else tuple(i) for i in tac]
        textos = [str(i) for i in tac]          # forma legible, para los comentarios
        self.__init__()                         # se reinicia: el generador es reutilizable
        self._funcs_tac = {t[1] for t in instrs if t[0] == "FUNC_BEGIN"}

        # El codigo se reparte en: variables globales, codigo suelto (_start) y funciones.
        i = 0
        self._destino = self._inicio
        while i < len(instrs):
            op = instrs[i][0]
            if op == "FUNC_BEGIN":
                i = self._funcion(instrs, textos, i)
            else:
                self._instruccion(instrs[i], textos[i], global_=True)
                i += 1

        return Ensamblado(self._armar(len(instrs)), len(instrs))

    # ------------------------------------------------------------- funciones
    def _funcion(self, instrs, textos, i):
        """Traduce desde FUNC_BEGIN hasta FUNC_END. Regresa el indice siguiente."""
        _, nombre, nparams, _ = instrs[i]
        cuerpo = []
        self._destino, self._temporales = cuerpo, set()

        # Los FORMAL vienen justo despues de FUNC_BEGIN: se leen aqui.
        formales, j = [], i + 1
        while j < len(instrs) and instrs[j][0] == "FORMAL":
            formales.append((instrs[j][3], instrs[j][1]))     # (nombre, tipo)
            j += 1

        self._linea(f"; ---- funcion {nombre} ({nparams} parametros) ----")
        self._linea(f"{self._func(nombre)}:")
        for nom, tipo in formales:                       # se declaran los parametros
            self._ins("LOCAL", self._var(nom), tipo or "int")
        for nom, _t in reversed(formales):               # el ultimo argumento esta hasta arriba
            self._ins("POP", self._var(nom))

        while j < len(instrs) and instrs[j][0] != "FUNC_END":
            if instrs[j][0] == "FUNC_BEGIN":
                raise ErrorEnsamblador(f"Funcion anidada dentro de '{nombre}': no soportada.")
            self._instruccion(instrs[j], textos[j], global_=False)
            j += 1
        if j >= len(instrs):
            raise ErrorEnsamblador(f"Falta FUNC_END para la funcion '{nombre}'.")

        self._nota(textos[j])
        self._ins("RET")                                 # salida segura si no hubo return
        if self._temporales:                             # documenta los temporales usados
            ordenados = sorted(self._temporales, key=lambda t: int(t[1:]))
            cuerpo.insert(2, f"    ; temporales de la funcion: {', '.join(ordenados)}")
        self._funciones.append(cuerpo)
        self._destino = self._inicio
        return j + 1

    # ---------------------------------------------------------- instrucciones
    def _instruccion(self, t, texto, global_):
        op, a1, a2, res = t
        self._ver_temporal(a1, a2, res)

        if op == "DECL":
            if global_:                                  # variable global -> seccion .data
                self._globales.append((self._var(res), a1 or "int"))
            else:
                self._nota(texto)
                self._ins("LOCAL", self._var(res), a1 or "int")
            return

        if op == "FORMAL":
            raise ErrorEnsamblador("FORMAL fuera de una funcion.")

        if op == "LABEL":
            self._linea(f"{res}:")
            return

        self._nota(texto)

        if op == "ASSIGN":
            self._ins("MOV", self._var(res), self._op(a1))
        elif op in _ARITMETICAS:
            self._ins("MOV", REGISTRO, self._op(a1))
            self._ins(_ARITMETICAS[op], REGISTRO, self._op(a2))
            self._ins("MOV", self._var(res), REGISTRO)
        elif op in _COMPARACIONES:
            self._ins("MOV", REGISTRO, self._op(a1))
            self._ins("CMP", REGISTRO, self._op(a2))
            self._ins(_COMPARACIONES[op], REGISTRO)
            self._ins("MOV", self._var(res), REGISTRO)
        elif op in _UNARIAS:
            self._ins("MOV", REGISTRO, self._op(a1))
            self._ins(_UNARIAS[op], REGISTRO)
            self._ins("MOV", self._var(res), REGISTRO)
        elif op == "GOTO":
            self._ins("JMP", res)
        elif op in ("IF_FALSE", "IF_TRUE"):
            if es_literal(a1):                           # CMP no compara constante contra constante
                self._ins("MOV", REGISTRO, self._op(a1))
                self._ins("CMP", REGISTRO, "0")
            else:
                self._ins("CMP", self._op(a1), "0")
            self._ins("JE" if op == "IF_FALSE" else "JNE", res)
        elif op == "PARAM":
            self._ins("PUSH", self._op(a1))
        elif op == "CALL":
            if a1 not in self._funcs_tac:
                raise ErrorEnsamblador(f"Llamada a funcion no definida en el TAC: '{a1}'.")
            self._ins("CALL", self._func(a1))
            if res is not None:
                self._ins("MOV", self._var(res), REGISTRO)
        elif op == "RETURN":
            if a1 is not None:
                self._ins("MOV", REGISTRO, self._op(a1))
            self._ins("RET")
        elif op == "FUNC_END":
            raise ErrorEnsamblador("FUNC_END sin FUNC_BEGIN.")
        else:
            raise ErrorEnsamblador(f"Operacion TAC desconocida: '{op}'.")

    # -------------------------------------------------------- armado final
    def _armar(self, n_tac):
        sal = [
            "; =====================================================================",
            "; Pseudo-ensamblador generado por el compilador",
            f"; Origen: {n_tac} instrucciones de codigo intermedio (TAC)",
            f"; Registro: {REGISTRO} (acumulador y valor de retorno)",
            "; Cada instruccion TAC aparece como comentario sobre su traduccion.",
            "; =====================================================================",
            "",
            ".data",
        ]
        if self._globales:
            for nombre, tipo in self._globales:
                sal.append(f"    {nombre:<10}{tipo:<8}{_valor_inicial_texto(tipo)}")
        else:
            sal.append("    ; (sin variables globales)")

        sal += ["", ".text", f"{ETIQUETA_INICIO}:",
                "    ; codigo global: inicializacion de variables y llamada a main"]
        sal += self._inicio
        if "main" in self._funcs_tac:
            sal.append("    CALL  main")
        else:
            sal.append("    ; (el programa no define main: solo se ejecuta el codigo global)")
        sal.append("    HALT")
        for cuerpo in self._funciones:
            sal.append("")
            sal += cuerpo
        return sal


def _valor_inicial_texto(tipo):
    return {"float": "0.0", "char": "'\\0'", "string": '""'}.get(tipo, "0")


def traducir(tac):
    """Atajo: TAC -> Ensamblado."""
    return GeneradorEnsamblador().generar(tac)


# =============================================================================
# 4) CARGA DEL TEXTO ENSAMBLADOR (para poder simular un .asm guardado)
# =============================================================================
_MNEMONICOS = {
    "MOV": 2, "PUSH": 1, "POP": 1, "LOCAL": 2,
    "ADD": 2, "SUB": 2, "MUL": 2, "DIV": 2, "MOD": 2, "SHL": 2, "SHR": 2,
    "NEG": 1, "AND": 2, "OR": 2, "NOT": 1,
    "CMP": 2, "SETLT": 1, "SETLE": 1, "SETGT": 1, "SETGE": 1, "SETEQ": 1, "SETNE": 1,
    "JMP": 1, "JE": 1, "JNE": 1, "CALL": 1, "RET": 0, "HALT": 0, "NOP": 0,
}


class _ProgramaCargado:
    """Lee el texto del .asm: seccion .data, etiquetas e instrucciones."""
    def __init__(self, texto):
        self.datos = []            # (nombre, tipo, valor_texto)
        self.instrucciones = []    # (op, [operandos], texto_original)
        self.etiquetas = {}        # etiqueta -> indice de instruccion
        seccion = ".text"
        for n, cruda in enumerate(texto.splitlines(), 1):
            linea = _quitar_comentario(cruda).strip()
            if not linea:
                continue
            if linea in (".data", ".text"):
                seccion = linea
                continue
            if seccion == ".data":
                partes = linea.split(None, 2)
                if len(partes) != 3:
                    raise ErrorEnsamblador(f"Linea {n}: declaracion de datos invalida: '{linea}'")
                self.datos.append(tuple(partes))
                continue
            if linea.endswith(":") and " " not in linea:
                etiqueta = linea[:-1]
                if etiqueta in self.etiquetas:
                    raise ErrorEnsamblador(f"Linea {n}: etiqueta repetida '{etiqueta}'.")
                self.etiquetas[etiqueta] = len(self.instrucciones)
                continue
            partes = linea.split(None, 1)
            op = partes[0].upper()
            ops = _dividir_operandos(partes[1]) if len(partes) > 1 else []
            if op not in _MNEMONICOS:
                raise ErrorEnsamblador(f"Linea {n}: instruccion desconocida '{partes[0]}'.")
            if len(ops) != _MNEMONICOS[op]:
                raise ErrorEnsamblador(f"Linea {n}: '{op}' espera {_MNEMONICOS[op]} operando(s).")
            self.instrucciones.append((op, ops, linea))
        for op, ops, txt in self.instrucciones:      # los saltos deben apuntar a algo real
            if op in ("JMP", "JE", "JNE", "CALL") and ops[0] not in self.etiquetas:
                raise ErrorEnsamblador(f"Etiqueta no definida: '{ops[0]}' (en '{txt}').")


# =============================================================================
# 5) EL SIMULADOR (maquina virtual)
# =============================================================================
class ResultadoEjecucion:
    """Lo que deja una ejecucion."""
    def __init__(self):
        self.valor_retorno = None     # lo que main dejo en AX
        self.globales = {}            # variables globales al terminar
        self.variables_main = {}      # variables de main al terminar (sin temporales)
        self.pasos = 0                # instrucciones ejecutadas
        self.traza = []               # linea por instruccion (solo si traza=True)

    def a_texto(self):
        lineas = [f"Valor de retorno de main (AX): {_fmt(self.valor_retorno)}"]
        if self.variables_main:
            lineas.append("Variables de main al terminar:")
            lineas += [f"    {k} = {_fmt(v)}" for k, v in self.variables_main.items()]
        if self.globales:
            lineas.append("Variables globales al terminar:")
            lineas += [f"    {k} = {_fmt(v)}" for k, v in self.globales.items()]
        lineas.append(f"Instrucciones ejecutadas: {self.pasos}")
        return "\n".join(lineas)


def _fmt(v):
    return "(sin valor)" if v is None else (repr(v) if isinstance(v, str) else str(v))


class _Marco:
    """Variables locales de una llamada a funcion."""
    def __init__(self, nombre):
        self.nombre = nombre
        self.vars = {}
        self.tipos = {}


def _ajustar_int(v):
    """Simula el desbordamiento de un int de 32 bits."""
    return ((v - MIN_INT) % 2 ** 32) + MIN_INT


def _coaccionar(tipo, v):
    """Convierte al tipo declarado: float <- int, int <- float (trunca)."""
    if tipo == "float" and isinstance(v, (int, float)):
        return float(v)
    if tipo == "int" and isinstance(v, float):
        return _ajustar_int(int(v))
    return v


def _valor_por_defecto(tipo):
    return {"float": 0.0, "char": "\0", "string": ""}.get(tipo, 0)


class Simulador:
    def __init__(self, ensamblado, max_pasos=1_000_000, max_llamadas=2000, traza=False):
        texto = ensamblado.a_texto() if hasattr(ensamblado, "a_texto") else str(ensamblado)
        self.prog = _ProgramaCargado(texto)
        self.max_pasos, self.max_llamadas, self.traza = max_pasos, max_llamadas, traza

    # ------------------------------------------------------- acceso a memoria
    def _valor_literal(self, op):
        if op == "pi":
            return math.pi
        if op[:1] in "'\"":
            try:
                return literal_eval(op)
            except (ValueError, SyntaxError):
                raise ErrorEjecucion(f"Constante mal formada: {op}")
        try:
            return int(op)
        except ValueError:
            try:
                return float(op)
            except ValueError:
                raise ErrorEjecucion(f"Constante numerica mal formada: {op}")

    def _leer(self, op):
        if op == REGISTRO:
            return self.ax
        if es_literal(op):
            return self._valor_literal(op)
        for marco in (self.marcos[-1], self.globales):
            if op in marco.vars:
                return marco.vars[op]
        raise ErrorEjecucion(f"La variable '{op}' se usa sin haber recibido valor.")

    def _escribir(self, dest, valor):
        if dest == REGISTRO:
            self.ax = valor
            return
        actual = self.marcos[-1]
        for marco in (actual, self.globales):
            if dest in marco.vars:
                marco.vars[dest] = _coaccionar(marco.tipos.get(dest), valor)
                return
        actual.vars[dest] = valor          # temporal: nace en su primera escritura

    # ------------------------------------------------------------- ejecucion
    def ejecutar(self):
        p = self.prog
        res = ResultadoEjecucion()
        self.ax, self.pila, self.flags = 0, [], (0, 0)
        self.globales = _Marco("global")
        self.marcos = [self.globales]
        self.retornos = []                 # (indice de retorno)
        for nombre, tipo, valor in p.datos:
            self.globales.tipos[nombre] = tipo
            v = _coaccionar(tipo, self._valor_literal(valor))
            self.globales.vars[nombre] = v

        if ETIQUETA_INICIO not in p.etiquetas:
            raise ErrorEjecucion(f"El programa no tiene la etiqueta '{ETIQUETA_INICIO}'.")
        pc = p.etiquetas[ETIQUETA_INICIO]

        while True:
            if pc >= len(p.instrucciones):
                raise ErrorEjecucion("La ejecucion se salio del programa (falta HALT).")
            res.pasos += 1
            if res.pasos > self.max_pasos:
                raise ErrorEjecucion(f"Se excedio el limite de {self.max_pasos} instrucciones "
                                     "(posible ciclo infinito).")
            op, ops, texto = p.instrucciones[pc]
            if self.traza:
                res.traza.append(f"{res.pasos:>5}  [{pc:03d}]  {texto:<28} ; AX antes={_fmt(self.ax)}")
            pc += 1

            if op == "MOV":
                self._escribir(ops[0], self._leer(ops[1]))
            elif op == "PUSH":
                self.pila.append(self._leer(ops[0]))
            elif op == "POP":
                if not self.pila:
                    raise ErrorEjecucion("POP con la pila de argumentos vacia.")
                self._escribir(ops[0], self.pila.pop())
            elif op == "LOCAL":
                marco = self.marcos[-1]
                marco.tipos[ops[0]] = ops[1]
                marco.vars[ops[0]] = _valor_por_defecto(ops[1])
            elif op in ("ADD", "SUB", "MUL", "DIV", "MOD", "SHL", "SHR"):
                self._escribir(ops[0], self._aritmetica(op, self._leer(ops[0]), self._leer(ops[1])))
            elif op == "NEG":
                v = -self._leer(ops[0])
                self._escribir(ops[0], _ajustar_int(v) if isinstance(v, int) else v)
            elif op == "AND":
                self._escribir(ops[0], int(bool(self._leer(ops[0])) and bool(self._leer(ops[1]))))
            elif op == "OR":
                self._escribir(ops[0], int(bool(self._leer(ops[0])) or bool(self._leer(ops[1]))))
            elif op == "NOT":
                self._escribir(ops[0], int(not self._leer(ops[0])))
            elif op == "CMP":
                self.flags = (self._leer(ops[0]), self._leer(ops[1]))
            elif op.startswith("SET"):
                a, b = self.flags
                self._escribir(ops[0], int({"SETLT": a < b, "SETLE": a <= b, "SETGT": a > b,
                                            "SETGE": a >= b, "SETEQ": a == b, "SETNE": a != b}[op]))
            elif op == "JMP":
                pc = p.etiquetas[ops[0]]
            elif op == "JE":
                if self.flags[0] == self.flags[1]:
                    pc = p.etiquetas[ops[0]]
            elif op == "JNE":
                if self.flags[0] != self.flags[1]:
                    pc = p.etiquetas[ops[0]]
            elif op == "CALL":
                if len(self.marcos) > self.max_llamadas:
                    raise ErrorEjecucion("Desbordamiento de pila: demasiadas llamadas anidadas "
                                         "(recursividad infinita).")
                self.retornos.append(pc)
                self.marcos.append(_Marco(ops[0]))
                pc = p.etiquetas[ops[0]]
            elif op == "RET":
                marco = self.marcos.pop() if len(self.marcos) > 1 else None
                if marco is None:
                    break
                if marco.nombre == "main":      # se guarda una foto de las variables de main
                    res.variables_main = {k: v for k, v in marco.vars.items()
                                          if not _RE_TEMPORAL.match(k)}
                pc = self.retornos.pop()
            elif op == "HALT":
                break
            # NOP: no hace nada

        res.valor_retorno = self.ax if "main" in p.etiquetas else None
        res.globales = dict(self.globales.vars)
        return res

    @staticmethod
    def _aritmetica(op, a, b):
        """Aritmetica con semantica de C: int/int trunca, int de 32 bits."""
        ambos_int = isinstance(a, int) and isinstance(b, int)
        if op in ("DIV", "MOD") and b == 0:
            raise ErrorEjecucion("Division entre cero.")
        if op == "ADD":
            r = a + b
        elif op == "SUB":
            r = a - b
        elif op == "MUL":
            r = a * b
        elif op == "DIV":
            if ambos_int:
                r = abs(a) // abs(b)
                r = -r if (a < 0) != (b < 0) else r
            else:
                r = a / b
        elif op == "MOD":
            if ambos_int:
                r = abs(a) % abs(b)
                r = -r if a < 0 else r
            else:
                r = math.fmod(a, b)
        else:                                    # SHL / SHR
            if not ambos_int or b < 0:
                raise ErrorEjecucion(f"{op} solo opera con enteros y desplazamiento no negativo.")
            r = a << b if op == "SHL" else a >> b
        return _ajustar_int(r) if isinstance(r, int) else r


def ejecutar(ensamblado, **opciones):
    """Atajo: simula un Ensamblado (o el texto de un .asm) y regresa ResultadoEjecucion.
    Opciones: traza=True, max_pasos=N, max_llamadas=N."""
    return Simulador(ensamblado, **opciones).ejecutar()


# =============================================================================
# 6) PRUEBA DIRECTA:  python generador_ensamblador.py archivo.txt
# =============================================================================
if __name__ == "__main__":
    import sys
    from analizador_lexico import analizar
    from analizador_sintactico import parsear
    from analizador_semantico import validar
    from generador_intermedio import GeneradorTAC

    ruta = sys.argv[1] if len(sys.argv) > 1 else "pruebas/prueba1.txt"
    with open(ruta, encoding="utf-8") as f:
        arbol = parsear(analizar(f.read()).tokens)
    validar(arbol)
    asm = traducir(GeneradorTAC().generar(arbol))
    print(asm.a_texto())
    print(ejecutar(asm).a_texto())
