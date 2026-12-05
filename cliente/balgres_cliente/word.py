# -*- coding: utf-8 -*-
"""Genera el PDF de la etiqueta llenando los content controls de la plantilla
con Microsoft Word (COM). Solo funciona en Windows con Word instalado.

Debe llamarse desde un hilo que NO sea el de la interfaz (Word tarda segundos).
"""

import logging
import os
import shutil
import uuid

from .dominio import titulos_controles
from .errores import ErrorBalgres, ErrorPlantilla, ErrorWord

LOG = logging.getLogger("balgres.word")
WD_FORMAT_PDF = 17


class GeneradorWord(object):
    def __init__(self, plantilla, dir_temp):
        self.plantilla = plantilla
        self.dir_temp = dir_temp

    def crear_pdf(self, etiqueta, numero, ruta_destino):
        if not os.path.exists(self.plantilla):
            raise ErrorPlantilla("No se encuentra la plantilla: {}".format(self.plantilla))
        if not os.path.isdir(self.dir_temp):
            os.makedirs(self.dir_temp)

        token = uuid.uuid4().hex[:10]
        docx = os.path.join(self.dir_temp, "e_{}.docx".format(token))
        pdf = os.path.join(self.dir_temp, "e_{}.pdf".format(token))
        shutil.copy2(self.plantilla, docx)
        try:
            self._exportar(docx, pdf, etiqueta.valores_word(numero))
            if not os.path.exists(pdf) or os.path.getsize(pdf) == 0:
                raise ErrorWord("Word no genero el PDF")
            if os.path.exists(ruta_destino):
                os.remove(ruta_destino)
            shutil.move(pdf, ruta_destino)
        except ErrorBalgres:
            raise
        except Exception as e:
            raise ErrorWord(str(e))
        finally:
            for ruta in (docx, pdf):
                try:
                    os.remove(ruta)
                except OSError:
                    pass

    def _exportar(self, docx, pdf, valores):
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        word = None
        doc = None
        try:
            try:
                # DispatchEx crea una instancia propia: no toca un Word que el
                # usuario tenga abierto.
                word = win32com.client.DispatchEx("Word.Application")
            except Exception as e:
                raise ErrorWord("No se pudo abrir Microsoft Word: {}".format(e))
            word.Visible = False
            word.DisplayAlerts = 0
            doc = word.Documents.Open(docx)
            try:
                doc.Unprotect()
            except Exception:
                pass

            encontrados = self._llenar(doc, valores)
            faltan = [t for t in titulos_controles(True) if t not in encontrados]
            if faltan:
                raise ErrorPlantilla("La plantilla no tiene los controles: {}".format(
                    ", ".join(faltan)))
            self._guardar_pdf(doc, pdf)
        finally:
            if doc is not None:
                try:
                    doc.Close(SaveChanges=False)
                except Exception:
                    pass
            if word is not None:
                try:
                    word.Quit()
                except Exception:
                    pass
            doc = None
            word = None
            pythoncom.CoUninitialize()

    @staticmethod
    def _llenar(doc, valores):
        encontrados = set()
        for control in doc.ContentControls:
            titulo = control.Title
            if titulo and titulo in valores:
                try:
                    control.LockContentControl = False
                    control.LockContents = False
                except Exception:
                    pass
                control.Range.Text = valores[titulo]
                encontrados.add(titulo)
        return encontrados

    @staticmethod
    def _guardar_pdf(doc, pdf):
        try:
            doc.SaveAs(pdf, FileFormat=WD_FORMAT_PDF)
        except Exception as e1:
            LOG.warning("SaveAs a PDF fallo (%s); se intenta ExportAsFixedFormat", e1)
            try:
                doc.ExportAsFixedFormat(pdf, WD_FORMAT_PDF)
            except Exception as e2:
                raise ErrorWord("No se pudo exportar a PDF ({}; {})".format(e1, e2))
