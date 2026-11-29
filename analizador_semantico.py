# -*- coding: utf-8 -*-
"""
Analizador semántico — Práctica 3 integrada al compilador del equipo
Responsable: Gilberto Emmanuel Pérez Cornejo (Gill)

Entrada : el AST que genera analizador_sintactico.parsear() (Zaira).
          Cada nodo tiene: tipo, valor, hijos, linea, tipo_dato.
Salida  : el MISMO árbol, validado y decorado (cada expresión queda con su
          tipo en `tipo_dato`), la tabla de símbolos y la lista de errores.
          Ese árbol es el que recibe el GeneradorTAC (Mich).

Uso desde main.py:

    from analizador_semantico import analizar_semantico, validar, ErrorSemantico

    res = analizar_semantico(arbol)      # no lanza; revisa res.ok / res.errores
    res = validar(arbol)                 # lanza ErrorSemantico si hay errores

Qué se valida:
  - Variables y funciones declaradas antes de usarse.
  - Redeclaraciones en el mismo ámbito.
  - Acceso a variables fuera de su ámbito (bloque, for o función que ya terminó).
  - Compatibilidad de tipos en asignaciones, operaciones y argumentos.
  - Condiciones de if / while / for.
  - Tipo de retorno de cada función y que todos los caminos terminen en return.
  - División o módulo entre una constante igual a cero.

Reglas de tipos (lenguaje del equipo: int, float, char, string, void):
  - Aritmética + - * /     : int o float. Si se mezclan, el resultado es float.
  - % << >>                : solo int.
  - < <= > >=              : dos números, o dos char. Resultado int (0/1).
  - == !=                  : dos números, o dos valores del mismo tipo (no string). Resultado int.
  - && || !                : operandos numéricos. Resultado int (0/1).
  - Asignación             : mismo tipo, o float <- int (conversión implícita).
  - Condiciones            : deben ser numéricas (int o float), como en C.
"""


# ============================================================================
# 1. Errores y tabla de símbolos
# ============================================================================
class ErrorSem:
    """Un error o advertencia semántica."""

    def __init__(self, categoria, mensaje, linea):
        self.categoria = categoria
        self.mensaje = mensaje
        self.linea = linea

    def __str__(self):
        return f"Error semantico (linea {self.linea}) [{self.categoria}]: {self.mensaje}"

    def a_dict(self):
        return {"categoria": self.categoria, "mensaje": self.mensaje, "linea": self.linea}


class ErrorSemantico(Exception):
    """Se lanza desde validar() cuando el programa tiene errores semánticos."""

    def __init__(self, errores):
        self.errores = errores
        super().__init__("\n".join(str(e) for e in errores))


class Simbolo:
    """Entrada de la tabla de símbolos."""

    def __init__(self, nombre, categoria, tipo, ambito, nivel, linea, params=None):
        self.nombre = nombre
        self.categoria = categoria        # "variable", "parametro" o "funcion"
        self.tipo = tipo                  # tipo de dato (o tipo de retorno)
        self.ambito = ambito              # "global", "funcion main", "if (L8)"...
        self.nivel = nivel                # 0 = global
        self.linea = linea
        self.params = params or []        # tipos de los parámetros (funciones)
        self.inicializada = False
        self.usada = False

    def tipo_texto(self):
        if self.categoria == "funcion":
            return f"{self.tipo} ({', '.join(self.params) or 'void'})"
        return self.tipo

    def a_dict(self):
        return {"nombre": self.nombre, "categoria": self.categoria, "tipo": self.tipo,
                "parametros": list(self.params), "ambito": self.ambito,
                "nivel": self.nivel, "linea": self.linea}


