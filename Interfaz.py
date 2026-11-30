import io
from contextlib import redirect_stdout

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from analizador_lexico import analizar, TipoToken
from generador_intermedio import GeneradorTAC, Nodo, ErrorGeneracion
# [CAMBIO 11 - Poncho] Ensamblador (Practica 4): TAC -> pseudo-ensamblador + simulador
from generador_ensamblador import traducir, ErrorEnsamblador, ErrorEjecucion
from generador_ensamblador import ejecutar as simular_asm


# [CAMBIO 1] Tambien se importa ErrorSintactico. Si el sintactico no esta, se define
# una clase vacia para que el 'except ErrorSintactico' de mas abajo no falle.
try:
    import analizador_sintactico
    from analizador_sintactico import ErrorSintactico
except ImportError:
    analizador_sintactico = None

    class ErrorSintactico(Exception):
        pass


# [CAMBIO 6 - Gil] Analizador semantico (Practica 3). Mismo esquema: si no esta,
# la interfaz sigue funcionando sin la validacion semantica.
try:
    import analizador_semantico
except ImportError:
    analizador_semantico = None


def arbol_de_ejemplo():
    """Arbol armado a mano (equivale a pruebas/prueba1.txt). Se usa solo
    mientras el analizador sintactico no este integrado."""
    I, C = (lambda v: Nodo("Id", v)), (lambda v: Nodo("Constante", v))
    B = lambda o, a, b: Nodo("BinOp", o, [a, b])
    return Nodo("Programa", hijos=[Nodo("Funcion", "main", tipo_dato="int", hijos=[
        Nodo("Parametros"),
        Nodo("Bloque", hijos=[
            Nodo("Declaracion", "a", [C(5)], tipo_dato="int"),
            Nodo("Declaracion", "b", [C(3)], tipo_dato="int"),
            Nodo("Declaracion", "c", tipo_dato="int"),
            Nodo("Asignacion", "c", [B('+', I("a"), B('*', I("b"), C(2)))]),
            Nodo("If", hijos=[
                B('&&', B('>', I("c"), C(10)), B('!=', I("a"), C(0))),
                Nodo("Bloque", hijos=[Nodo("Asignacion", "c", [B('-', I("c"), C(1))])]),
                Nodo("Bloque", hijos=[Nodo("Asignacion", "c", [C(0)])])]),
            Nodo("While", hijos=[
                B('>', I("a"), C(0)),
                Nodo("Bloque", hijos=[Nodo("Asignacion", "a", [B('-', I("a"), C(1))])])]),
            Nodo("Return", hijos=[I("c")]),
        ])])])


# [CAMBIO 2] Nodo.imprimir() escribe en consola; aqui se captura ese texto para
# mostrarlo en una pestana (sin modificar generador_intermedio.py).
def arbol_a_texto(arbol):
    buf = io.StringIO()
    with redirect_stdout(buf):
        arbol.imprimir()
    return buf.getvalue()


