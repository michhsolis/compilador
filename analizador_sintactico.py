"""
Practica 2 - Analizador sintactico (descenso recursivo) y construccion del AST.

ENTRADA : lista de Token que entrega analizador_lexico.analizar(...).tokens
          (debe terminar con el token '$'; si no, se agrega uno virtual).
SALIDA  : un Nodo raiz ("Programa") con el formato que ya espera
          generador_intermedio.GeneradorTAC (ver tabla en la clase Nodo).

Uso desde otros modulos (lo que llama Interfaz.py / main.py):

    from analizador_sintactico import parsear, ErrorSintactico
    arbol = parsear(res.tokens)          # lanza ErrorSintactico si hay errores

Uso con recuperacion (para mostrar TODOS los errores):

    arbol, errores = parsear_con_errores(res.tokens)

GRAMATICA (EBNF).  Los terminales entre comillas son lexemas; los que van en
MAYUSCULAS son categorias del lexico (TipoToken).

    programa      -> { funcion | declaracion } '$'
    funcion       -> TIPO ID '(' [ parametros ] ')' bloque
    parametros    -> 'void' | TIPO ID { ',' TIPO ID }
    bloque        -> '{' { sentencia } '}'
    sentencia     -> declaracion
                   | 'if' '(' expr ')' sentencia [ 'else' sentencia ]
                   | 'while' '(' expr ')' sentencia
                   | 'for' '(' [ init ] ';' [ expr ] ';' [ asign ] ')' sentencia
                   | 'return' [ expr ] ';'
                   | bloque
                   | ID '=' expr ';'
                   | expr ';'                 (ej. llamada a funcion)
                   | ';'                      (sentencia vacia)
    declaracion   -> TIPO ID [ '=' expr ] { ',' ID [ '=' expr ] } ';'
    init          -> TIPO ID [ '=' expr ]  |  asign
    asign         -> ID '=' expr

    Expresiones (de MENOR a MAYOR precedencia, todas asociativas a la izquierda):
    expr    -> or
    or      -> and  { '||' and }
    and     -> igual { '&&' igual }
    igual   -> rel  { ('==' | '!=') rel }
    rel     -> shift { ('<' | '<=' | '>' | '>=') shift }
    shift   -> suma { ('<<' | '>>') suma }
    suma    -> mult { ('+' | '-') mult }
    mult    -> unario { ('*' | '/' | '%') unario }
    unario  -> ('-' | '!' | '+') unario | primario
    primario-> CONSTANTE | ID | ID '(' [ expr { ',' expr } ] ')' | '(' expr ')'

Nota: el lexico clasifica '<<' y '>>' como "multiplicacion" y '==' / '!=' como
"relacional"; aqui la precedencia se decide por el LEXEMA (igual que en C), no
por la categoria, asi que 'a + b << 2' se agrupa como '(a + b) << 2'.
"""
from dataclasses import dataclass

from analizador_lexico import TipoToken, analizar
from generador_intermedio import Nodo


# =============================================================================
# 1) ERRORES
# =============================================================================
@dataclass
class ErrorSint:
    """Un error sintactico con su ubicacion exacta."""
    mensaje: str
    linea: int
    columna: int
    lexema: str

    def __str__(self):
        return (f"Error sintactico (linea {self.linea}, col {self.columna}): "
                f"{self.mensaje}")


class ErrorSintactico(Exception):
    """Se lanza desde parsear() si hubo uno o mas errores.
    .errores guarda la lista completa de ErrorSint."""
    def __init__(self, errores):
        self.errores = errores
        super().__init__("\n".join(str(e) for e in errores))


class _Recuperar(Exception):
    """Uso interno: aborta la sentencia actual para sincronizar (modo panico)."""