class TablaSimbolos:
    """Pila de ámbitos. Cada ámbito es un diccionario nombre -> Simbolo.

    - entrar()/salir() apilan y desapilan un ámbito.
    - buscar() recorre la pila del ámbito más interno al global.
    - historial guarda todos los símbolos (para mostrar la tabla completa).
    - cerrados guarda los símbolos de ámbitos que ya terminaron; sirve para
      distinguir "no declarada" de "fuera de su alcance".
    """

    def __init__(self):
        self.pila = []          # lista de (nombre_ambito, nivel, dict)
        self.historial = []
        self.cerrados = []

    def entrar(self, nombre):
        self.pila.append((nombre, len(self.pila), {}))

    def salir(self):
        nombre, nivel, simbolos = self.pila.pop()
        self.cerrados.extend(simbolos.values())
        return simbolos

    @property
    def ambito_actual(self):
        return self.pila[-1][0]

    @property
    def nivel_actual(self):
        return self.pila[-1][1]

    def declarar(self, simbolo):
        """Registra el símbolo. Si ya existía en el mismo ámbito, devuelve el anterior."""
        simbolos = self.pila[-1][2]
        if simbolo.nombre in simbolos:
            return simbolos[simbolo.nombre]
        simbolos[simbolo.nombre] = simbolo
        self.historial.append(simbolo)
        return None

    def buscar(self, nombre):
        for _, _, simbolos in reversed(self.pila):
            if nombre in simbolos:
                return simbolos[nombre]
        return None

    def buscar_cerrado(self, nombre):
        for s in reversed(self.cerrados):
            if s.nombre == nombre:
                return s
        return None

    def filas(self):
        """La tabla completa como lista de diccionarios (para la interfaz o el reporte)."""
        return [s.a_dict() for s in self.historial]


class ResultadoSemantico:
    """Lo que entrega el analizador al resto del compilador."""

    def __init__(self, arbol, tabla, errores, advertencias, conversiones, tipos):
        self.arbol = arbol                  # el mismo AST, ya decorado
        self.tabla = tabla                  # TablaSimbolos
        self.errores = errores              # lista de ErrorSem
        self.advertencias = advertencias    # lista de ErrorSem (no detienen la compilación)
        self.conversiones = conversiones    # lista de (linea, descripcion, nodo)
        self.tipos = tipos                  # {id(nodo): tipo} de cada expresión

    @property
    def ok(self):
        return not self.errores

    @property
    def simbolos(self):
        return self.tabla.historial

    def tipo_de(self, nodo):
        """Tipo de una expresión (int, float, char, string, void) o None."""
        return self.tipos.get(id(nodo))

    def funciones(self):
        """{nombre: Simbolo} de las funciones declaradas."""
        return {s.nombre: s for s in self.tabla.historial if s.categoria == "funcion"}


# ============================================================================
# 2. Utilidades sobre el AST
# ============================================================================
NUMERICOS = ("int", "float")
ERROR = "error"          # tipo interno de un subárbol con error (evita errores en cascada)


def hijo(nodo, i):
    """Devuelve el hijo i o None si no existe."""
    if nodo is None or nodo.hijos is None or i >= len(nodo.hijos):
        return None
    return nodo.hijos[i]


def valor_constante(nodo):
    """Si la expresión solo tiene constantes numéricas, devuelve su valor; si no, None.
    Sirve para detectar divisiones entre cero sin ejecutar el programa."""
    if nodo is None:
        return None
    if nodo.tipo == "Constante":
        if nodo.tipo_dato == "int":
            return int(nodo.valor)
        if nodo.tipo_dato == "float":
            return 3.141592653589793 if nodo.valor == "pi" else float(nodo.valor)
        return None
    if nodo.tipo == "UnOp" and nodo.valor in ("-", "+"):
        v = valor_constante(hijo(nodo, 0))
        return None if v is None else (-v if nodo.valor == "-" else v)
    if nodo.tipo == "BinOp" and nodo.valor in ("+", "-", "*", "/"):
        a, b = valor_constante(hijo(nodo, 0)), valor_constante(hijo(nodo, 1))
        if a is None or b is None or (nodo.valor == "/" and b == 0):
            return None
        return {"+": a + b, "-": a - b, "*": a * b, "/": a / b}[nodo.valor]
    return None


def garantiza_retorno(s):
    """True si la sentencia termina en 'return' por cualquier camino."""
    if s is None:
        return False
    if s.tipo == "Return":
        return True
    if s.tipo == "Bloque":
        return any(garantiza_retorno(x) for x in s.hijos)
    if s.tipo == "If":
        return (len(s.hijos) == 3 and garantiza_retorno(hijo(s, 1))
                and garantiza_retorno(hijo(s, 2)))
    return False


def compatible(destino, origen):
    """¿Se puede guardar un valor de tipo 'origen' en algo de tipo 'destino'?"""
    if ERROR in (destino, origen):
        return True
    return destino == origen or (destino == "float" and origen == "int")


