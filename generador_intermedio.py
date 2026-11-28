

# =============================================================================
# 1) EL ARBOL (formato de entrada que debe producir el sintactico/semantico)
# =============================================================================
class Nodo:
    """Nodo del arbol:

    tipo       valor            hijos                          tipo_dato
    ---------- ---------------- ------------------------------ ----------
    Programa   -                [Funcion | Declaracion | ...]
    Funcion    nombre           [Parametros, Bloque]           tipo retorno
    Parametros -                [Param, ...]  (Param.valor=nombre, .tipo_dato)
    Bloque     -                [sentencias...]
    Declaracion nombre          [] o [expresion inicial]       int/float/...
    Asignacion nombre           [expresion]
    If         -                [cond, then] o [cond, then, else]
    While      -                [cond, cuerpo]
    For        -                [init, cond, incremento, cuerpo]  (None = vacio)
    Return     -                [] o [expresion]
    Expresion  -                [expr]   (sentencia: ej. llamada a funcion)
    BinOp      operador         [izq, der]
    UnOp       operador         [operando]    ('-' o '!')
    Constante  valor (str/num)  []
    Id         nombre           []
    Llamada    nombre           [argumentos...]
    """
    def __init__(self, tipo, valor=None, hijos=None, linea=0, tipo_dato=None):
        self.tipo = tipo            # que clase de nodo es (ver tabla de arriba)
        self.valor = valor          # dato principal: nombre, operador, numero...
        self.hijos = hijos if hijos is not None else []   # sub-nodos
        self.linea = linea          # linea del codigo fuente (para mensajes de error)
        self.tipo_dato = tipo_dato  # int, float... (solo declaraciones/funciones/params)

    def __repr__(self):
        return f"Nodo({self.tipo}, {self.valor!r}, {len(self.hijos)} hijos)"

    def imprimir(self, nivel=0):
        """Dibuja el arbol con sangria (util para depurar)."""
        print("  " * nivel + f"{self.tipo}" + (f" [{self.valor}]" if self.valor is not None else ""))
        for h in self.hijos:
            if h is not None:
                h.imprimir(nivel + 1)


def a_nodo(obj):
    """Convierte dicts {'tipo','valor','hijos',...} a Nodo (por si el sintactico
    entrega el arbol como diccionarios). Si ya es Nodo, lo deja igual."""
    if obj is None or isinstance(obj, Nodo):
        return obj
    return Nodo(obj["tipo"], obj.get("valor"),
                [a_nodo(h) for h in obj.get("hijos", [])],
                obj.get("linea", 0), obj.get("tipo_dato"))


# =============================================================================
# 2) OPERACIONES DEL TAC
# =============================================================================
# Operador del lenguaje -> nombre de la operacion TAC
OPS_BINARIAS = {
    '+': "ADD", '-': "SUB", '*': "MUL", '/': "DIV", '%': "MOD",
    '<<': "SHL", '>>': "SHR",
    '<': "LT", '<=': "LE", '>': "GT", '>=': "GE", '==': "EQ", '!=': "NE",
    '&&': "AND", '||': "OR",
}
OPS_UNARIAS = {'-': "NEG", '!': "NOT"}

# Inverso (ADD -> '+'), solo se usa para imprimir el TAC de forma legible.
_SIMBOLO = {v: k for k, v in OPS_BINARIAS.items()}
_SIMBOLO.update({"NEG": "-", "NOT": "!"})


class ErrorGeneracion(Exception):
    """Se lanza si el arbol trae un nodo u operador que no conocemos."""
    pass


# =============================================================================
# 3) INSTRUCCION Y PROGRAMA TAC
# =============================================================================
class Instruccion:
    """Una cuadrupla: (op, arg1, arg2, res). Lo que no aplica queda en None.
    Ejemplo:  t1 = b * 2   ->   Instruccion("MUL", "b", "2", "t1")"""
    __slots__ = ("op", "arg1", "arg2", "res")

    def __init__(self, op, arg1=None, arg2=None, res=None):
        self.op, self.arg1, self.arg2, self.res = op, arg1, arg2, res

    def a_tupla(self):
        return (self.op, self.arg1, self.arg2, self.res)

    def __str__(self):
        """Formato legible de cada tipo de instruccion."""
        o, a, b, r = self.op, self.arg1, self.arg2, self.res
        if o == "ASSIGN":      return f"    {r} = {a}"
        if o in _SIMBOLO and b is not None:                      # operacion binaria
            return f"    {r} = {a} {_SIMBOLO[o]} {b}"
        if o in ("NEG", "NOT"): return f"    {r} = {_SIMBOLO[o]}{a}"
        if o == "LABEL":       return f"{r}:"
        if o == "GOTO":        return f"    goto {r}"
        if o == "IF_FALSE":    return f"    ifFalse {a} goto {r}"
        if o == "IF_TRUE":     return f"    if {a} goto {r}"
        if o == "PARAM":       return f"    param {a}"
        if o == "CALL":        return f"    {r} = call {a}, {b}" if r else f"    call {a}, {b}"
        if o == "RETURN":      return f"    return {a}" if a is not None else "    return"
        if o == "FUNC_BEGIN":  return f"func {a}:  ({b} parametros)"
        if o == "FORMAL":      return f"    formal {r}"
        if o == "FUNC_END":    return f"endfunc {a}"
        if o == "DECL":        return f"    decl {a} {r}"
        return f"    {o} {a} {b} {r}"


