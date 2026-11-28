
from dataclasses import dataclass, field


# =============================================================================
# 1) CATEGORIAS DE TOKENS
# =============================================================================
# Cada categoria tiene un numero entero. Los demas modulos (sintactico, etc.)
# deben usar estos mismos numeros/nombres para entenderse entre si.
class TipoToken:
    TIPO_DE_DATO = 0         # int, float, char, void, string
    IDENTIFICADOR = 1        # nombres de variables y funciones
    CONSTANTE = 2            # numeros, cadenas, caracteres, pi
    PUNTO_Y_COMA = 3         # ;
    COMA = 4                 # ,
    PARENTESIS_IZQUIERDO = 5 # (
    PARENTESIS_DERECHO = 6   # )
    LLAVE_IZQUIERDA = 7      # {
    LLAVE_DERECHA = 8        # }
    ASIGNACION = 9           # =
    IF = 10
    WHILE = 11
    RETURN = 12
    ELSE = 13
    FOR = 14
    OP_ADICION = 15          # +  -
    OP_MULTIPLICACION = 16   # *  /  %  <<  >>
    OP_LOGICO = 17           # && || !
    OP_RELACIONAL = 18       # < <= > >= == !=
    FIN_DE_CADENA = 19       # $  (marca el final del programa)
    ERROR = -1               # cualquier cosa que no pertenece al lenguaje


# Nombre  de cada categoria, para mostrar en pantalla o en la interfaz.
NOMBRES_TOKEN = {
    TipoToken.TIPO_DE_DATO: "Tipo de Dato",
    TipoToken.IDENTIFICADOR: "Identificador",
    TipoToken.CONSTANTE: "Constante",
    TipoToken.PUNTO_Y_COMA: "Punto y coma",
    TipoToken.COMA: "Coma",
    TipoToken.PARENTESIS_IZQUIERDO: "Parentesis Izquierdo",
    TipoToken.PARENTESIS_DERECHO: "Parentesis Derecho",
    TipoToken.LLAVE_IZQUIERDA: "Llave Izquierda",
    TipoToken.LLAVE_DERECHA: "Llave Derecha",
    TipoToken.ASIGNACION: "Asignacion",
    TipoToken.IF: "Palabra Reservada (if)",
    TipoToken.WHILE: "Palabra Reservada (while)",
    TipoToken.RETURN: "Palabra Reservada (return)",
    TipoToken.ELSE: "Palabra Reservada (else)",
    TipoToken.FOR: "Palabra Reservada (for)",
    TipoToken.OP_ADICION: "Operador de Adicion",
    TipoToken.OP_MULTIPLICACION: "Operador de Multiplicacion",
    TipoToken.OP_LOGICO: "Operador Logico",
    TipoToken.OP_RELACIONAL: "Operador Relacional",
    TipoToken.FIN_DE_CADENA: "Fin de Cadena",
    TipoToken.ERROR: "ERROR LEXICO",
}

# Diccionario inverso: numero -> nombre simbolico (ej. 15 -> "OP_ADICION").
# Se construye automaticamente recorriendo los atributos de TipoToken.
_NOMBRE_SIMBOLICO = {v: k for k, v in vars(TipoToken).items()
                     if k.isupper() and isinstance(v, int)}

# Palabras que el lenguaje reconoce como tipos de dato.
TIPOS_DE_DATO = ("int", "float", "char", "void", "string")

# Palabras reservadas -> su categoria. Si un identificador coincide con una de
# estas palabras, deja de ser identificador y se convierte en la palabra reservada.
PALABRAS_RESERVADAS = {
    "if": TipoToken.IF,
    "while": TipoToken.WHILE,
    "return": TipoToken.RETURN,
    "else": TipoToken.ELSE,
    "for": TipoToken.FOR,
}