# =============================================================================
# 2) TABLAS DE PRECEDENCIA
# =============================================================================
# De menor a mayor precedencia. Cada nivel es el conjunto de lexemas que lo forman.
_NIVELES = [
    {"||"},
    {"&&"},
    {"==", "!="},
    {"<", "<=", ">", ">="},
    {"<<", ">>"},
    {"+", "-"},
    {"*", "/", "%"},
]
_TIPOS_OPERADOR = (TipoToken.OP_ADICION, TipoToken.OP_MULTIPLICACION,
                   TipoToken.OP_LOGICO, TipoToken.OP_RELACIONAL)

# Tokens que indican "aqui empieza una sentencia nueva" (para sincronizar).
_INICIO_SENTENCIA = (TipoToken.TIPO_DE_DATO, TipoToken.IF, TipoToken.WHILE,
                     TipoToken.FOR, TipoToken.RETURN)


class _Tok:
    """Adaptador por si el lexico entrega diccionarios (Token.a_dict())."""
    def __init__(self, d):
        self.tipo, self.lexema = d["tipo"], d["lexema"]
        self.linea, self.columna = d.get("linea", 0), d.get("columna", 0)


def _tipo_constante(lexema):
    """Tipo de dato inferido de una constante (ayuda al semantico)."""
    if lexema.startswith('"'):
        return "string"
    if lexema.startswith("'"):
        return "char"
    if lexema == "pi" or "." in lexema:
        return "float"
    if lexema[:1].isdigit():
        return "int"
    return None