# ============================================================================
# 3. Analizador semántico (recorrido del AST con el patrón visitante)
# ============================================================================
class AnalizadorSemantico:

    def __init__(self):
        self.tabla = TablaSimbolos()
        self.errores = []
        self.advertencias = []
        self.conversiones = []
        self.tipos = {}
        self.funcion_actual = None   # (nombre, tipo_retorno) de la función que se analiza

    # ---------------------------------------------------------------- ayudas
    def error(self, categoria, mensaje, nodo):
        self.errores.append(ErrorSem(categoria, mensaje, getattr(nodo, "linea", 0)))

    def advertir(self, mensaje, linea):
        self.advertencias.append(ErrorSem("Advertencia", mensaje, linea))

    def marcar_tipo(self, nodo, tipo):
        """Guarda el tipo de una expresión y lo escribe en nodo.tipo_dato (AST decorado)."""
        self.tipos[id(nodo)] = tipo
        if nodo.tipo != "Constante":
            nodo.tipo_dato = None if tipo == ERROR else tipo
        return tipo

    def conversion(self, nodo, descripcion):
        self.conversiones.append((nodo.linea, descripcion, nodo))

    def cerrar_ambito(self):
        for s in self.tabla.salir().values():
            if s.categoria == "variable" and not s.usada:
                self.advertir(f"la variable '{s.nombre}' se declara pero nunca se usa", s.linea)

    def resolver(self, nombre, nodo):
        """Busca una variable; si no es visible, distingue entre 'no declarada'
        y 'fuera de su alcance'."""
        s = self.tabla.buscar(nombre)
        if s:
            return s
        cerrado = self.tabla.buscar_cerrado(nombre)
        if cerrado:
            self.error("Fuera de alcance",
                       f"'{nombre}' se declaro en '{cerrado.ambito}' (linea {cerrado.linea}), "
                       f"que ya termino; aqui no es visible", nodo)
        else:
            self.error("Variable no declarada", f"'{nombre}' se usa sin haber sido declarada", nodo)
        return None

    # ------------------------------------------------------------- recorrido
    def analizar(self, arbol):
        self.tabla.entrar("global")
        for elemento in arbol.hijos:
            self.sentencia(elemento)
        if not any(s.categoria == "funcion" and s.nombre == "main" for s in self.tabla.historial):
            self.advertir("el programa no tiene funcion 'main'", 0)
        self.cerrar_ambito()
        self.errores.sort(key=lambda e: e.linea)
        self.advertencias.sort(key=lambda e: e.linea)
        return ResultadoSemantico(arbol, self.tabla, self.errores, self.advertencias,
                                  self.conversiones, self.tipos)

    def sentencia(self, n, ambito=None):
        """Visita una sentencia. Si 'ambito' trae nombre y la sentencia no es un
        Bloque (cuerpo sin llaves), se le abre su propio ámbito igual que a un bloque."""
        if n is None:
            return
        if ambito and n.tipo != "Bloque":
            self.tabla.entrar(ambito)
            self.sentencia(n)
            self.cerrar_ambito()
            return
        metodo = getattr(self, "s_" + n.tipo, None)
        if metodo is None:
            self.error("Estructura", f"nodo '{n.tipo}' no esperado como sentencia", n)
            return
        if n.tipo == "Bloque":
            metodo(n, ambito)
        else:
            metodo(n)

    # ------------------------------------------------------------ sentencias
    def s_Funcion(self, n):
        params = [p for p in (hijo(n, 0).hijos if hijo(n, 0) else [])]
        s = Simbolo(n.valor, "funcion", n.tipo_dato, self.tabla.ambito_actual,
                    self.tabla.nivel_actual, n.linea, [p.tipo_dato for p in params])
        s.inicializada = s.usada = True
        previo = self.tabla.declarar(s)
        if previo:
            self.error("Redeclaracion", f"'{n.valor}' ya fue declarado en la linea {previo.linea}", n)

        self.funcion_actual = (n.valor, n.tipo_dato)
        self.tabla.entrar(f"funcion {n.valor}")
        for p in params:
            if p.tipo_dato == "void":
                self.error("Tipos incompatibles", f"el parametro '{p.valor}' no puede ser void", p)
            ps = Simbolo(p.valor, "parametro", p.tipo_dato, self.tabla.ambito_actual,
                         self.tabla.nivel_actual, p.linea)
            ps.inicializada = ps.usada = True
            if self.tabla.declarar(ps):
                self.error("Redeclaracion", f"el parametro '{p.valor}' esta repetido", p)

        cuerpo = hijo(n, 1)
        for x in (cuerpo.hijos if cuerpo else []):      # el cuerpo comparte el ámbito de los parámetros
            self.sentencia(x)
        if n.tipo_dato != "void" and not garantiza_retorno(cuerpo):
            self.error("Retorno de funcion",
                       f"la funcion '{n.valor}' es {n.tipo_dato} pero no todos sus caminos "
                       f"terminan en 'return'", n)
        self.cerrar_ambito()
        self.funcion_actual = None

    def s_Declaracion(self, n):
        tipo = n.tipo_dato
        if tipo == "void":
            self.error("Tipos incompatibles", f"no se puede declarar la variable '{n.valor}' como void", n)
        inicial = hijo(n, 0)
        if inicial is not None:
            t = self.expr(inicial)
            if not compatible(tipo, t):
                self.error("Tipos incompatibles",
                           f"no se puede asignar un valor {t} a '{n.valor}', que es {tipo}", n)
            elif tipo == "float" and t == "int":
                self.conversion(inicial, f"el valor int de '{n.valor}' se convierte a float")
        externo = self.tabla.buscar(n.valor)
        s = Simbolo(n.valor, "variable", tipo, self.tabla.ambito_actual, self.tabla.nivel_actual, n.linea)
        s.inicializada = inicial is not None
        previo = self.tabla.declarar(s)
        if previo:
            self.error("Redeclaracion",
                       f"'{n.valor}' ya fue declarada en este mismo ambito (linea {previo.linea})", n)
        elif externo and externo.categoria != "funcion":
            self.advertir(f"'{n.valor}' oculta a la declarada en '{externo.ambito}' "
                          f"(linea {externo.linea})", n.linea)

    def s_Asignacion(self, n):
        s = self.resolver(n.valor, n)
        t = self.expr(hijo(n, 0))
        if s is None:
            return
        if s.categoria == "funcion":
            self.error("Tipos incompatibles", f"no se puede asignar un valor a la funcion '{n.valor}'", n)
            return
        if not compatible(s.tipo, t):
            self.error("Tipos incompatibles",
                       f"no se puede asignar un valor {t} a '{n.valor}', que es {s.tipo}", n)
        elif s.tipo == "float" and t == "int":
            self.conversion(hijo(n, 0), f"el valor int asignado a '{n.valor}' se convierte a float")
        s.inicializada = True

    def s_Bloque(self, n, nombre=None):
        self.tabla.entrar(nombre or f"bloque (L{n.linea})")
        for x in n.hijos:
            self.sentencia(x)
        self.cerrar_ambito()

    def condicion(self, cond, estructura):
        if cond is None:
            return
        t = self.expr(cond)
        if t not in NUMERICOS and t != ERROR:
            self.error("Control de flujo",
                       f"la condicion del {estructura} debe ser numerica o logica, pero es {t}", cond)

    def s_If(self, n):
        self.condicion(hijo(n, 0), "if")
        self.sentencia(hijo(n, 1), f"if (L{n.linea})")
        if hijo(n, 2) is not None:
            self.sentencia(hijo(n, 2), f"else (L{n.linea})")

    def s_While(self, n):
        self.condicion(hijo(n, 0), "while")
        self.sentencia(hijo(n, 1), f"while (L{n.linea})")

    def s_For(self, n):
        self.tabla.entrar(f"for (L{n.linea})")
        inicio = hijo(n, 0)
        if inicio is not None:
            if inicio.tipo == "Bloque":       # for (int i = 0, j = 1; ...): varias declaraciones
                for x in inicio.hijos:
                    self.sentencia(x)
            else:
                self.sentencia(inicio)
        self.condicion(hijo(n, 1), "for")
        self.sentencia(hijo(n, 2))
        self.sentencia(hijo(n, 3), f"cuerpo for (L{n.linea})")
        self.cerrar_ambito()

    def s_Return(self, n):
        e = hijo(n, 0)
        t = self.expr(e) if e is not None else "void"
        if self.funcion_actual is None:
            self.error("Retorno de funcion", "'return' fuera de una funcion", n)
            return
        nombre, tipo_f = self.funcion_actual
        if tipo_f == "void" and e is not None:
            self.error("Retorno de funcion", f"la funcion '{nombre}' es void y no debe devolver un valor", n)
        elif tipo_f != "void" and e is None:
            self.error("Retorno de funcion", f"la funcion '{nombre}' debe devolver un valor {tipo_f}", n)
        elif e is not None and not compatible(tipo_f, t):
            self.error("Retorno de funcion",
                       f"la funcion '{nombre}' debe devolver {tipo_f}, pero devuelve {t}", n)
        elif tipo_f == "float" and t == "int":
            self.conversion(e, f"el int devuelto por '{nombre}' se convierte a float")

    def s_Expresion(self, n):
        e = hijo(n, 0)
        if e is not None:
            self.visitar_expr(e)       # aquí sí se permite llamar a una función void

    # ----------------------------------------------------------- expresiones
    def expr(self, n):
        """Analiza una expresión cuyo valor se va a usar (no puede ser void)."""
        t = self.visitar_expr(n)
        if t == "void":
            self.error("Tipos incompatibles",
                       f"la funcion '{n.valor}' es void: no devuelve un valor que se pueda usar", n)
            t = self.marcar_tipo(n, ERROR)
        return t

    def visitar_expr(self, n):
        metodo = getattr(self, "e_" + n.tipo, None)
        if metodo is None:
            self.error("Estructura", f"nodo '{n.tipo}' no esperado en una expresion", n)
            return ERROR
        return self.marcar_tipo(n, metodo(n))

    def e_Constante(self, n):
        if n.tipo_dato is None:
            self.error("Tipos incompatibles", f"la constante '{n.valor}' no tiene un tipo definido", n)
            return ERROR
        return n.tipo_dato

    def e_Id(self, n):
        s = self.resolver(n.valor, n)
        if s is None:
            return ERROR
        if s.categoria == "funcion":
            self.error("Tipos incompatibles", f"'{n.valor}' es una funcion; se debe llamar con ( )", n)
            return ERROR
        if not s.inicializada:
            self.advertir(f"'{n.valor}' se usa sin tener un valor asignado", n.linea)
        s.usada = True
        return s.tipo

    def e_Llamada(self, n):
        tipos_args = [self.expr(a) for a in n.hijos]
        s = self.tabla.buscar(n.valor)
        if s is None:
            self.error("Llamada a funcion", f"la funcion '{n.valor}' no esta declarada", n)
            return ERROR
        if s.categoria != "funcion":
            self.error("Llamada a funcion", f"'{n.valor}' es una variable, no una funcion", n)
            return ERROR
        if len(tipos_args) != len(s.params):
            self.error("Llamada a funcion",
                       f"'{n.valor}' espera {len(s.params)} argumento(s) y recibio {len(tipos_args)}", n)
        else:
            for i, (esperado, recibido) in enumerate(zip(s.params, tipos_args), 1):
                if not compatible(esperado, recibido):
                    self.error("Llamada a funcion",
                               f"el argumento {i} de '{n.valor}' debe ser {esperado}, se recibio {recibido}", n)
                elif esperado == "float" and recibido == "int":
                    self.conversion(n.hijos[i - 1], f"el argumento {i} de '{n.valor}' se convierte a float")
        return s.tipo

    def e_UnOp(self, n):
        t = self.expr(hijo(n, 0))
        if t == ERROR:
            return ERROR
        if t not in NUMERICOS:
            self.error("Operando no numerico", f"no se puede aplicar '{n.valor}' a un valor {t}", n)
            return ERROR
        return "int" if n.valor == "!" else t

    def e_BinOp(self, n):
        op = n.valor
        a, b = self.expr(hijo(n, 0)), self.expr(hijo(n, 1))
        if ERROR in (a, b):
            return ERROR

        if op in ("+", "-", "*", "/"):
            if a not in NUMERICOS or b not in NUMERICOS:
                self.error("Operando no numerico",
                           f"no se puede aplicar '{op}' entre {a} y {b}: ambos deben ser int o float", n)
                return ERROR
            if op == "/" and valor_constante(hijo(n, 1)) == 0:
                self.error("Division por cero", "el divisor de '/' siempre vale 0", n)
            if a != b:
                self.conversion(n, f"en '{op}' el operando int se convierte a float")
            return "float" if "float" in (a, b) else "int"

        if op in ("%", "<<", ">>"):
            if a != "int" or b != "int":
                self.error("Tipos incompatibles", f"'{op}' solo acepta operandos int, se recibio {a} y {b}", n)
                return ERROR
            if op == "%" and valor_constante(hijo(n, 1)) == 0:
                self.error("Division por cero", "el divisor de '%' siempre vale 0", n)
            return "int"

        if op in ("<", "<=", ">", ">="):
            if not ((a in NUMERICOS and b in NUMERICOS) or a == b == "char"):
                self.error("Tipos incompatibles", f"'{op}' compara numeros, se recibio {a} y {b}", n)
                return ERROR
            if a != b and a in NUMERICOS:
                self.conversion(n, f"en '{op}' el operando int se convierte a float")
            return "int"

        if op in ("==", "!="):
            if not ((a in NUMERICOS and b in NUMERICOS) or a == b == "char"):
                self.error("Tipos incompatibles", f"no se puede comparar {a} con {b} usando '{op}'", n)
                return ERROR
            if a != b:
                self.conversion(n, f"en '{op}' el operando int se convierte a float")
            return "int"

        if op in ("&&", "||"):
            if a not in NUMERICOS or b not in NUMERICOS:
                self.error("Tipos incompatibles", f"'{op}' necesita valores numericos o logicos, "
                                                  f"se recibio {a} y {b}", n)
                return ERROR
            return "int"

        self.error("Estructura", f"operador '{op}' desconocido", n)
        return ERROR