# Simbolos de UN solo caracter que siempre significan lo mismo.
# (Los que pueden tener 2 caracteres, como <= o &&, se tratan aparte.)
_SIMBOLOS_SIMPLES = {
    '(': TipoToken.PARENTESIS_IZQUIERDO,
    ')': TipoToken.PARENTESIS_DERECHO,
    '{': TipoToken.LLAVE_IZQUIERDA,
    '}': TipoToken.LLAVE_DERECHA,
    ';': TipoToken.PUNTO_Y_COMA,
    ',': TipoToken.COMA,
    '+': TipoToken.OP_ADICION,
    '-': TipoToken.OP_ADICION,
    '*': TipoToken.OP_MULTIPLICACION,
    '%': TipoToken.OP_MULTIPLICACION,
    '#': TipoToken.CONSTANTE,
}


# =============================================================================
# 2) ESTRUCTURAS DE DATOS (lo que el analizador entrega a los demas modulos)
# =============================================================================
@dataclass
class Token:
    """Una pieza reconocida del codigo fuente."""
    tipo: int        # categoria (valor de TipoToken)
    lexema: str      # el texto exacto encontrado, ej. "while" o "<="
    linea: int       # linea donde empieza (la primera es la 1)
    columna: int     # columna donde empieza (la primera es la 1)

    @property
    def categoria(self):
        """Nombre legible, ej. 'Operador de Adicion'."""
        return NOMBRES_TOKEN[self.tipo]

    @property
    def nombre_tipo(self):
        """Nombre simbolico, ej. 'OP_ADICION'. Util para el sintactico."""
        return _NOMBRE_SIMBOLICO[self.tipo]

    def a_dict(self):
        """Version en diccionario (por si otro modulo la prefiere asi)."""
        return {"lexema": self.lexema, "tipo": self.tipo,
                "categoria": self.categoria,
                "linea": self.linea, "columna": self.columna}

    def __str__(self):
        return f"{self.lexema!r:12} -> {self.categoria} (l.{self.linea}, c.{self.columna})"


@dataclass
class ErrorLexico:
    """Un problema encontrado, con su ubicacion exacta."""
    lexema: str
    linea: int
    columna: int
    mensaje: str

    def __str__(self):
        return f"Error lexico (linea {self.linea}, col {self.columna}): {self.mensaje} -> {self.lexema!r}"


@dataclass
class ResultadoLexico:
    """Todo lo que regresa analizar(): tokens, errores y estadisticas."""
    tokens: list = field(default_factory=list)
    errores: list = field(default_factory=list)
    conteo: dict = field(default_factory=dict)   # {nombre_categoria: cantidad}

    @property
    def total_errores(self):
        return len(self.errores)

    @property
    def total_tokens(self):
        return sum(self.conteo.values())


# =============================================================================
# 3) FUNCIONES AUXILIARES PARA CLASIFICAR CARACTERES
# =============================================================================
def es_letra(c):
    # El guion bajo cuenta como letra (permite nombres como mi_variable).
    return ('a' <= c <= 'z') or ('A' <= c <= 'Z') or c == '_'


def es_digito(c):
    return '0' <= c <= '9'