class TAC:
    """El programa completo en codigo intermedio (una lista de Instruccion)."""
    def __init__(self, instrucciones):
        self.instrucciones = instrucciones

    def a_texto(self):
        """Version legible, ideal para mostrar en la interfaz."""
        return "\n".join(str(i) for i in self.instrucciones)

    def a_tuplas(self):
        """Lista de tuplas (op, arg1, arg2, res): formato para el ensamblador."""
        return [i.a_tupla() for i in self.instrucciones]

    def a_cuadruplas_texto(self):
        """Tabla de cuadruplas numeradas (como se suele presentar en clase)."""
        filas = [f"{'#':>3} | {'op':<10} | {'arg1':<8} | {'arg2':<8} | res"]
        for n, i in enumerate(self.instrucciones):
            filas.append(f"{n:>3} | {i.op:<10} | {str(i.arg1 or ''):<8} | {str(i.arg2 or ''):<8} | {i.res or ''}")
        return "\n".join(filas)

    # Permiten usar:  for instr in tac   y   len(tac)
    def __iter__(self):
        return iter(self.instrucciones)

    def __len__(self):
        return len(self.instrucciones)


# =============================================================================
# 4) EL GENERADOR (recorre el arbol y emite instrucciones)
# =============================================================================
# Idea general: se recorre el arbol de forma recursiva.
#   - Las SENTENCIAS (if, while, asignacion...) emiten instrucciones y no regresan nada.
#   - Las EXPRESIONES (a + b, 5, x...) regresan el "operando" donde quedo su
#     valor: un nombre de variable, una constante, o un temporal (t1, t2...).
class GeneradorTAC:
    def __init__(self):
        self.codigo = []        # instrucciones generadas hasta ahora
        self._ntemp = 0         # contador para nombrar t1, t2, ...
        self._netiq = 0         # contador para nombrar L1, L2, ...
        self.temporales = []    # temporales usados (util para el ensamblador)

    # --- utilidades ------------------------------------------------------
    def _temp(self):
        """Crea un temporal nuevo (t1, t2, ...)."""
        self._ntemp += 1
        t = f"t{self._ntemp}"
        self.temporales.append(t)
        return t

    def _etiqueta(self):
        """Crea una etiqueta nueva (L1, L2, ...). Son unicas en todo el programa."""
        self._netiq += 1
        return f"L{self._netiq}"

    def _emitir(self, op, arg1=None, arg2=None, res=None):
        """Agrega una instruccion al codigo generado."""
        self.codigo.append(Instruccion(op, arg1, arg2, res))

    # --- punto de entrada ------------------------------------------------
    def generar(self, arbol):
        """Recibe la raiz del arbol y regresa un objeto TAC."""
        # Se reinicia todo para poder reutilizar el mismo generador varias veces
        self.codigo, self._ntemp, self._netiq, self.temporales = [], 0, 0, []
        self._sentencia(a_nodo(arbol))
        return TAC(self.codigo)

    # --- sentencias ------------------------------------------------------
    def _sentencia(self, n):
        """Despacha segun el tipo de nodo: Asignacion -> self._s_asignacion, etc.
        Para soportar un nuevo tipo de sentencia solo hay que crear un metodo
        llamado _s_<nombre en minusculas>."""
        if n is None:
            return
        metodo = getattr(self, "_s_" + n.tipo.lower(), None)
        if metodo is None:
            raise ErrorGeneracion(f"Nodo de sentencia desconocido: '{n.tipo}' (linea {n.linea})")
        metodo(n)

    def _s_programa(self, n):
        # Un programa (o un bloque) solo es una lista de sentencias en orden.
        for h in n.hijos:
            self._sentencia(h)

    _s_bloque = _s_programa   # Bloque se comporta igual que Programa

    def _s_funcion(self, n):
        # Separamos el nodo "Parametros" del resto (el cuerpo de la funcion)
        params = [h for h in n.hijos if h and h.tipo.lower() == "parametros"]
        cuerpo = [h for h in n.hijos if h and h.tipo.lower() != "parametros"]
        lista = params[0].hijos if params else []
        self._emitir("FUNC_BEGIN", n.valor, len(lista))
        for p in lista:
            self._emitir("FORMAL", p.tipo_dato, None, p.valor)
        for h in cuerpo:
            self._sentencia(h)
        self._emitir("FUNC_END", n.valor)

    def _s_declaracion(self, n):
        # DECL avisa al ensamblador que existe la variable (para reservar memoria)
        self._emitir("DECL", n.tipo_dato, None, n.valor)
        if n.hijos:   # si tiene valor inicial (int a = 5;) tambien se asigna
            self._asignar(n.valor, n.hijos[0])

    def _s_asignacion(self, n):
        self._asignar(n.valor, n.hijos[0])

    def _asignar(self, nombre, expr):
        # Se pasa 'destino=nombre' para que la expresion escriba DIRECTO en la
        # variable y asi ahorrar un temporal (c = a + b en vez de t1 = a+b; c = t1).
        r = self._expr(expr, destino=nombre)
        if r != nombre:   # si no se escribio directo (ej. c = 5), se copia
            self._emitir("ASSIGN", r, None, nombre)

    def _s_expresion(self, n):
        # Expresion usada como sentencia (ej. imprimir(x);). El resultado se descarta.
        self._expr(n.hijos[0], descartar=True)

    def _s_if(self, n):
        # Estructura generada:
        #   ifFalse cond goto Lelse     (o Lfin si no hay else)
        #   <then>
        #   goto Lfin
        # Lelse: <else>
        # Lfin:
        cond = self._expr(n.hijos[0])
        tiene_else = len(n.hijos) > 2 and n.hijos[2] is not None
        l_fin = self._etiqueta()
        if tiene_else:
            l_else = self._etiqueta()
            self._emitir("IF_FALSE", cond, None, l_else)
            self._sentencia(n.hijos[1])
            self._emitir("GOTO", None, None, l_fin)
            self._emitir("LABEL", None, None, l_else)
            self._sentencia(n.hijos[2])
        else:
            self._emitir("IF_FALSE", cond, None, l_fin)
            self._sentencia(n.hijos[1])
        self._emitir("LABEL", None, None, l_fin)

    def _s_while(self, n):
        # Lini: evalua cond -> si es falsa salta a Lfin -> cuerpo -> vuelve a Lini
        l_ini, l_fin = self._etiqueta(), self._etiqueta()
        self._emitir("LABEL", None, None, l_ini)
        cond = self._expr(n.hijos[0])
        self._emitir("IF_FALSE", cond, None, l_fin)
        self._sentencia(n.hijos[1])
        self._emitir("GOTO", None, None, l_ini)
        self._emitir("LABEL", None, None, l_fin)

    def _s_for(self, n):
        # for (init; cond; incr) cuerpo  ->  init; Lini: cond; cuerpo; incr; goto Lini
        # (n.hijos + [None]*4)[:4] rellena con None lo que falte, porque
        # cualquiera de las 4 partes del for puede venir vacia.
        init, cond, incr, cuerpo = (n.hijos + [None] * 4)[:4]
        l_ini, l_fin = self._etiqueta(), self._etiqueta()
        self._sentencia(init)
        self._emitir("LABEL", None, None, l_ini)
        if cond is not None:      # sin condicion = ciclo infinito
            c = self._expr(cond)
            self._emitir("IF_FALSE", c, None, l_fin)
        self._sentencia(cuerpo)
        self._sentencia(incr)
        self._emitir("GOTO", None, None, l_ini)
        self._emitir("LABEL", None, None, l_fin)

    def _s_return(self, n):
        valor = self._expr(n.hijos[0]) if n.hijos and n.hijos[0] is not None else None
        self._emitir("RETURN", valor)

    # --- expresiones -----------------------------------------------------
    # Regresan el operando donde quedo el resultado (variable, constante o temporal).
    #   destino  : si se da, el resultado se escribe ahi en vez de en un temporal nuevo.
    #   descartar: True cuando nadie usara el resultado (llamada como sentencia).
    def _expr(self, n, destino=None, descartar=False):
        t = n.tipo.lower()

        # Hojas del arbol: no generan codigo, solo regresan su valor/nombre.
        if t in ("constante", "num", "numero"):
            return str(n.valor)
        if t in ("id", "variable", "identificador"):
            return n.valor

        # Operacion binaria: primero se evalua el lado izquierdo y luego el derecho
        # (recursivamente), despues se emite la operacion con sus resultados.
        if t == "binop":
            a = self._expr(n.hijos[0])
            b = self._expr(n.hijos[1])
            if n.valor not in OPS_BINARIAS:
                raise ErrorGeneracion(f"Operador binario desconocido: {n.valor}")
            r = destino or self._temp()
            self._emitir(OPS_BINARIAS[n.valor], a, b, r)
            return r

        # Operacion unaria (-x, !x)
        if t == "unop":
            a = self._expr(n.hijos[0])
            if n.valor == '+':      # +x no cambia nada
                return a
            if n.valor not in OPS_UNARIAS:
                raise ErrorGeneracion(f"Operador unario desconocido: {n.valor}")
            r = destino or self._temp()
            self._emitir(OPS_UNARIAS[n.valor], a, None, r)
            return r

        # Llamada a funcion: se evaluan los argumentos, se empujan con PARAM
        # (en orden) y despues se hace CALL.
        if t == "llamada":
            args = [self._expr(h) for h in n.hijos]       # primero evaluar todos
            for a in args:
                self._emitir("PARAM", a)
            r = None if descartar else (destino or self._temp())
            self._emitir("CALL", n.valor, len(args), r)
            return r

        raise ErrorGeneracion(f"Nodo de expresion desconocido: '{n.tipo}' (linea {n.linea})")