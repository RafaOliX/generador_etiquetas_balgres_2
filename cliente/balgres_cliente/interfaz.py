# -*- coding: utf-8 -*-
"""Interfaz Tkinter (Python 3.4, Windows XP). Letra grande, sin pantallas de
mantenimiento ni botones que no hagan nada.

- Word e impresion corren en un hilo aparte: la interfaz nunca se congela.
- Tras imprimir, el formulario conserva los valores.
- Seleccionadora y turno se preguntan en cada GENERAR.
- La red solo se muestra (CONECTADO / SIN CONEXION); nunca bloquea GENERAR.
- Hora de la PC mal: solo avisa.
"""

import logging
import queue
import string
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from .almacen import SinNumeros
from .dominio import SELECCIONADORAS, TURNOS, ErrorValidacion
from .errores import ErrorEtiqueta
from .formulario import EstadoFormulario, es_calibre
from .maestros import agregar_calibre_local, cargar_maestros

LOG = logging.getLogger("balgres.ui")

FONDO = "#e8f0f8"
BLANCO = "white"
AZUL = "#2c3e50"
VERDE = "#27ae60"
ROJO = "#c0392b"
NARANJA = "#e67e22"
GRIS = "#7f8c8d"
BOTON = "#dfe6ed"
SELECCION = "#5dade2"

F_ETIQUETA = ("Arial", 12, "bold")
F_CAMPO = ("Arial", 13, "bold")
F_GRANDE = ("Arial", 20, "bold")
F_MENSAJE = ("Arial", 14, "bold")
F_ESTADO = ("Arial", 11, "bold")

REFRESCO_MS = 3000
ESPERA_RESULTADO_MS = 100
TEXTO_GENERAR = "GENERAR ETIQUETA"