# =============================================================================
# 4) EL ESCANER (recorre el codigo caracter por caracter)
# =============================================================================
class AnalizadorLexico:
    def __init__(self, codigo):
        self.codigo = codigo
        self.pos = 0      # posicion actual dentro del texto
        self.linea = 1    # linea actual (para reportar errores)
        self.col = 1      # columna actual

    # --- utilidades de lectura -------------------------------------------
    def _ver(self, k=0):
        """Mira el caracter k posiciones adelante SIN consumirlo.
        Si ya no hay texto, regresa '' (cadena vacia) en lugar de fallar."""
        i = self.pos + k
        return self.codigo[i] if i < len(self.codigo) else ''

    def _avanzar(self):
        """Consume un caracter y actualiza linea/columna."""
        c = self.codigo[self.pos]
        self.pos += 1
        if c == '\n':          # salto de linea: sube la linea y reinicia columna
            self.linea += 1
            self.col = 1
        else:
            self.col += 1
        return c

    def _saltar_espacios_y_comentarios(self):
        """Ignora todo lo que no genera tokens: espacios, tabs, saltos de
        linea y comentarios (// de una linea y /* ... */ de bloque)."""
        while self.pos < len(self.codigo):
            c = self._ver()
            if c in ' \t\r\n':
                self._avanzar()
            elif c == '/' and self._ver(1) == '/':          # comentario de linea
                while self._ver() not in ('', '\n'):
                    self._avanzar()
            elif c == '/' and self._ver(1) == '*':          # comentario de bloque
                self._avanzar(); self._avanzar()            # consume "/*"
                while self.pos < len(self.codigo) and not (self._ver() == '*' and self._ver(1) == '/'):
                    self._avanzar()
                if self.pos < len(self.codigo):
                    self._avanzar(); self._avanzar()        # consume "*/"
            else:
                break   # encontramos algo que si es parte del codigo

    # --- obtener el siguiente token --------------------------------------
    def siguiente_token(self):
        """Reconoce y regresa el siguiente token. Regresa None si ya se
        acabo el texto. El orden de los 'if' importa: se revisan de los
        casos mas simples a los mas complejos."""
        self._saltar_espacios_y_comentarios()
        if self.pos >= len(self.codigo):
            return None

        # Guardamos donde EMPIEZA el token (para reportar linea/columna).
        lin, col = self.linea, self.col
        c = self._ver()

        def tok(tipo, lexema):
            # Atajo para crear el Token con la posicion de inicio.
            return Token(tipo, lexema, lin, col)

        # Fin de cadena
        if c == '$':
            self._avanzar()
            return tok(TipoToken.FIN_DE_CADENA, "$")

        # Simbolos de un solo caracter (parentesis, llaves, ; , + - * % #)
        if c in _SIMBOLOS_SIMPLES:
            self._avanzar()
            return tok(_SIMBOLOS_SIMPLES[c], c)

        # '/' (los comentarios ya se descartaron arriba, asi que aqui es division)
        if c == '/':
            self._avanzar()
            return tok(TipoToken.OP_MULTIPLICACION, "/")

        # '<' y '>' : pueden ser  <  <=  <<   /   >  >=  >>
        if c in '<>':
            self._avanzar()
            sig = self._ver()          # miramos el caracter que sigue
            if sig == c:               # << o >>
                self._avanzar()
                return tok(TipoToken.OP_MULTIPLICACION, c + c)
            if sig == '=':             # <= o >=
                self._avanzar()
                return tok(TipoToken.OP_RELACIONAL, c + "=")
            return tok(TipoToken.OP_RELACIONAL, c)

        # '=' : asignacion (=) o comparacion (==)
        if c == '=':
            self._avanzar()
            if self._ver() == '=':
                self._avanzar()
                return tok(TipoToken.OP_RELACIONAL, "==")
            return tok(TipoToken.ASIGNACION, "=")

        # '!' : diferente (!=) o negacion logica (!)
        if c == '!':
            self._avanzar()
            if self._ver() == '=':
                self._avanzar()
                return tok(TipoToken.OP_RELACIONAL, "!=")
            return tok(TipoToken.OP_LOGICO, "!")          # NOT

        # '&' y '|' : solo son validos dobles (&& y ||). Uno solo es error.
        if c in '&|':
            self._avanzar()
            if self._ver() == c:
                self._avanzar()
                return tok(TipoToken.OP_LOGICO, c + c)
            return tok(TipoToken.ERROR, c)

        # Cadenas "..." y caracteres '...' (se consideran constantes)
        if c in '"\'':
            lexema = self._avanzar()                      # comilla de apertura
            while self._ver() not in ('', '\n', c):       # leer hasta cerrar
                lexema += self._avanzar()
            if self._ver() == c:                          # si cerro, es valida
                lexema += self._avanzar()
                return tok(TipoToken.CONSTANTE, lexema)
            return tok(TipoToken.ERROR, lexema)           # nunca se cerro -> error

        # Constantes numericas: enteras (12) o con punto decimal (3.14)
        if es_digito(c):
            lexema = ""
            while es_digito(self._ver()):
                lexema += self._avanzar()
            # Parte decimal: el '.' solo cuenta si le sigue un digito
            if self._ver() == '.' and es_digito(self._ver(1)):
                lexema += self._avanzar()
                while es_digito(self._ver()):
                    lexema += self._avanzar()
            # Un numero pegado a letras (ej. 12abc) es un error
            if es_letra(self._ver()):
                while es_letra(self._ver()) or es_digito(self._ver()):
                    lexema += self._avanzar()
                return tok(TipoToken.ERROR, lexema)
            return tok(TipoToken.CONSTANTE, lexema)

        # Identificadores, palabras reservadas, tipos de dato y "pi".
        # Se lee la palabra completa y despues se decide de que tipo es.
        if es_letra(c):
            lexema = ""
            while es_letra(self._ver()) or es_digito(self._ver()):
                lexema += self._avanzar()
            if lexema in TIPOS_DE_DATO:
                return tok(TipoToken.TIPO_DE_DATO, lexema)
            if lexema in PALABRAS_RESERVADAS:
                return tok(PALABRAS_RESERVADAS[lexema], lexema)
            if lexema == "pi":
                return tok(TipoToken.CONSTANTE, lexema)
            return tok(TipoToken.IDENTIFICADOR, lexema)

        # Si llegamos aqui, el caracter no pertenece al lenguaje (ej. @ ? ~)
        self._avanzar()
        return tok(TipoToken.ERROR, c)