# =============================================================================
# 3) EL PARSER
# =============================================================================
class AnalizadorSintactico:
    def __init__(self, tokens):
        self.toks = [t if hasattr(t, "lexema") else _Tok(t) for t in tokens]
        # Garantiza el '$' final aunque el lexico no lo haya puesto
        if not self.toks or self.toks[-1].tipo != TipoToken.FIN_DE_CADENA:
            ult = self.toks[-1] if self.toks else None
            self.toks.append(_Tok({"tipo": TipoToken.FIN_DE_CADENA, "lexema": "$",
                                   "linea": ult.linea if ult else 1,
                                   "columna": (ult.columna + len(ult.lexema)) if ult else 1}))
        self.i = 0
        self.errores = []

    # --- utilidades de lectura ------------------------------------------
    def _ver(self, k=0):
        """Token k posiciones adelante sin consumirlo (nunca pasa del '$')."""
        return self.toks[min(self.i + k, len(self.toks) - 1)]

    @property
    def _act(self):
        return self._ver()

    def _avanzar(self):
        t = self._act
        if t.tipo != TipoToken.FIN_DE_CADENA:
            self.i += 1
        return t

    def _es(self, tipo, lexema=None, k=0):
        t = self._ver(k)
        return t.tipo == tipo and (lexema is None or t.lexema == lexema)

    def _coincide(self, tipo, lexema=None):
        """Si el token actual es el esperado lo consume y regresa True."""
        if self._es(tipo, lexema):
            self._avanzar()
            return True
        return False

    def _error(self, mensaje, tok=None):
        """Registra el error y aborta la sentencia actual."""
        t = tok or self._act
        self.errores.append(ErrorSint(mensaje, t.linea, t.columna, t.lexema))
        raise _Recuperar()

    def _esperar(self, tipo, descripcion, lexema=None):
        """Consume el token esperado o reporta error."""
        if self._es(tipo, lexema):
            return self._avanzar()
        t = self._act
        encontrado = "fin del programa" if t.tipo == TipoToken.FIN_DE_CADENA else repr(t.lexema)
        self._error(f"se esperaba {descripcion} pero se encontro {encontrado}")

    # --- recuperacion de errores (modo panico) ---------------------------
    def _sincronizar(self, inicio):
        """Salta tokens hasta un punto seguro: despues de ';', antes de '}'
        o antes de una palabra que inicia sentencia. Siempre avanza al menos
        un token para no ciclarse."""
        while True:
            t = self._act
            if t.tipo == TipoToken.FIN_DE_CADENA or t.tipo == TipoToken.LLAVE_DERECHA:
                break
            if t.tipo == TipoToken.PUNTO_Y_COMA:
                self._avanzar()
                break
            if t.tipo in _INICIO_SENTENCIA and self.i > inicio:
                break
            self._avanzar()

    # --- programa --------------------------------------------------------
    def programa(self):
        hijos = []
        while not self._es(TipoToken.FIN_DE_CADENA):
            inicio = self.i
            try:
                hijos.extend(self._elemento_global())
            except _Recuperar:
                self._sincronizar_global(inicio)
        return Nodo("Programa", hijos=hijos, linea=1)

    def _sincronizar_global(self, inicio):
        """A nivel global se salta hasta el siguiente 'tipo' o el fin."""
        while not self._es(TipoToken.FIN_DE_CADENA):
            if self._es(TipoToken.TIPO_DE_DATO) and self.i > inicio:
                break
            self._avanzar()
        if self.i == inicio:
            self._avanzar()

    def _elemento_global(self):
        """funcion  o  declaracion global (se distingue mirando 'tipo ID (')."""
        if not self._es(TipoToken.TIPO_DE_DATO):
            self._error("se esperaba un tipo de dato (inicio de funcion o declaracion) "
                        f"pero se encontro {self._act.lexema!r}")
        if self._es(TipoToken.IDENTIFICADOR, k=1) and self._es(TipoToken.PARENTESIS_IZQUIERDO, k=2):
            return [self._funcion()]
        return self._declaracion()

    # --- funciones -------------------------------------------------------
    def _funcion(self):
        tipo = self._avanzar()                                    # tipo de retorno
        nombre = self._esperar(TipoToken.IDENTIFICADOR, "el nombre de la funcion")
        self._esperar(TipoToken.PARENTESIS_IZQUIERDO, "'('")
        params = Nodo("Parametros", linea=nombre.linea)
        # 'void' solo (f(void)) equivale a sin parametros
        if self._es(TipoToken.TIPO_DE_DATO, "void") and self._es(TipoToken.PARENTESIS_DERECHO, k=1):
            self._avanzar()
        elif not self._es(TipoToken.PARENTESIS_DERECHO):
            while True:
                pt = self._esperar(TipoToken.TIPO_DE_DATO, "el tipo del parametro")
                pn = self._esperar(TipoToken.IDENTIFICADOR, "el nombre del parametro")
                params.hijos.append(Nodo("Param", pn.lexema, linea=pn.linea, tipo_dato=pt.lexema))
                if not self._coincide(TipoToken.COMA):
                    break
        self._esperar(TipoToken.PARENTESIS_DERECHO, "')'")
        cuerpo = self._bloque()
        return Nodo("Funcion", nombre.lexema, [params, cuerpo],
                    linea=nombre.linea, tipo_dato=tipo.lexema)

    # --- bloques y sentencias -------------------------------------------
    def _bloque(self):
        llave = self._esperar(TipoToken.LLAVE_IZQUIERDA, "'{'")
        hijos = []
        while not self._es(TipoToken.LLAVE_DERECHA):
            if self._es(TipoToken.FIN_DE_CADENA):
                self._error(f"falta '}}' para cerrar el bloque abierto en la linea {llave.linea}")
            inicio = self.i
            try:
                hijos.extend(self._sentencia())
            except _Recuperar:
                self._sincronizar(inicio)
        self._avanzar()                                           # consume '}'
        return Nodo("Bloque", hijos=hijos, linea=llave.linea)

    def _sentencia(self):
        """Regresa una LISTA de nodos (una declaracion 'int a, b;' produce 2;
        la sentencia vacia ';' produce 0)."""
        t = self._act
        if t.tipo == TipoToken.TIPO_DE_DATO:
            return self._declaracion()
        if t.tipo == TipoToken.PUNTO_Y_COMA:
            self._avanzar()
            return []
        if t.tipo == TipoToken.LLAVE_IZQUIERDA:
            return [self._bloque()]
        if t.tipo == TipoToken.IF:
            return [self._if()]
        if t.tipo == TipoToken.WHILE:
            return [self._while()]
        if t.tipo == TipoToken.FOR:
            return [self._for()]
        if t.tipo == TipoToken.RETURN:
            return [self._return()]
        if t.tipo == TipoToken.IDENTIFICADOR and self._es(TipoToken.ASIGNACION, k=1):
            n = self._asignacion()
            self._esperar(TipoToken.PUNTO_Y_COMA, "';' al final de la asignacion")
            return [n]
        # Cualquier otra cosa se trata como expresion-sentencia (ej. llamada)
        e = self._expr()
        self._esperar(TipoToken.PUNTO_Y_COMA, "';' al final de la sentencia")
        return [Nodo("Expresion", hijos=[e], linea=t.linea)]

    def _sentencia_unica(self):
        """Cuerpo de if/while/for: una sola sentencia (o None si es ';')."""
        lista = self._sentencia()
        if not lista:
            return None
        return lista[0] if len(lista) == 1 else Nodo("Bloque", hijos=lista, linea=lista[0].linea)

    def _declaracion(self, consumir_pyc=True):
        """TIPO ID [= expr] {, ID [= expr]} ;   ->  lista de nodos Declaracion."""
        tipo = self._avanzar()
        decls = []
        while True:
            nombre = self._esperar(TipoToken.IDENTIFICADOR, "el nombre de la variable")
            hijos = []
            if self._coincide(TipoToken.ASIGNACION):
                hijos.append(self._expr())
            decls.append(Nodo("Declaracion", nombre.lexema, hijos,
                              linea=nombre.linea, tipo_dato=tipo.lexema))
            if not self._coincide(TipoToken.COMA):
                break
        if consumir_pyc:
            self._esperar(TipoToken.PUNTO_Y_COMA, "';' al final de la declaracion")
        return decls

    def _asignacion(self):
        nombre = self._avanzar()                                  # ID
        self._esperar(TipoToken.ASIGNACION, "'='")
        return Nodo("Asignacion", nombre.lexema, [self._expr()], linea=nombre.linea)

    def _if(self):
        t = self._avanzar()
        self._esperar(TipoToken.PARENTESIS_IZQUIERDO, "'(' despues de 'if'")
        cond = self._expr()
        self._esperar(TipoToken.PARENTESIS_DERECHO, "')' despues de la condicion")
        entonces = self._sentencia_unica()
        hijos = [cond, entonces]
        # 'else' se une al 'if' mas cercano (se consume aqui mismo)
        if self._coincide(TipoToken.ELSE):
            hijos.append(self._sentencia_unica())
        return Nodo("If", hijos=hijos, linea=t.linea)

    def _while(self):
        t = self._avanzar()
        self._esperar(TipoToken.PARENTESIS_IZQUIERDO, "'(' despues de 'while'")
        cond = self._expr()
        self._esperar(TipoToken.PARENTESIS_DERECHO, "')' despues de la condicion")
        return Nodo("While", hijos=[cond, self._sentencia_unica()], linea=t.linea)

    def _for(self):
        """For: hijos = [init, cond, incremento, cuerpo]  (None = parte vacia)."""
        t = self._avanzar()
        self._esperar(TipoToken.PARENTESIS_IZQUIERDO, "'(' despues de 'for'")
        # init: declaracion, asignacion o vacio
        init = None
        if self._es(TipoToken.TIPO_DE_DATO):
            decls = self._declaracion(consumir_pyc=False)
            init = decls[0] if len(decls) == 1 else Nodo("Bloque", hijos=decls, linea=t.linea)
        elif self._es(TipoToken.IDENTIFICADOR) and self._es(TipoToken.ASIGNACION, k=1):
            init = self._asignacion()
        self._esperar(TipoToken.PUNTO_Y_COMA, "';' despues de la inicializacion del for")
        cond = None if self._es(TipoToken.PUNTO_Y_COMA) else self._expr()
        self._esperar(TipoToken.PUNTO_Y_COMA, "';' despues de la condicion del for")
        incr = None
        if self._es(TipoToken.IDENTIFICADOR) and self._es(TipoToken.ASIGNACION, k=1):
            incr = self._asignacion()
        self._esperar(TipoToken.PARENTESIS_DERECHO, "')' al final del for")
        return Nodo("For", hijos=[init, cond, incr, self._sentencia_unica()], linea=t.linea)

    def _return(self):
        t = self._avanzar()
        hijos = [] if self._es(TipoToken.PUNTO_Y_COMA) else [self._expr()]
        self._esperar(TipoToken.PUNTO_Y_COMA, "';' despues de return")
        return Nodo("Return", hijos=hijos, linea=t.linea)

    # --- expresiones (un metodo por nivel de precedencia) ------------------
    def _expr(self):
        return self._binaria(0)

    def _binaria(self, nivel):
        if nivel == len(_NIVELES):
            return self._unario()
        izq = self._binaria(nivel + 1)
        # Bucle => asociatividad a la izquierda: a - b - c = (a - b) - c
        while self._act.tipo in _TIPOS_OPERADOR and self._act.lexema in _NIVELES[nivel]:
            op = self._avanzar()
            der = self._binaria(nivel + 1)
            izq = Nodo("BinOp", op.lexema, [izq, der], linea=op.linea)
        return izq

    def _unario(self):
        t = self._act
        if (t.tipo == TipoToken.OP_ADICION) or (t.tipo == TipoToken.OP_LOGICO and t.lexema == "!"):
            self._avanzar()
            return Nodo("UnOp", t.lexema, [self._unario()], linea=t.linea)
        return self._primario()

    def _primario(self):
        t = self._act
        if t.tipo == TipoToken.CONSTANTE:
            self._avanzar()
            return Nodo("Constante", t.lexema, linea=t.linea, tipo_dato=_tipo_constante(t.lexema))
        if t.tipo == TipoToken.IDENTIFICADOR:
            self._avanzar()
            if self._coincide(TipoToken.PARENTESIS_IZQUIERDO):    # llamada a funcion
                args = []
                if not self._es(TipoToken.PARENTESIS_DERECHO):
                    args.append(self._expr())
                    while self._coincide(TipoToken.COMA):
                        args.append(self._expr())
                self._esperar(TipoToken.PARENTESIS_DERECHO, "')' al cerrar la llamada")
                return Nodo("Llamada", t.lexema, args, linea=t.linea)
            return Nodo("Id", t.lexema, linea=t.linea)
        if t.tipo == TipoToken.PARENTESIS_IZQUIERDO:
            self._avanzar()
            e = self._expr()
            self._esperar(TipoToken.PARENTESIS_DERECHO, "')'")
            return e                                              # los parentesis no generan nodo
        encontrado = "fin del programa" if t.tipo == TipoToken.FIN_DE_CADENA else repr(t.lexema)
        self._error(f"se esperaba una expresion (numero, variable o '(') pero se encontro {encontrado}")


# =============================================================================
# 4) FUNCIONES PUBLICAS
# =============================================================================
def parsear_con_errores(tokens):
    """Regresa (arbol, lista_de_ErrorSint). Con errores, el arbol es parcial."""
    p = AnalizadorSintactico(tokens)
    arbol = p.programa()
    return arbol, p.errores


def parsear(tokens):
    """Regresa el AST (Nodo 'Programa'). Lanza ErrorSintactico si hay errores."""
    arbol, errores = parsear_con_errores(tokens)
    if errores:
        raise ErrorSintactico(errores)
    return arbol


def parsear_codigo(codigo_fuente):
    """Atajo: lexico + sintactico a partir del texto fuente."""
    res = analizar(codigo_fuente)
    if res.errores:
        raise ErrorSintactico([ErrorSint(f"error lexico previo: {e.mensaje}", e.linea, e.columna, e.lexema)
                               for e in res.errores])
    return parsear(res.tokens)


if __name__ == "__main__":
    import sys
    texto = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else sys.stdin.read()
    try:
        parsear_codigo(texto).imprimir()
    except ErrorSintactico as e:
        print(e)