class App(object):
    def __init__(self, root, almacen, servicio, sync):
        self.root = root
        self.almacen = almacen
        self.servicio = servicio
        self.sync = sync
        self.estado = EstadoFormulario(cargar_maestros(almacen))
        ultima = almacen.ultima_etiqueta()
        if ultima:
            self.estado.cargar(ultima)
        self._cola = queue.Queue()
        self._generando = False

        self._crear_ventana()
        self._crear_barra()
        self._crear_formulario()
        self._crear_pie()
        self._cargar_listas()
        self._refrescar_formulario()
        self._ciclo_estado()

    # ---------- construccion ----------
    def _crear_ventana(self):
        r = self.root
        r.title("Balgres - Etiquetas")
        r.configure(bg=FONDO)
        r.minsize(640, 480)
        r.option_add("*TCombobox*Listbox.font", F_CAMPO)
        r.protocol("WM_DELETE_WINDOW", lambda: None)
        r.bind("<Control-Alt-Shift-F12>", self._cierre_admin)
        r.bind_all("<Key>", self._actividad, "+")
        r.bind_all("<ButtonPress>", self._actividad, "+")
        r.columnconfigure(0, weight=1)
        r.rowconfigure(2, weight=1)
        try:
            r.state("zoomed")
        except tk.TclError:
            r.geometry("800x600")

    def _crear_barra(self):
        barra = tk.Frame(self.root, bg=AZUL)
        barra.grid(row=0, column=0, sticky="ew")
        tk.Label(barra, text="BALGRES", font=F_ESTADO, fg="white",
                 bg=AZUL).pack(side=tk.LEFT, padx=10, pady=6)
        self.lbl_proximo = tk.Label(barra, text="", font=("Arial", 14, "bold"),
                                    fg="yellow", bg=AZUL)
        self.lbl_proximo.pack(side=tk.RIGHT, padx=10)
        self.lbl_reloj = tk.Label(self.root, text="LA HORA DE LA PC ESTA MAL. AVISE A SISTEMAS.",
                                  font=F_MENSAJE, fg="white", bg=ROJO, pady=4)
        self.lbl_reloj.grid(row=1, column=0, sticky="ew")
        self.lbl_reloj.grid_remove()
        # Texto tecnico para Sistemas: pequeno y gris, el operario no lo necesita.
        self.lbl_tecnico = tk.Label(self.root, text="", font=("Arial", 8),
                                    fg="#95a5a6", bg=FONDO, anchor="e")
        self.lbl_tecnico.grid(row=5, column=0, sticky="e", padx=12, pady=(0, 4))

    def _etiqueta(self, padre, texto):
        return tk.Label(padre, text=texto, font=F_ETIQUETA, bg=BLANCO, anchor="w")

    def _boton_paso(self, padre, texto, comando):
        b = tk.Button(padre, text=texto, command=comando, font=("Arial", 16, "bold"),
                      width=3, bg=BOTON)
        b.pack(side=tk.LEFT, padx=2)
        return b

    def _combo(self, padre, variable, ancho, comando):
        c = ttk.Combobox(padre, textvariable=variable, state="readonly",
                         font=F_CAMPO, width=ancho, height=12)
        c.bind("<<ComboboxSelected>>", comando)
        return c

    def _crear_formulario(self):
        f = tk.Frame(self.root, bg=BLANCO, bd=2, relief=tk.GROOVE)
        f.grid(row=2, column=0, sticky="nsew", padx=10, pady=6)
        f.columnconfigure(1, weight=1)
        f.columnconfigure(3, weight=1)
        for fila in range(5):
            f.rowconfigure(fila, weight=1)

        self.v_producto = tk.StringVar()
        self.v_formato = tk.StringVar()
        self.v_empaque = tk.StringVar()
        self.v_calidad = tk.StringVar()
        self.v_calibre = tk.StringVar()
        self.v_tono = tk.StringVar()
        self.v_cajas = tk.StringVar()

        self._etiqueta(f, "PRODUCTO").grid(row=0, column=0, padx=10, sticky="w")
        self.cmb_producto = ttk.Combobox(f, textvariable=self.v_producto, state="readonly",
                                         font=F_CAMPO, height=20)
        self.cmb_producto.grid(row=0, column=1, columnspan=3, padx=10, sticky="ew")
        self.cmb_producto.bind("<<ComboboxSelected>>", self._al_producto)

        self._etiqueta(f, "FORMATO").grid(row=1, column=0, padx=10, sticky="w")
        self.cmb_formato = self._combo(f, self.v_formato, 9, self._al_formato)
        self.cmb_formato.grid(row=1, column=1, padx=10, sticky="w")
        self._etiqueta(f, "EMPAQUE").grid(row=1, column=2, padx=10, sticky="w")
        self.cmb_empaque = self._combo(f, self.v_empaque, 9, self._al_empaque)
        self.cmb_empaque.grid(row=1, column=3, padx=10, sticky="w")

        self._etiqueta(f, "CALIDAD").grid(row=2, column=0, padx=10, sticky="w")
        self.marco_calidad = tk.Frame(f, bg=BLANCO)
        self.marco_calidad.grid(row=2, column=1, columnspan=3, sticky="w")

        self._etiqueta(f, "TONO").grid(row=3, column=0, padx=10, sticky="w")
        t = tk.Frame(f, bg=BLANCO)
        t.grid(row=3, column=1, sticky="w")
        self.btn_tono_menos = self._boton_paso(t, "-", lambda: self._cambiar_tono(-1))
        tk.Label(t, textvariable=self.v_tono, font=F_GRANDE, width=4,
                 bg=BLANCO).pack(side=tk.LEFT)
        self.btn_tono_mas = self._boton_paso(t, "+", lambda: self._cambiar_tono(1))

        self._etiqueta(f, "CALIBRE").grid(row=3, column=2, padx=10, sticky="w")
        c = tk.Frame(f, bg=BLANCO)
        c.grid(row=3, column=3, sticky="w", padx=10)
        self.cmb_calibre = self._combo(c, self.v_calibre, 5, self._al_calibre)
        self.cmb_calibre.config(
            state="normal", validate="key",
            validatecommand=(self.root.register(self._validar_calibre), "%P"))
        self.cmb_calibre.bind("<KeyRelease>", self._al_calibre)
        self.cmb_calibre.bind("<FocusOut>", self._al_calibre)
        self.cmb_calibre.pack(side=tk.LEFT)
        self.lbl_nota = tk.Label(c, text="", font=("Arial", 10), fg=GRIS, bg=BLANCO)
        self.lbl_nota.pack(side=tk.LEFT, padx=6)

        self._etiqueta(f, "CAJAS").grid(row=4, column=0, padx=10, sticky="w")
        k = tk.Frame(f, bg=BLANCO)
        k.grid(row=4, column=1, sticky="w")
        self._boton_paso(k, "-", lambda: self._cambiar_cajas(-1))
        vcmd = (self.root.register(self._validar_cajas), "%P")
        self.ent_cajas = tk.Entry(k, textvariable=self.v_cajas, width=5, font=F_GRANDE,
                                  justify="center", validate="key", validatecommand=vcmd)
        self.ent_cajas.pack(side=tk.LEFT, padx=4)
        self.ent_cajas.bind("<KeyRelease>", self._al_cajas)
        self._boton_paso(k, "+", lambda: self._cambiar_cajas(1))
        self.lbl_metraje = tk.Label(f, text="", font=F_MENSAJE, fg="#1f4e9c",
                                    bg=BLANCO, anchor="w")
        self.lbl_metraje.grid(row=4, column=2, columnspan=2, padx=10, sticky="w")

    def _crear_pie(self):
        self.btn_generar = tk.Button(self.root, text=TEXTO_GENERAR, command=self._generar,
                                     font=F_GRANDE, bg="#2ecc71", fg="white",
                                     activebackground=VERDE, pady=10)
        self.btn_generar.grid(row=3, column=0, sticky="ew", padx=10, pady=4)
        self.lbl_msg = tk.Label(self.root, text="", font=F_MENSAJE, bg=FONDO, fg=AZUL,
                                height=4, wraplength=760, justify=tk.CENTER)
        self.lbl_msg.grid(row=4, column=0, sticky="ew", padx=10, pady=(4, 8))
        self.root.bind("<Configure>", self._al_redimensionar)

    def _cargar_listas(self):
        m = self.estado.maestros
        self.cmb_producto.config(values=m.nombres_productos())
        self.cmb_formato.config(values=list(m.formatos))
        self.cmb_empaque.config(values=sorted(m.empaques))
        self.cmb_calibre.config(values=list(m.calibres))
        for w in self.marco_calidad.winfo_children():
            w.destroy()
        for v in m.calidades:
            tk.Radiobutton(self.marco_calidad, text=v, value=v, variable=self.v_calidad,
                           command=self._al_calidad, indicatoron=0, width=5,
                           font=F_CAMPO, bg=BOTON, selectcolor=SELECCION,
                           pady=4).pack(side=tk.LEFT, padx=3)

    # ---------- refresco desde el estado ----------
    def _refrescar_formulario(self):
        e = self.estado
        self.v_producto.set(e.producto)
        self.v_formato.set(e.formato)
        self.v_empaque.set(e.empaque)
        self.v_calidad.set(e.calidad)
        self.v_cajas.set(str(e.num_cajas))
        self._refrescar_calidad()
        self._refrescar_metraje()

    def _refrescar_calidad(self):
        e = self.estado
        fijo = e.tono_fijo
        self.v_tono.set(str(e.tono))
        self.v_calibre.set(e.calibre)
        self.btn_tono_menos.config(state=tk.DISABLED if fijo else tk.NORMAL)
        self.btn_tono_mas.config(state=tk.DISABLED if fijo else tk.NORMAL)
        self.cmb_calibre.config(state="disabled" if fijo else "readonly")
        self.lbl_nota.config(text="no aplica" if fijo else "")

    def _refrescar_metraje(self):
        self.lbl_metraje.config(text=self.estado.texto_metraje())

    # ---------- eventos del formulario ----------
    def _actividad(self, evento=None):
        self.sync.marcar_actividad()

    def _al_producto(self, evento=None):
        self.estado.elegir_producto(self.v_producto.get())
        self.v_formato.set(self.estado.formato)

    def _al_formato(self, evento=None):
        self.estado.formato = self.v_formato.get()

    def _al_empaque(self, evento=None):
        self.estado.empaque = self.v_empaque.get()
        self._refrescar_metraje()

    def _al_calidad(self):
        self.estado.elegir_calidad(self.v_calidad.get())
        self._refrescar_calidad()

    def _al_calibre(self, evento=None):
        letra = self.v_calibre.get().strip().upper()
        if letra != self.v_calibre.get():
            self.v_calibre.set(letra)
        self.estado.elegir_calibre(letra)

    def _al_cajas(self, evento=None):
        self.estado.poner_cajas(self.v_cajas.get())
        self._refrescar_metraje()

    def _cambiar_tono(self, pasos):
        self.estado.cambiar_tono(pasos)
        self.v_tono.set(str(self.estado.tono))

    def _cambiar_cajas(self, delta):
        self.estado.poner_cajas(self.v_cajas.get())
        self.estado.cambiar_cajas(delta)
        self.v_cajas.set(str(self.estado.num_cajas))
        self._refrescar_metraje()

    @staticmethod
    def _validar_calibre(propuesto):
        return propuesto == "" or (len(propuesto) == 1 and
                                   propuesto.upper() in string.ascii_uppercase)

    @staticmethod
    def _validar_cajas(propuesto):
        return propuesto == "" or (propuesto.isdigit() and len(propuesto) <= 3)

    def _al_redimensionar(self, evento):
        if evento.widget is self.root:
            self.lbl_msg.config(wraplength=max(evento.width - 40, 200))

    # ---------- mensajes y preguntas ----------
    def _mostrar(self, texto, fondo):
        self.lbl_msg.config(text=texto, bg=fondo, fg=AZUL if fondo == FONDO else "white")

    def _preguntar(self, titulo, pregunta, opciones):
        """Ventana con botones grandes. opciones: lista de (valor, texto).
        Devuelve el valor elegido o None si el operario cierra o pulsa Esc."""
        resultado = []
        v = tk.Toplevel(self.root)
        v.title(titulo)
        v.configure(bg=FONDO)
        v.transient(self.root)
        v.resizable(False, False)
        tk.Label(v, text=pregunta, font=F_MENSAJE, bg=FONDO, fg=AZUL,
                 padx=30, pady=20).pack()
        marco = tk.Frame(v, bg=FONDO)
        marco.pack(padx=20, pady=(0, 20))

        def elegir(valor):
            resultado.append(valor)
            v.destroy()

        for valor, texto in opciones:
            tk.Button(marco, text=texto, width=10, font=F_GRANDE, bg="#3498db",
                      fg="white", command=lambda x=valor: elegir(x),
                      pady=8).pack(side=tk.LEFT, padx=12)
        v.bind("<Escape>", lambda e: v.destroy())
        v.update_idletasks()
        x = (v.winfo_screenwidth() - v.winfo_reqwidth()) // 2
        y = (v.winfo_screenheight() - v.winfo_reqheight()) // 2
        v.geometry("+{}+{}".format(x, y))
        v.grab_set()
        v.focus_set()
        self.root.wait_window(v)
        return resultado[0] if resultado else None

    # ---------- generacion ----------
    def _generar(self):
        if self._generando:
            return
        self.estado.poner_cajas(self.v_cajas.get())
        try:
            self.estado.validar_previo()
        except ErrorValidacion as e:
            self._mostrar("\n".join(str(e).split("\n")[:4]), ROJO)
            return
        selec = self._preguntar("Seleccionadora", "Seleccione la SELECCIONADORA",
                                [(s, s) for s in SELECCIONADORAS])
        if selec is None:
            self._mostrar("Cancelado. No se uso ningun numero.", FONDO)
            return
        turno = self._preguntar("Turno", "Seleccione el TURNO",
                                [(t, "Turno " + t) for t in TURNOS])
        if turno is None:
            self._mostrar("Cancelado. No se uso ningun numero.", FONDO)
            return
        self.estado.seleccionadora = selec
        self.estado.turno = turno
        etiqueta = self.estado.a_etiqueta()
        metraje = self.estado.texto_metraje()
        self._calibre_generando = etiqueta.calibre
        self._generando = True
        self.btn_generar.config(state=tk.DISABLED, text="GENERANDO...")
        self._mostrar("Generando etiqueta, espere...", NARANJA)
        hilo = threading.Thread(target=self._trabajo, args=(etiqueta, metraje))
        hilo.daemon = True
        hilo.start()
        self.root.after(ESPERA_RESULTADO_MS, self._revisar_cola)

    def _trabajo(self, etiqueta, metraje):
        """Corre en un hilo aparte. No toca tkinter: deja el resultado en la cola."""
        try:
            r = self.servicio.generar(etiqueta)
            self._cola.put(("ok", r.numero, metraje))
        except ErrorValidacion as e:
            self._cola.put(("validacion", str(e), None))
        except SinNumeros:
            self._cola.put(("sin_numeros", None, None))
        except ErrorEtiqueta as e:
            self._cola.put(("anulada", e.numero, str(e)))
        except Exception as e:
            LOG.exception("Error inesperado al generar la etiqueta")
            self._cola.put(("error", str(e), None))

    def _revisar_cola(self):
        try:
            tipo, a, b = self._cola.get_nowait()
        except queue.Empty:
            self.root.after(ESPERA_RESULTADO_MS, self._revisar_cola)
            return
        self._resultado(tipo, a, b)

    def _resultado(self, tipo, a, b):
        self._generando = False
        self.btn_generar.config(state=tk.NORMAL, text=TEXTO_GENERAR)
        if tipo == "ok":
            texto = "ETIQUETA {} IMPRESA".format(a)
            if b:
                texto += "\n" + b
            self._mostrar(texto, VERDE)
            self._guardar_calibre_nuevo(self._calibre_generando)
            self.sync.despertar()
        elif tipo == "validacion":
            self._mostrar("\n".join(a.split("\n")[:4]), ROJO)
        elif tipo == "sin_numeros":
            self._mostrar("No hay numeros disponibles.\nAvise a Sistemas.", ROJO)
        elif tipo == "anulada":
            self._mostrar(b, ROJO)
            self.sync.despertar()
        else:
            self._mostrar("Error inesperado.\nAvise a Sistemas.", ROJO)
        self._actualizar_estado()

    def _guardar_calibre_nuevo(self, letra):
        """Si el operario escribio un calibre que no existia, queda en la lista."""
        if not es_calibre(letra):
            return
        try:
            if agregar_calibre_local(self.almacen, letra):
                self.estado.maestros = cargar_maestros(self.almacen)
                self.cmb_calibre.config(values=list(self.estado.maestros.calibres))
                LOG.info("Calibre nuevo agregado: %s", letra)
        except Exception:
            LOG.exception("No se pudo guardar el calibre nuevo")

    # ---------- barra de estado y maestros ----------
    def _ciclo_estado(self):
        if self.sync.tomar_maestros_nuevos():
            self._recargar_maestros()
        self._actualizar_estado()
        self.root.after(REFRESCO_MS, self._ciclo_estado)

    def _recargar_maestros(self):
        try:
            m = cargar_maestros(self.almacen)
        except Exception:
            LOG.exception("No se pudieron recargar los maestros")
            return
        self.estado.ajustar_a_maestros(m)
        self._cargar_listas()
        self._refrescar_formulario()
        LOG.info("Formulario actualizado con maestros version %s", m.version)

    def _actualizar_estado(self):
        try:
            r = self.sync.resumen()
            proximo = self.almacen.proximo_numero()
        except Exception:
            LOG.exception("No se pudo leer el estado")
            return
        self.lbl_tecnico.config(text="sync {}  pend {}  nums {}".format(
            "ok" if r["conectado"] else "--", r["pendientes"], r["numeros"]))
        if proximo is None:
            self.lbl_proximo.config(text="SIN NUMEROS", fg="#ff6b6b")
        else:
            self.lbl_proximo.config(text="Siguiente: {}".format(proximo), fg="yellow")
        if r["reloj_mal"]:
            self.lbl_reloj.grid()
        else:
            self.lbl_reloj.grid_remove()

    # ---------- cierre ----------
    def _cierre_admin(self, evento=None):
        if messagebox.askyesno("Cierre de emergencia",
                               "Cerrar el programa?\nSolo con autorizacion de Sistemas."):
            self.sync.detener()
            self.root.destroy()
