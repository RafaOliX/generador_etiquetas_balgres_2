# -*- coding: utf-8 -*-
"""Datos maestros por defecto, migrados de produccion_balgres.db (base vieja).

Se usan mientras GET /v1/maestros no este implementado (ver docs/CONTEXTO.md).

Productos con codigo provisional (pendiente que Sistemas defina el codigo real):
  - '-'                     E000000X00 (codigo de ejemplo; la base vieja tenia NULL)
  - TUY CAICO, TUY DARK, YARE DARK, MURETTO NERO, MURETTO GRIGIO,
    VERONA ARENA, TUY BIANCO  E00000001 a E00000007 (secuenciales provisionales)
Producto de prueba que se mantiene: PRUEBA.
"""

FORMATOS = ("36X36", "36X48", "36X72", "48X48")

CALIDADES = ("A", "B", "C", "D")

CALIBRES = ("A", "B", "C")

# codigo: (mtx_caja, metros_x_pal, cajas_por_paleta)
EMPAQUES = {
    "BA": (2.3, 110.4, 48),
    "WZ": (2.076, 124.56, 60),
    "CX": (2.33, 111.84, 48),
    "GO": (2.0, 114.0, 57),
}

# nombre: (formato_por_defecto, codigo_producto)
PRODUCTOS = {
    '-': ('48X48', 'E000000X00'),
    'ACACIA': ('48X48', 'E672351B29'),
    'ALAMO': ('48X48', 'E672201B29'),
    'ALEROS': ('48X48', 'E670620B29'),
    'AMBAR GRIS': ('48X48', 'E672108B29'),
    'ANKAA': ('48X48', 'E672107B29'),
    'ANTRACITA': ('36X48', 'E611517B29'),
    'AVILA': ('36X48', 'E613527B29'),
    'BETON': ('48X48', 'E672206B29'),
    'BETON SILVER': ('48X48', 'E672209B29'),
    'BIANCO': ('48X48', 'E670101B29'),
    'BLANCO OSTRA': ('36X48', 'E610147B29'),
    'CARIBBEAN': ('36X48', 'E612221B29'),
    'CARRARA BALGRES': ('48X48', 'E670349B29'),
    'CHUAO': ('48X48', 'E677309B29'),
    'CORAL': ('36X48', 'E612211B29'),
    'ELGIN': ('36X48', 'E612207B29'),
    'FARO AZUL': ('36X48', 'E611515B29'),
    'FARO BETON': ('36X48', 'E611506B29'),
    'FARO CANELA': ('36X48', 'E611502B29'),
    'FARO ROSA': ('36X48', 'E611511B29'),
    'FARO ROSVER': ('36X48', 'E611520B29'),
    'FARO VERDE': ('36X48', 'E611516B29'),
    'FIRENZE GRIS': ('48X48', 'E674306B29'),
    'FIRENZE TIERRA': ('36X48', 'E614324B29'),
    'FOSSOLA': ('48X48', 'E672222B29'),
    'GALIPAN': ('36X48', 'E613528B29'),
    'GENOVA AZUL': ('36X48', 'E619614B29'),
    'GENOVA GRIS': ('48X48', 'E679606B29'),
    'GENOVA ROSA': ('36X48', 'E619611B29'),
    'GRAY': ('36X72', 'E692106B29'),
    'HIELO': ('36X48', 'E618702B29'),
    'LIMA': ('36X48', 'E613529B29'),
    'LIVORNO': ('48X48', 'E679610B29'),
    'LUNA': ('48X48', 'E672105B29'),
    'MAGMA BRONCE': ('48X48', 'E673408B29'),
    'MAGMA CENIZA': ('48X48', 'E673409B29'),
    'MARKINA NERO': ('36X72', 'E692208B29'),
    'MARMOL TOSCANO': ('36X72', 'E699606B29'),
    'MEDANOS': ('36X48', 'E612223B29'),
    'MONT BLACK': ('48X48', 'E675109B29'),
    'MOON BLACK': ('36X48', 'E615708B29'),
    'MOON CARAMEL': ('36X48', 'E615719B29'),
    'MURETTO BIANCO': ('48X48', 'E618001B29'),
    'MURETTO GRIGIO': ('36X72', 'E00000005'),
    'MURETTO NERO': ('48X48', 'E00000004'),
    'NEGRORO': ('48X48', 'E672208B29'),
    'OCEANO': ('48X48', 'E672221B29'),
    'PHOENIX GRIS': ('48X48', 'E672106B29'),
    'PIEDRA GRIS': ('48X48', 'E678006B29'),
    'PIEDRA NEGRA': ('48X48', 'E678008B29'),
    'PIEDRA VERDE': ('48X48', 'E678015B29'),
    'PRUEBA': ('48X48', 'PRUEBA'),
    'PUY': ('48X48', 'E677041B29'),
    'ROCA ARENA': ('48X48', 'E673126B29'),
    'ROCA GRIS': ('48X48', 'E673106B29'),
    'ROSADO': ('36X48', 'E618811B29'),
    'SAHARA': ('36X48', 'E612220B29'),
    'SIERRA NEVADA': ('48X48', 'E672228B29'),
    'SOLARE ARIZONA': ('48X48', 'E678647B29'),
    'SOLARE DALLAS': ('48X48', 'E678606B29'),
    'SOLARE MIAMI': ('48X48', 'E678699B29'),
    'STELLA NERA': ('48X48', 'E675101B29'),
    'TIMOTES': ('36X48', 'E612228B29'),
    'TRAVERTINO': ('36X48', 'E613606B29'),
    'TRAVERTINO GRIS': ('36X48', 'E613609B29'),
    'TUY BIANCO': ('48X48', 'E00000007'),
    'TUY BLANCO': ('48X48', 'E370102B29'),
    'TUY CAICO': ('36X36', 'E672999B29'),
    'TUY DARK': ('48X48', 'E00000002'),
    'UVERITO CENIZA': ('36X72', 'E692207B29'),
    'UVERITO GRIS': ('36X72', 'E692206B29'),
    'UVERITO PUY': ('36X72', 'E692241B29'),
    'UVERITO ROBLE': ('36X72', 'E692220B29'),
    'VERDE': ('36X48', 'E618816B29'),
    'VERONA ARENA': ('48X48', 'E00000006'),
    'VERONA GRIS': ('48X48', 'E670000B29'),
    'VULCANO SABANA': ('48X48', 'E670684B29'),
    'VULCANO TIERRA': ('48X48', 'E670626B29'),
    'YARE BIANCO': ('48X48', 'E679601B29'),
    'YARE BLACK': ('48X48', 'E679608B29'),
    'YARE DARK': ('48X48', 'E00000003'),
    'YARE GRIS': ('36X72', 'E699607B29'),
    'ZULIA GOLD': ('48X48', 'E670348B29'),
}


def nombres_productos():
    return sorted(PRODUCTOS)


def formato_de(producto):
    """Formato por defecto del producto; el operario puede cambiarlo."""
    return PRODUCTOS[producto][0]


def codigo_de(producto):
    return PRODUCTOS[producto][1]