# ============================================================================
# 4. Funciones públicas (las que usa main.py)
# ============================================================================
def analizar_semantico(arbol):
    """Analiza el AST y devuelve un ResultadoSemantico. No lanza excepciones."""
    return AnalizadorSemantico().analizar(arbol)


def validar(arbol):
    """Igual que analizar_semantico(), pero lanza ErrorSemantico si hay errores,
    para que main.py detenga la compilación antes de generar el TAC."""
    res = analizar_semantico(arbol)
    if not res.ok:
        raise ErrorSemantico(res.errores)
    return res


def tabla_texto(res):
    """La tabla de símbolos como texto con columnas alineadas."""
    enc = ["#", "Nombre", "Categoria", "Tipo", "Ambito", "Nivel", "Linea"]
    filas = [[str(i + 1), s.nombre, s.categoria, s.tipo_texto(), s.ambito, str(s.nivel), str(s.linea)]
             for i, s in enumerate(res.simbolos)]
    anchos = [max(len(f[k]) for f in [enc] + filas) for k in range(len(enc))]
    sep = "+" + "+".join("-" * (w + 2) for w in anchos) + "+"
    linea = lambda f: "| " + " | ".join(c.ljust(w) for c, w in zip(f, anchos)) + " |"
    return "\n".join([sep, linea(enc), sep] + [linea(f) for f in filas] + [sep])