class Interfaz(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Compilador - Practica 1: Lexico y Codigo Intermedio")
        self.geometry("1000x620")
        self.resultado = None          # ultimo ResultadoLexico
        self.tac = None                # [CAMBIO 12 - Poncho] ultimo TAC generado
        self.asm = None                # [CAMBIO 12 - Poncho] ultimo ensamblado generado
        self._crear_widgets()

    # ------------------------------------------------------------ construccion
    def _crear_widgets(self):
        # Barra de botones
        barra = ttk.Frame(self, padding=5)
        barra.pack(fill="x")
        ttk.Button(barra, text="Abrir archivo", command=self.abrir_archivo).pack(side="left", padx=2)
        ttk.Button(barra, text="Analizar lexico", command=self.analizar_lexico).pack(side="left", padx=2)
        # [CAMBIO 3] Nuevo boton: lexico + sintactico, muestra el AST
        ttk.Button(barra, text="Generar AST", command=self.generar_ast).pack(side="left", padx=2)
        # [CAMBIO 7 - Gil] Nuevo boton: lexico + sintactico + semantico
        ttk.Button(barra, text="Analisis semantico", command=self.analisis_semantico).pack(side="left", padx=2)
        ttk.Button(barra, text="Generar TAC", command=self.generar_tac).pack(side="left", padx=2)
        # [CAMBIO 13 - Poncho] Botones del ensamblador (Practica 4)
        ttk.Button(barra, text="Generar ASM", command=self.generar_ensamblador).pack(side="left", padx=2)
        ttk.Button(barra, text="Ejecutar", command=self.ejecutar_programa).pack(side="left", padx=2)
        ttk.Button(barra, text="Guardar ASM", command=self.guardar_asm).pack(side="left", padx=2)
        ttk.Button(barra, text="Limpiar", command=self.limpiar).pack(side="left", padx=2)

        # Dividir la ventana: editor a la izquierda, resultados a la derecha
        panel = ttk.PanedWindow(self, orient="horizontal")
        panel.pack(fill="both", expand=True, padx=5, pady=5)

        # --- Editor de codigo
        izq = ttk.LabelFrame(panel, text="Codigo fuente")
        self.editor = tk.Text(izq, font=("Consolas", 11), undo=True, wrap="none", width=40)
        sb = ttk.Scrollbar(izq, command=self.editor.yview)
        self.editor.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.editor.pack(fill="both", expand=True)
        self.editor.tag_configure("error", background="#ffb3b3")   # resalta errores
        panel.add(izq, weight=1)

        # --- Pestanas de resultados
        der = ttk.Notebook(panel)
        panel.add(der, weight=2)

        # Pestana 1: tabla de tokens
        tab_tok = ttk.Frame(der)
        cols = ("n", "lexema", "categoria", "linea", "col")
        self.tabla = ttk.Treeview(tab_tok, columns=cols, show="headings")
        for c, t, w in [("n", "#", 40), ("lexema", "Lexema", 120),
                        ("categoria", "Categoria", 200), ("linea", "Linea", 60), ("col", "Col", 60)]:
            self.tabla.heading(c, text=t)
            self.tabla.column(c, width=w, anchor="w")
        self.tabla.tag_configure("error", background="#ffb3b3")
        sb2 = ttk.Scrollbar(tab_tok, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=sb2.set)
        sb2.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        der.add(tab_tok, text="Tokens")

        # Pestanas de texto: conteo, errores y TAC
        self.txt_conteo = self._pestana_texto(der, "Conteo")
        self.txt_errores = self._pestana_texto(der, "Errores")
        self.txt_tac = self._pestana_texto(der, "Codigo intermedio (TAC)")
        # [CAMBIO 4] Pestana nueva AL FINAL (indice 4) para no mover los indices
        # existentes: Tokens=0, Conteo=1, Errores=2, TAC=3, AST=4
        self.txt_ast = self._pestana_texto(der, "AST")
        # [CAMBIO 8 - Gil] Pestanas nuevas al final: Semantico=5, Tabla de simbolos=6
        self.txt_semantico = self._pestana_texto(der, "Semantico")
        tab_sim = ttk.Frame(der)
        cols = ("n", "nombre", "categoria", "tipo", "ambito", "nivel", "linea")
        self.tabla_sim = ttk.Treeview(tab_sim, columns=cols, show="headings")
        for c, t, w in [("n", "#", 40), ("nombre", "Nombre", 110), ("categoria", "Categoria", 90),
                        ("tipo", "Tipo", 130), ("ambito", "Ambito", 140), ("nivel", "Nivel", 50),
                        ("linea", "Linea", 50)]:
            self.tabla_sim.heading(c, text=t)
            self.tabla_sim.column(c, width=w, anchor="w")
        sb3 = ttk.Scrollbar(tab_sim, command=self.tabla_sim.yview)
        self.tabla_sim.configure(yscrollcommand=sb3.set)
        sb3.pack(side="right", fill="y")
        self.tabla_sim.pack(fill="both", expand=True)
        der.add(tab_sim, text="Tabla de simbolos")
        # [CAMBIO 14 - Poncho] Pestanas nuevas al final: Ensamblador=7, Ejecucion=8
        self.txt_asm = self._pestana_texto(der, "Ensamblador (ASM)")
        self.txt_ejecucion = self._pestana_texto(der, "Ejecucion")
        self.notebook = der

        # Barra de estado (abajo)
        self.estado = tk.StringVar(value="Escribe o abre un codigo y presiona 'Analizar lexico'.")
        ttk.Label(self, textvariable=self.estado, relief="sunken", anchor="w").pack(fill="x", side="bottom")

    def _pestana_texto(self, notebook, titulo):
        """Crea una pestana con un cuadro de texto de solo lectura."""
        frame = ttk.Frame(notebook)
        txt = tk.Text(frame, font=("Consolas", 11), state="disabled", wrap="none")
        sb = ttk.Scrollbar(frame, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)
        notebook.add(frame, text=titulo)
        return txt

    @staticmethod
    def _escribir(txt, contenido):
        """Reemplaza el contenido de un Text de solo lectura."""
        txt.configure(state="normal")
        txt.delete("1.0", "end")
        txt.insert("1.0", contenido)
        txt.configure(state="disabled")

    # ---------------------------------------------------------------- acciones
    def abrir_archivo(self):
        ruta = filedialog.askopenfilename(filetypes=[("Texto", "*.txt"), ("Todos", "*.*")])
        if ruta:
            with open(ruta, encoding="utf-8") as f:
                self.editor.delete("1.0", "end")
                self.editor.insert("1.0", f.read())
            self.estado.set(f"Archivo cargado: {ruta}")

    def analizar_lexico(self):
        codigo = self.editor.get("1.0", "end-1c")
        if not codigo.strip():
            messagebox.showwarning("Aviso", "No hay codigo para analizar.")
            return
        self.resultado = analizar(codigo)
        res = self.resultado

        # Tabla de tokens (los errores salen en rojo)
        self.tabla.delete(*self.tabla.get_children())
        for i, t in enumerate(res.tokens, 1):
            etiqueta = ("error",) if t.tipo == TipoToken.ERROR else ()
            self.tabla.insert("", "end", values=(i, t.lexema, t.categoria, t.linea, t.columna), tags=etiqueta)

        # Conteo por categoria
        lineas = [f"{k}: {v}" for k, v in res.conteo.items()]
        lineas.append(f"\nTotal de tokens: {res.total_tokens}")
        self._escribir(self.txt_conteo, "\n".join(lineas))

        # Errores, y resaltado en el editor
        self.editor.tag_remove("error", "1.0", "end")
        if res.errores:
            self._escribir(self.txt_errores, "\n".join(str(e) for e in res.errores))
            for e in res.errores:
                ini = f"{e.linea}.{e.columna - 1}"
                self.editor.tag_add("error", ini, f"{ini}+{len(e.lexema)}c")
        else:
            self._escribir(self.txt_errores, "Sin errores lexicos.")

        self.estado.set(f"Lexico: {res.total_tokens} tokens validos, {res.total_errores} errores.")
        self.notebook.select(0)

    # [CAMBIO 5] Metodos nuevos para el sintactico ---------------------------
    def _parsear(self):
        """Lexico + sintactico. Regresa (arbol, aviso) o None si hubo errores
        (los errores ya quedaron en la pestana 'Errores' y resaltados)."""
        self.analizar_lexico()
        if self.resultado is None:
            return None
        if self.resultado.errores:
            messagebox.showerror("Errores lexicos", "Corrige los errores lexicos antes de continuar.")
            return None

        if analizador_sintactico is None:
            return arbol_de_ejemplo(), \
                "(Sintactico aun no integrado: ARBOL DE EJEMPLO, no del codigo escrito)\n\n"
        try:
            return analizador_sintactico.parsear(self.resultado.tokens), ""
        except ErrorSintactico as e:
            self._escribir(self.txt_errores, "\n".join(str(x) for x in e.errores))
            for x in e.errores:                      # resalta cada error en el editor
                ini = f"{x.linea}.{max(x.columna - 1, 0)}"
                self.editor.tag_add("error", ini, f"{ini}+{max(len(x.lexema), 1)}c")
            self.estado.set(f"Sintactico: {len(e.errores)} error(es).")
            self.notebook.select(2)                  # pestana Errores
            messagebox.showerror("Errores sintacticos",
                                 f"Se encontraron {len(e.errores)} error(es). Ver pestana 'Errores'.")
            return None

    def generar_ast(self):
        r = self._parsear()
        if r is None:
            return
        arbol, aviso = r
        self._escribir(self.txt_ast, aviso + arbol_a_texto(arbol))
        self._escribir(self.txt_errores, "Sin errores lexicos ni sintacticos.")
        self.estado.set("AST generado." + (" (arbol de ejemplo)" if aviso else ""))
        self.notebook.select(4)

    # [CAMBIO 9 - Gil] Metodos nuevos para el semantico ---------------------
    def _validar(self):
        """Lexico + sintactico + semantico. Regresa (arbol, aviso) o None si hubo
        errores semanticos (quedan en la pestana 'Errores' y resaltados)."""
        r = self._parsear()
        if r is None or analizador_semantico is None:
            return r
        arbol, aviso = r
        res = analizador_semantico.analizar_semantico(arbol)

        # Pestana Semantico, tabla de simbolos y AST decorado (con tipos)
        self._escribir(self.txt_semantico, analizador_semantico.reporte(res))
        self.tabla_sim.delete(*self.tabla_sim.get_children())
        for i, s in enumerate(res.simbolos, 1):
            self.tabla_sim.insert("", "end", values=(i, s.nombre, s.categoria, s.tipo_texto(),
                                                      s.ambito, s.nivel, s.linea))
        self._escribir(self.txt_ast, aviso + analizador_semantico.arbol_texto(arbol))

        if not res.ok:
            self._escribir(self.txt_errores, "\n".join(str(e) for e in res.errores))
            for e in res.errores:                     # el AST solo trae linea: se resalta completa
                if e.linea > 0:
                    self.editor.tag_add("error", f"{e.linea}.0", f"{e.linea}.end")
            self.estado.set(f"Semantico: {len(res.errores)} error(es).")
            self.notebook.select(2)                   # pestana Errores
            messagebox.showerror("Errores semanticos",
                                 f"Se encontraron {len(res.errores)} error(es). Ver pestana 'Errores'.")
            return None
        return arbol, aviso

    def analisis_semantico(self):
        r = self._validar()
        if r is None:
            return
        self._escribir(self.txt_errores, "Sin errores lexicos, sintacticos ni semanticos.")
        self.estado.set("Analisis semantico correcto.")
        self.notebook.select(5)

    def generar_tac(self):
        # [CAMBIO 10 - Gil] Lexico + sintactico + semantico: si el programa tiene
        # errores semanticos ya no se genera el TAC.
        self.tac = None                               # [CAMBIO 12 - Poncho] se llena solo si todo sale bien
        r = self._validar()
        if r is None:
            return
        arbol, aviso = r

        try:
            tac = GeneradorTAC().generar(arbol)
        except ErrorGeneracion as e:
            messagebox.showerror("Error al generar TAC", str(e))
            return
        except Exception as e:
            messagebox.showerror("Error", f"{type(e).__name__}: {e}")
            return

        if analizador_semantico is None:              # si hay semantico, ya mostro el AST decorado
            self._escribir(self.txt_ast, aviso + arbol_a_texto(arbol))
        self.tac = tac                                # [CAMBIO 12 - Poncho]
        self._escribir(self.txt_errores, "Sin errores lexicos, sintacticos ni semanticos.")
        self._escribir(self.txt_tac, aviso + tac.a_texto() + "\n\n--- Cuadruplas ---\n" + tac.a_cuadruplas_texto())
        self.estado.set(f"TAC generado: {len(tac)} instrucciones." + (" (arbol de ejemplo)" if aviso else ""))
        self.notebook.select(3)

    # [CAMBIO 15 - Poncho] Metodos nuevos para el ensamblador (Practica 4) --------
    def generar_ensamblador(self):
        """Corre lexico -> sintactico -> semantico -> TAC (generar_tac ya valida y
        muestra los errores) y traduce el TAC a pseudo-ensamblador."""
        self.asm = None
        self.generar_tac()
        if self.tac is None:                  # hubo errores en alguna fase anterior
            return None
        try:
            asm = traducir(self.tac)
        except ErrorEnsamblador as e:
            messagebox.showerror("Error al generar ensamblador", str(e))
            return None
        self.asm = asm
        self._escribir(self.txt_asm, asm.a_texto())
        self.estado.set(f"Ensamblador generado: {asm.total_instrucciones} instrucciones.")
        self.notebook.select(7)
        return asm

    def ejecutar_programa(self):
        """Genera el ensamblador y lo ejecuta en el simulador."""
        asm = self.generar_ensamblador()
        if asm is None:
            return
        try:
            res = simular_asm(asm)
        except ErrorEjecucion as e:
            self._escribir(self.txt_ejecucion, f"Error en tiempo de ejecucion: {e}")
            self.estado.set("Error en tiempo de ejecucion.")
            self.notebook.select(8)
            messagebox.showerror("Error de ejecucion", str(e))
            return
        self._escribir(self.txt_ejecucion, res.a_texto())
        self.estado.set(f"Ejecucion terminada: main devolvio {res.valor_retorno}.")
        self.notebook.select(8)

    def guardar_asm(self):
        """Guarda el ultimo ensamblador generado en un archivo .asm."""
        if self.asm is None:
            messagebox.showwarning("Aviso", "Primero genera el ensamblador (boton 'Generar ASM').")
            return
        ruta = filedialog.asksaveasfilename(defaultextension=".asm",
                                            filetypes=[("Ensamblador", "*.asm"), ("Todos", "*.*")])
        if ruta:
            self.asm.guardar(ruta)
            self.estado.set(f"Ensamblador guardado en: {ruta}")

    def limpiar(self):
        self.editor.delete("1.0", "end")
        self.tabla.delete(*self.tabla.get_children())
        for t in (self.txt_conteo, self.txt_errores, self.txt_tac, self.txt_ast,   # + txt_ast
                  self.txt_semantico,                                                  # + Gil
                  self.txt_asm, self.txt_ejecucion):                                   # + Poncho
            self._escribir(t, "")
        self.tabla_sim.delete(*self.tabla_sim.get_children())
        self.resultado = None
        self.tac = self.asm = None                     # + Poncho
        self.estado.set("Listo.")


if __name__ == "__main__":
    Interfaz().mainloop()
