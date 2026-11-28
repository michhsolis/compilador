
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from analizador_lexico import analizar, TipoToken
from generador_intermedio import GeneradorTAC, Nodo, ErrorGeneracion


try:
    import analizador_sintactico
except ImportError:
    analizador_sintactico = None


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


class Interfaz(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Compilador - Practica 1: Lexico y Codigo Intermedio")
        self.geometry("1000x620")
        self.resultado = None          # ultimo ResultadoLexico
        self._crear_widgets()

    # ------------------------------------------------------------ construccion
    def _crear_widgets(self):
        # Barra de botones
        barra = ttk.Frame(self, padding=5)
        barra.pack(fill="x")
        ttk.Button(barra, text="Abrir archivo", command=self.abrir_archivo).pack(side="left", padx=2)
        ttk.Button(barra, text="Analizar lexico", command=self.analizar_lexico).pack(side="left", padx=2)
        ttk.Button(barra, text="Generar TAC", command=self.generar_tac).pack(side="left", padx=2)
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

    def generar_tac(self):
        # Primero el lexico: el TAC solo tiene sentido si no hay errores lexicos
        self.analizar_lexico()
        if self.resultado is None:
            return
        if self.resultado.errores:
            messagebox.showerror("Errores lexicos", "Corrige los errores lexicos antes de generar el TAC.")
            return

        aviso = ""
        try:
            if analizador_sintactico is not None:
                arbol = analizador_sintactico.parsear(self.resultado.tokens)
            else:
                arbol = arbol_de_ejemplo()
                aviso = "(Sintactico aun no integrado: TAC del ARBOL DE EJEMPLO, no del codigo escrito)\n\n"
            tac = GeneradorTAC().generar(arbol)
        except ErrorGeneracion as e:
            messagebox.showerror("Error al generar TAC", str(e))
            return
        except Exception as e:
            messagebox.showerror("Error", f"{type(e).__name__}: {e}")
            return

        self._escribir(self.txt_tac, aviso + tac.a_texto() + "\n\n--- Cuadruplas ---\n" + tac.a_cuadruplas_texto())
        self.estado.set(f"TAC generado: {len(tac)} instrucciones." + (" (arbol de ejemplo)" if aviso else ""))
        self.notebook.select(3)

    def limpiar(self):
        self.editor.delete("1.0", "end")
        self.tabla.delete(*self.tabla.get_children())
        for t in (self.txt_conteo, self.txt_errores, self.txt_tac):
            self._escribir(t, "")
        self.resultado = None
        self.estado.set("Listo.")


if __name__ == "__main__":
    Interfaz().mainloop()