def arbol_texto(nodo, prefijo="", ultimo=True, raiz=True):
    """El AST decorado como texto: cada expresión muestra su tipo."""
    if nodo is None:
        return ""
    etiqueta = nodo.tipo + (f" [{nodo.valor}]" if nodo.valor is not None else "")
    if nodo.tipo_dato and nodo.tipo not in ("Programa", "Bloque"):
        etiqueta += f" : {nodo.tipo_dato}"
    if raiz:
        texto, nuevo = etiqueta + "\n", ""
    else:
        texto = prefijo + ("└── " if ultimo else "├── ") + etiqueta + "\n"
        nuevo = prefijo + ("    " if ultimo else "│   ")
    hijos = [h for h in (nodo.hijos or []) if h is not None]
    for k, h in enumerate(hijos):
        texto += arbol_texto(h, nuevo, k == len(hijos) - 1, raiz=False)
    return texto


def reporte(res):
    """Resumen en texto del análisis semántico (para consola o la interfaz)."""
    partes = []
    if res.ok:
        partes.append("Analisis semantico: correcto, sin errores.")
    else:
        partes.append(f"Analisis semantico: {len(res.errores)} error(es).")
        partes += ["  " + str(e) for e in res.errores]
    for a in res.advertencias:
        partes.append(f"  Advertencia (linea {a.linea}): {a.mensaje}")
    if res.conversiones:
        partes.append("Conversiones implicitas int -> float:")
        partes += [f"  linea {l}: {d}" for l, d, _ in res.conversiones]
    partes.append("Tabla de simbolos:")
    partes.append(tabla_texto(res))
    return "\n".join(partes)


# ============================================================================
# 5. Prueba directa:  python analizador_semantico.py archivo.txt
# ============================================================================
if __name__ == "__main__":
    import sys
    from analizador_lexico import analizar
    from analizador_sintactico import parsear

    ruta = sys.argv[1] if len(sys.argv) > 1 else "pruebas/prueba1.txt"
    with open(ruta, encoding="utf-8") as f:
        arbol = parsear(analizar(f.read()).tokens)
    res = analizar_semantico(arbol)
    print(arbol_texto(arbol))
    print(reporte(res))
