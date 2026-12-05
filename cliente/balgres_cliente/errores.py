# -*- coding: utf-8 -*-
"""Errores del cliente. Los mensajes estan pensados para mostrarse al operario."""


class ErrorBalgres(Exception):
    pass


class ErrorPlantilla(ErrorBalgres):
    pass


class ErrorWord(ErrorBalgres):
    pass


class ErrorImpresion(ErrorBalgres):
    pass


class ErrorEtiqueta(ErrorBalgres):
    """La etiqueta uso un numero pero no se pudo completar. El numero queda
    ANULADO y el operario debe generar una etiqueta nueva."""

    def __init__(self, numero, causa):
        self.numero = numero
        self.causa = causa
        ErrorBalgres.__init__(
            self, "No se pudo imprimir la etiqueta {}. Genere una nueva.".format(numero))
