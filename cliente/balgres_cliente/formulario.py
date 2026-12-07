# -*- coding: utf-8 -*-
"""Estado y reglas del formulario de etiqueta. Sin tkinter: se prueba en cualquier PC."""

from .dominio import (CAJAS_MAX, CAJAS_MIN, CALIDADES_TONO_FIJO, SELECCIONADORAS,
                      TONO_FIJO, TONO_MAX, TONO_MIN, TONO_PASO, TURNOS, Etiqueta,
                      calcular_metraje)


def _entero(valor, defecto):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto


def es_calibre(valor):
    """Un calibre es una sola letra A-Z."""
    return len(valor) == 1 and "A" <= valor <= "Z"


class EstadoFormulario(object):
    def __init__(self, maestros):
        self.maestros = maestros
        self.producto = ""
        self.formato = ""
        self.empaque = ""
        self.calidad = "A"
        self.tono = TONO_MIN
        self.calibre = ""
        self.num_cajas = 1
        self.seleccionadora = ""
        self.turno = ""
        # Ultimos valores de calidad A/D, para recuperarlos al volver de B/C.
        self._tono_variable = TONO_MIN
        self._calibre_variable = ""

    @property
    def tono_fijo(self):
        return self.calidad in CALIDADES_TONO_FIJO

    # ---------- cambios del operario ----------
    def elegir_producto(self, nombre):
        """Autocompleta el formato; el operario puede cambiarlo despues."""
        self.producto = nombre
        if nombre in self.maestros.productos:
            self.formato = self.maestros.formato_de(nombre)

    def elegir_calidad(self, calidad):
        if calidad == self.calidad:
            return
        if not self.tono_fijo:
            self._tono_variable = self.tono
            self._calibre_variable = self.calibre
        self.calidad = calidad
        if not self.tono_fijo:
            self.tono = self._tono_variable
            self.calibre = self._calibre_variable
        self._normalizar_calidad()

    def elegir_calibre(self, calibre):
        """Acepta una letra A-Z (la minuscula pasa a mayuscula). Otra cosa se ignora."""
        if self.tono_fijo:
            return
        calibre = (calibre or "").strip().upper()
        if calibre == "" or es_calibre(calibre):
            self.calibre = calibre

    def cambiar_tono(self, pasos):
        if self.tono_fijo:
            return
        self.tono = max(TONO_MIN, min(TONO_MAX, self.tono + pasos * TONO_PASO))

    def poner_cajas(self, texto):
        """Lo escrito por el operario. Fuera de rango o vacio: lo rechaza validar()."""
        self.num_cajas = _entero(texto, 0)

    def cambiar_cajas(self, delta):
        self.num_cajas = max(CAJAS_MIN, min(CAJAS_MAX, self.num_cajas + delta))

    # ---------- derivados ----------
    def metraje(self):
        datos = self.maestros.empaques.get(self.empaque)
        if not datos or not (CAJAS_MIN <= self.num_cajas <= CAJAS_MAX):
            return None
        return calcular_metraje(self.num_cajas, *datos)

    def texto_metraje(self):
        m = self.metraje()
        if m is None:
            return ""
        paletas, sueltas, total = m
        if paletas and sueltas:
            return "{} paleta(s) + {} caja(s) = {:.2f} m".format(paletas, sueltas, total)
        if paletas:
            return "{} paleta(s) = {:.2f} m".format(paletas, total)
        return "{} caja(s) = {:.2f} m".format(sueltas, total)

    def a_etiqueta(self):
        """Etiqueta nueva (uid nuevo). Un producto que ya no existe se toma como vacio."""
        if self.producto in self.maestros.productos:
            producto = self.producto
            codigo = self.maestros.codigo_de(producto)
        else:
            producto, codigo = "", ""
        return Etiqueta(producto, self.formato, self.empaque, self.calidad, self.tono,
                        self.calibre, self.num_cajas, self.seleccionadora, self.turno,
                        codigo_producto=codigo)

    # ---------- carga y ajuste ----------
    def cargar(self, d):
        """Restaura los valores de una etiqueta anterior (dict de Etiqueta.a_dict)."""
        self.producto = str(d.get("producto", ""))
        self.formato = str(d.get("formato", ""))
        self.empaque = str(d.get("empaque", ""))
        self.calidad = str(d.get("calidad", "A")).upper()
        self.tono = _entero(d.get("tono"), TONO_MIN)
        self.calibre = str(d.get("calibre", "")).strip().upper()
        self.num_cajas = _entero(d.get("num_cajas"), 1)
        self.seleccionadora = str(d.get("seleccionadora", ""))
        self.turno = str(d.get("turno", ""))
        self.ajustar_a_maestros(self.maestros)
        if not self.tono_fijo:
            self._tono_variable = self.tono
            self._calibre_variable = self.calibre

    def ajustar_a_maestros(self, maestros):
        """Descarta lo que ya no existe en los maestros (p. ej. un producto eliminado)."""
        self.maestros = maestros
        if self.producto not in maestros.productos:
            self.producto = ""
        if self.formato not in maestros.formatos:
            self.formato = ""
        if self.empaque not in maestros.empaques:
            self.empaque = ""
        if self.calidad not in maestros.calidades:
            self.calidad = maestros.calidades[0]
        if self.seleccionadora not in SELECCIONADORAS:
            self.seleccionadora = ""
        if self.turno not in TURNOS:
            self.turno = ""
        self._normalizar_calidad()

    def _normalizar_calidad(self):
        if self.tono_fijo:
            self.tono = TONO_FIJO
            self.calibre = "-"
            return
        if not (TONO_MIN <= self.tono <= TONO_MAX) or self.tono % TONO_PASO:
            self.tono = TONO_MIN
        if not es_calibre(self.calibre):
            self.calibre = ""

    def validar_previo(self):
        """Valida lo que el operario ya lleno, antes de preguntar seleccionadora y
        turno. Lanza ErrorValidacion. No consume numero."""
        e = self.a_etiqueta()
        e.seleccionadora = SELECCIONADORAS[0]
        e.turno = TURNOS[0]
        e.normalizar().validar()