# =============================================================================
# 5) FUNCIONES PUBLICAS (las que usan los demas modulos)
# =============================================================================
def analizar(codigo_fuente):
    """Analiza TODO el codigo y regresa un ResultadoLexico.
    Siempre termina la lista con un token FIN_DE_CADENA ('$'), aunque el
    usuario no lo haya escrito."""
    lex = AnalizadorLexico(codigo_fuente)
    res = ResultadoLexico()

    while True:
        t = lex.siguiente_token()
        if t is None:    # se acabo el texto sin '$': lo agregamos nosotros
            t = Token(TipoToken.FIN_DE_CADENA, "$", lex.linea, lex.col)
        res.tokens.append(t)

        if t.tipo == TipoToken.ERROR:
            # Elegimos un mensaje segun como empieza el lexema erroneo
            if t.lexema[:1] in '"\'':
                msg = "cadena/caracter sin cerrar"
            elif t.lexema[:1].isdigit():
                msg = "constante numerica mal formada"
            else:
                msg = "simbolo no valido"
            res.errores.append(ErrorLexico(t.lexema, t.linea, t.columna, msg))
        else:
            # Solo los tokens validos entran al conteo por categoria
            res.conteo[t.categoria] = res.conteo.get(t.categoria, 0) + 1

        if t.tipo == TipoToken.FIN_DE_CADENA:
            break
    return res


def formatear_resultado(res):
    """Convierte el resultado en texto listo para mostrar (consola o Tkinter)."""
    out = ["===== LISTA DE TOKENS (Lexema -> Categoria) ====="]
    out += [str(t) for t in res.tokens]
    out.append("\n===== CONTEO POR CATEGORIA =====")
    out += [f"{k}: {v}" for k, v in res.conteo.items()]
    out.append("\n===== ERRORES =====")
    out += [str(e) for e in res.errores] or ["(ninguno)"]
    out.append(f"\nTotal de tokens: {res.total_tokens} | Errores: {res.total_errores}")
    return "\n".join(out)



if __name__ == "__main__":
    import sys
    texto = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else sys.stdin.read()
    print(formatear_resultado(analizar(texto)))