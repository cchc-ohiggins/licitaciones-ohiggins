#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Actualiza los datos del panel de licitaciones de Mercado Público: todo el país, con una vista
por región (la Región de O'Higgins es la principal).

Qué hace, paso a paso:
  1. Pide a la API de Mercado Público el listado de licitaciones ACTIVAS del país.
  2. Para las que aún no conoce, consulta el detalle (organismo, unidad compradora,
     región, comuna, fechas, rubros, monto). El resultado queda en data/cache.json,
     así cada día solo se consultan las licitaciones nuevas (cuida el cupo diario).
  3. Clasifica cada licitación por la región de la unidad compradora y genera un archivo por región
     (docs/regiones/<region>.json) y un índice (docs/regiones.json). Para la Región de O'Higgins se
     mantienen además docs/data.json y docs/cerradas.json (los usa el control de frecuencia del flujo).
  4. Seguimiento: las licitaciones que dejan de estar activas pasan a una lista de seguimiento. Cada
     cierto tiempo se consulta su estado (Cerrada, Desierta, Revocada, Adjudicada...) y, si fue
     adjudicada, la empresa y el monto. Se siguen todas las licitaciones de todas las regiones
     (docs/regiones/<region>-cerradas.json).

El ticket de la API se lee SOLO desde la variable de entorno MERCADO_PUBLICO_TICKET
(en GitHub: Settings > Secrets and variables > Actions). Nunca se escribe en archivos
ni en los registros de ejecución.

Códigos de salida: 0 = ok (incluye actualización parcial), 1 = la API no entregó
datos (no se modifica nada), 2 = falta el ticket o configuración inválida,
3 = la API rechazó el ticket.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

# --------------------------------------------------------------------------- #
# Configuración (todo se puede ajustar con variables de entorno)
# --------------------------------------------------------------------------- #
RAIZ = Path(__file__).resolve().parent
RUTA_CACHE = RAIZ / "data" / "cache.json"
RUTA_SALIDA = RAIZ / "docs" / "data.json"
RUTA_CERRADAS = RAIZ / "docs" / "cerradas.json"
RUTA_REGIONES = RAIZ / "docs" / "regiones"
RUTA_INDICE = RAIZ / "docs" / "regiones.json"
TZ = ZoneInfo("America/Santiago")

BASE_URL = os.environ.get("MP_BASE_URL", "https://api.mercadopublico.cl").rstrip("/")
ENDPOINT = BASE_URL + "/servicios/v1/publico/licitaciones.json"
TICKET = os.environ.get("MERCADO_PUBLICO_TICKET", "").strip()

# Pausa entre consultas de detalle. La API rechaza peticiones simultáneas,
# por eso se consulta de a una.
PAUSA_SEG = float(os.environ.get("MP_PAUSA_SEG", "0.4"))
# Tope de consultas de detalle por ejecución (protege el cupo diario de la API).
MAX_DETALLES = int(os.environ.get("MP_MAX_DETALLES", "6000"))
# Tiempo máximo (minutos) dedicado a consultar detalles. GitHub corta el proceso a los 240 min
# sin guardar nada, así que se corta antes, se guarda lo avanzado y se continúa en la próxima ejecución.
MAX_MINUTOS = float(os.environ.get("MP_MAX_MINUTOS", "190"))
# Cada cuántos días se vuelve a consultar el detalle de las licitaciones de la región
# (para captar cambios de descripción o monto).
REFRESCO_DIAS = int(os.environ.get("MP_REFRESCO_DIAS", "7"))
# Seguimiento de licitaciones cerradas: hasta cuántos días después del cierre se sigue buscando
# resultado (adjudicada, desierta, revocada), cuántas consultas como máximo por ejecución y
# cuántos días se conservan en la tabla.
SEG_MAX_DIAS = int(os.environ.get("MP_SEG_MAX_DIAS", "150"))
SEG_MAX_CONSULTAS = int(os.environ.get("MP_SEG_MAX_CONSULTAS", "250"))
SEG_RETENCION_DIAS = int(os.environ.get("MP_SEG_RETENCION_DIAS", "400"))
# Todas las regiones reciben el mismo tratamiento que O'Higgins (vigentes, seguimiento de todas las cerradas,
# historial). Para cuidar el tamaño de la caché en el repositorio, fuera de O'Higgins las cerradas se conservan
# menos días (MP_SEG_RETENCION_OTRAS) y su descripción se guarda más corta; el resto es idéntico.
REFRESCO_DIAS_OTRAS = int(os.environ.get("MP_REFRESCO_DIAS_OTRAS", str(REFRESCO_DIAS)))
SEG_RETENCION_OTRAS = int(os.environ.get("MP_SEG_RETENCION_OTRAS", "120"))
HISTORIAL_DIAS_OH = 420
HISTORIAL_DIAS_OTRAS = 420
# Largo máximo de la descripción que se guarda de una licitación vigente (y con la que se clasifica).
DESC_MAX_OH = 1500
DESC_MAX_OTRAS = 1500
# Descripción que se conserva en la lista de cerradas de las regiones distintas de O'Higgins.
DESC_CERRADA_OTRAS = 300
REGION_PRINCIPAL = "ohiggins"
# Plantilla del link directo a la ficha. Si Mercado Público cambia el formato,
# basta ajustar esta línea. Alternativa:
# https://www.mercadopublico.cl/fichaLicitacion.html?idLicitacion={codigo}
URL_FICHA = os.environ.get(
    "MP_URL_FICHA",
    "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion={codigo}",
)
DEMO = os.environ.get("MP_DEMO") == "1"  # solo para pruebas con datos simulados

# Comunas de la Región del Libertador General Bernardo O'Higgins (33).
COMUNAS_OHIGGINS = {
    # Provincia de Cachapoal
    "rancagua", "codegua", "coinco", "coltauco", "donihue", "graneros", "las cabras",
    "machali", "malloa", "mostazal", "olivar", "peumo", "pichidegua",
    "quinta de tilcoco", "rengo", "requinoa", "san vicente",
    # Provincia Cardenal Caro
    "pichilemu", "la estrella", "litueche", "marchihue", "navidad", "paredones",
    # Provincia de Colchagua
    "san fernando", "chepica", "chimbarongo", "lolol", "nancagua", "palmilla",
    "peralillo", "placilla", "pumanque", "santa cruz",
}

TIPOS = {  # referencial; los códigos no listados se muestran tal cual
    "L1": "Pública menor a 100 UTM",
    "LE": "Pública 100 a 1.000 UTM",
    "LP": "Pública 1.000 a 2.000 UTM",
    "LQ": "Pública 2.000 a 5.000 UTM",
    "LR": "Pública desde 5.000 UTM",
    "LS": "Servicios personales especializados",
}

# Rubros afines a la construcción (referencial). Tres reglas que se suman:
#  1) código de clasificación UNSPSC (solo familias de obra, ingeniería civil, terrenos y edificios),
#  2) palabras específicas en el nombre o rubro (no palabras sueltas como "reposición" o "infraestructura"),
#  3) organismos de obras públicas (MOP), salvo que el nombre indique otra cosa (aseo, vehículos, insumos...).
# Solo familias propias de la obra (materiales de construcción, terrenos y edificios, servicios de edificación e
# ingeniería civil). Se quitaron iluminación, calefacción y tuberías en general (3910, 4010, 4014, 4017): aparecen
# en cualquier compra y marcaban como obra licitaciones de insumos o mobiliario.
AFIN_PREFIJOS = ("30", "721015", "721016", "721033", "7211", "7212", "7214", "7215", "8110", "95")
# Una licitación se considera de obra por código solo si al menos esta proporción de sus productos tiene código de obra
# (antes bastaba UN producto, y las licitaciones con muchos productos distintos se marcaban casi siempre).
PROPORCION_CODIGO = 0.5

_OBJETOS_OBRA = (
    r"calles?|pasajes?|avenidas?|plazas?|parques?|canchas?|multicanchas?|sedes?|escuelas?|liceos?|colegios?|"
    r"jardin(?:es)? infantil(?:es)?|salas? cuna|cesfam|cecosf|sapu|hospital(?:es)?|consultorios?|postas?|"
    r"edificios?|centros? (?:comunitario|de salud|deportivo|cultural|vecinal|de rehabilitacion)|gimnasios?|"
    r"estadios?|complejos?|techumbres?|cubiertas?|cierres? perimetral(?:es)?|redes?|pavimentos?|"
    r"espacios? (?:publicos?|deportivos?|comunitarios?)|clubes?|bibliotecas?|bodegas?|cuarteles?|casinos?|"
    r"comisarias?|alumbrado|iluminacion|luminarias|semaforos?|infraestructura|recintos?|cementerios?|"
    r"terminal(?:es)?|paraderos?|sistemas? de (?:agua|alcantarillado|riego)|banos?|camarines|"
    r"servicios? higienicos?|caminos?|rutas?|puentes?|veredas?|aceras?|calzadas?|viviendas?|aulas?|"
    r"cocinas?|comedor(?:es)?|areas? verdes?"
)
_OBJETOS_MANT = (
    r"calles?|calzadas?|veredas?|aceras?|caminos?|puentes?|techumbres?|cubiertas?|cierres? perimetral(?:es)?|"
    r"pavimentos?|pasajes?|edificios?|sedes?|escuelas?|liceos?|colegios?|cesfam|recintos?|infraestructura|"
    r"alumbrado publico|redes? de (?:agua|alcantarillado|alumbrado)|semaforos?"
)
# Palabras que bastan por sí solas.
AFIN_FUERTE = re.compile(
    r"construcc|edificac|pavimenta|urbaniz|alcantarillado|agua potable rural|\bapr\b|"
    r"\bobras? (?:civil|civiles|vial(?:es)?|menores|mayores|complementarias?|de (?:arte|edificacion|urbanizacion|"
    r"construccion|mejoramiento|conservacion))|obra gruesa|movimientos? de tierras?|excavac|hormigon|asfalto|"
    r"bacheo|demarcacion|travesias?|seguridad vial|carretera|\bruta\b|"
    r"caminos? (?:basico|vecinal|rural|publico)|conservacion (?:global|vial)|\bpuentes?\b|pasarela|ciclovia|"
    r"\bveredas?\b|\baceras?\b|\bsoleras?\b|\bcalzadas?\b|colector|saneamiento sanitario|"
    r"embalse|canal (?:de riego|matriz)|defensas? fluvial(?:es)?|muro de contencion|"
    r"preinversion|\bpreinv\b|estudio de (?:ingenieria|prefactibilidad|factibilidad|mecanica de suelos)|"
    r"diseno de (?:ingenieria|arquitectura|obras?)|proyecto de (?:arquitectura|ingenieria|construccion)|"
    r"instalacion de (?:tuberias?|canerias?|redes? de (?:agua|alcantarillado|gas|electricas?)|"
    r"sistemas? de (?:agua|alcantarillado|riego))|"
    r"inspeccion tecnica|\bito\b|complejo deportivo|multicancha|estadio|gimnasio|polideportivo|"
    r"sede social|club deportivo|pavimentos? participativos?|\bpmu\b|conjunto habitacional|"
    r"infraestructura (?:vial|publica|deportiva|educacional|sanitaria|hospitalaria|comunitaria|portuaria|"
    r"aeroportuaria|de riego|de salud|urbana|penitenciaria)"
)
# Verbo de obra + objeto de obra cercano (p. ej. "reposición de calzada", "habilitación espacios deportivos").
AFIN_OBRA = re.compile(
    r"\b(?:reposicion|mejoramiento|ampliacion|habilitacion|normalizacion|restauracion|remodelacion|"
    r"rehabilitacion|conservacion)\b.{0,60}?\b(?:" + _OBJETOS_OBRA + r")\b"
)
AFIN_MANT = re.compile(
    r"\b(?:mantencion|mantenimiento|reparacion)\b.{0,60}?\b(?:" + _OBJETOS_MANT + r")\b"
)
# Organismos de obras públicas: se consideran de obra, salvo que el nombre diga otra cosa.
SECTORES_AFIN = {"Obras Públicas"}
NO_OBRA = re.compile(
    r"aseo|vigilancia|guardias?|arriendo de (?:vehiculos?|camionetas?|buses|bus|camion|camiones)|"
    r"alimentacion|colacion|computador|notebook|insumos?|licencias?|software|combustible|"
    r"pasajes? (?:aereos?|de bus|de avion|terrestres?)|seguro|capacitacion|mobiliario|impresora|fotocopiad|telefon|internet|uniformes?|vestuario|"
    r"transporte|traslado|evento|navidad|medicament|farmac|dental|odontolog|laboratorio|ambulancia|"
    r"fumigac|sanitizac|desratizac|examenes|reactivos?|oxigeno|ropa|calzado|"
    r"vehiculos?|camionetas?|automoviles?|\bbuses\b|equipos? (?:medicos|computacionales|informaticos|de computacion)|"
    r"\binflables?\b|\bjuegos? (?:infantiles? )?(?:inflables?|recreativos?)\b|\bjuguetes?\b|\bsillas?\b|\bbancas?\b|\bescritorios?\b|"
    r"\bmuebles?\b|articulos? de (?:oficina|escritorio|libreria|aseo|cocina)|\butiles\b|\bdispositivos? (?:medicos?|clinicos?|de administracion|de terapia)\b|"
    r"intravenos|\bjeringas?\b|\bguantes\b|\bmascarillas?\b|material(?:es)? (?:clinicos?|medicos?|de oficina|de laboratorio|de aseo|de curacion)|"
    r"\bregalos?\b|\bcanastas?\b|\bpremios?\b|\bgas licuado\b|\bflores\b|\bcortinas?\b"
)
# Nombres que EMPIEZAN con un verbo de obra (así se nombran casi todas las obras públicas:
# "MEJORAMIENTO ...", "REPOSICION ...", "CONSERVACION ...", "CONSTRUCCION ...").
INICIO_OBRA = re.compile(
    r"^\W*(?:mejoramiento|reposicion|conservacion|construccion|ampliacion|habilitacion|normalizacion|"
    r"restauracion|remodelacion|rehabilitacion)\b"
)
# ...salvo que el resto del nombre muestre que es otra cosa (gestión, procesos, documentos...).
NO_INICIO_OBRA = re.compile(
    r"gestion|procesos?|calidad|clima|informatic|software|datos|capacidades|competencias|salud mental|"
    r"atencion|documentos?|archivos?|alimentos|biodiversidad|stock|medicamentos?"
)
# Materiales de construcción: los términos "fuertes" bastan solos; los genéricos (pintura, puertas, tuberías...)
# solo cuentan cuando la licitación es de suministro/compra, para no confundir un servicio con un material.
MAT_FUERTE = re.compile(
    r"material(?:es)? de (?:construccion|ferreteria|obra)|ferreteria|hormigon|\bcementos?\b|\baridos?\b|\bripio\b|\bgravilla\b|"
    r"\bestabilizado\b|\bfierros?\b|enfierradura|malla acma|volcanita|fibrocemento|ceramic[oa]s?|porcelanato|"
    r"baldosas?|ladrillos?|adoquines?|geotextil|gaviones?|prefabricad[oa]s?|emulsion asfaltica|"
    r"planchas? de (?:yeso|osb|zinc)|bloques? de hormigon|material(?:es)? granular(?:es)?|base granular|"
    r"base estabilizada|chancad[oa]|bischofita|carpeta asfaltica|mezcla asfaltica"
)
MAT_GENERICO = re.compile(
    r"tuberias?|canerias?|\bpvc\b|\bhdpe\b|artefactos? sanitarios?|griferia|\bpinturas?\b|esmaltes?|barniz|"
    r"impermeabilizante|\bmaderas?\b|\btableros?\b|\bpuertas?\b|\bventanas?\b|\bvidrios?\b|aislacion|"
    r"poliestireno|lana mineral|cables? electricos?|conductor(?:es)? electricos?|\bluminarias?\b|\bpostes?\b|"
    r"herramientas? (?:manuales|electricas|de construccion)|\bclavos\b|\bpernos\b|\bzinc\b|"
    r"senaletica vial|senalizacion vial|barreras? (?:de contencion|new jersey)|defensas? camineras?"
)
SUMINISTRO = re.compile(r"\b(?:suministros?|adquisicion|compra|provision|venta)\b")
# Maquinaria y equipos de obra.
MAQUINARIA = re.compile(
    r"maquinaria pesada|retroexcavadoras?|excavadoras?|motoniveladoras?|bulldozer|cargador(?:es)? frontal|"
    r"minicargador|rodillo (?:compactador|vibratorio)|andamios?|hormigoneras?|betoneras?|compactadoras?|"
    r"camion (?:tolva|pluma|grua)|\bgrua\b|grupo electrogeno|bombas? de hormigon"
)
# Estudios, ingeniería, ITO y planificación territorial.
ESTUDIOS = re.compile(
    r"topograf|mecanica de suelos|geotecni|calicatas?|sondajes?|ensayos? de (?:materiales|hormigon|suelos|laboratorio vial)|"
    r"control de calidad de (?:obras|hormigon|materiales)|inspeccion tecnica|\bito\b|asesoria a la inspeccion|"
    r"calculo estructural|proyectos? de (?:especialidades|arquitectura|ingenieria|electric|sanitari|climatizacion)|"
    r"diseno (?:estructural|sanitario|electrico|de ingenieria|de arquitectura)|"
    r"estudios? de (?:ingenieria|prefactibilidad|factibilidad|mecanica de suelos|impacto)|preinversion|\bpreinv\b|"
    r"consultoria de (?:ingenieria|arquitectura|obras?|diseno)|servicio de consultoria de diseno|fotogrametri|regularizacion de (?:vivienda|edificacion)|"
    r"plan(?:o)? regulador|planificacion territorial|\bprc\b|seccional"
)

# Versión de las reglas: si cambia, los registros guardados se vuelven a consultar y reclasificar.
REGLAS_VERSION = 7
LINEAS = ("Obras", "Materiales y suministros", "Maquinaria y equipos", "Estudios y servicios técnicos")
MOTIVOS = ("codigo", "nombre", "organismo", "descripcion")


def _material(t: str) -> bool:
    return bool(MAT_FUERTE.search(t) or (MAT_GENERICO.search(t) and SUMINISTRO.search(t)))


def _senales(t: str) -> set:
    """Señales de construcción distintas que aparecen en un texto."""
    rxs = (AFIN_FUERTE, AFIN_OBRA, AFIN_MANT, MAT_FUERTE, MAQUINARIA, ESTUDIOS)
    return {m.group(0) for rx in rxs for m in rx.finditer(t)}


# Los rubros de Mercado Público son categorías generales (p. ej. «Transporte de pasajeros por
# carretera»). Solo se usan para clasificar los que hablan de construcción o de insumos de obra;
# el resto se ignora, porque palabras sueltas como «carretera» o «ruta» llevaban a clasificar mal.
RUBRO_UTIL = re.compile(
    r"construc|edificac|ingenier|arquitect|\bobras?\b|urbaniz|hormig|cemento|asfalt|pavimen|ferreter|"
    r"tuberi|sanitari|electric|iluminac|alumbrado|maquinaria|excavac|cantera|aridos|madera|estructur|"
    r"topograf|geolog|pintura|aislante|techumbre|ventana|puerta|cerradura|griferi|ladrillo|vidrio|"
    r"agua potable|riego|herramienta|andamio|grua|equipo de (?:construccion|movimiento)|material(?:es)? de"
)


SENAL_DEBIL = {"ruta", "carretera"}


def rubros_utiles(rubros):
    return [r for r in (rubros or []) if RUBRO_UTIL.search(normalizar(r))]


def rubros_de_obra(rubros):
    """Rubros de construcción, pero solo si son la mayoría de los rubros de la licitación. Una compra de insumos
    médicos o mobiliario trae un par de rubros sueltos de «tuberías» o «madera» que no la hacen una obra."""
    todos = [r for r in (rubros or []) if r]
    utiles = rubros_utiles(todos)
    return utiles if utiles and len(utiles) * 2 >= len(todos) else []


def motivo_afin(nombre: str, rubros, sector: str, descripcion: str = "", por_codigo: bool = False):
    """Por qué una licitación se considera de construcción (o None si no lo es):
    'nombre' (frases de obra, materiales, maquinaria o estudios en el nombre o en rubros de construcción),
    'organismo' (MOP y similares), 'descripcion' (al menos dos señales distintas en la descripción)."""
    t_solo_nombre = normalizar(nombre)
    t_nom = normalizar(f"{nombre} {' '.join(rubros_de_obra(rubros))}")
    # Si el nombre habla de transporte, aseo, insumos, etc., solo cuenta como construcción si además
    # trae una señal clara de obra, material, maquinaria o estudio (no basta «ruta» o «carretera»,
    # que también aparecen en servicios de transporte). Los rubros y la descripción no lo rescatan.
    if NO_OBRA.search(t_solo_nombre):
        if (_senales(t_solo_nombre) - SENAL_DEBIL) or _material(t_solo_nombre):
            return "nombre"
        return None
    if por_codigo:      # la mayoría de los productos tiene código de obra y el nombre no lo contradice
        return "codigo"
    if _senales(t_solo_nombre) or _material(t_solo_nombre):
        return "nombre"
    if _senales(t_nom) or _material(t_nom):
        return "nombre"
    if INICIO_OBRA.match(t_solo_nombre) and not NO_INICIO_OBRA.search(t_nom):
        return "nombre"
    if sector in SECTORES_AFIN:
        return "organismo"
    if descripcion and len(_senales(normalizar(descripcion))) >= 2:
        return "descripcion"
    return None


def es_afin_texto(nombre: str, rubros, sector: str, descripcion: str = "") -> bool:
    return motivo_afin(nombre, rubros, sector, descripcion) is not None


def linea_de(nombre: str, rubros) -> str:
    """Línea de negocio de una licitación de construcción: obras, materiales, maquinaria o estudios."""
    t = normalizar(f"{nombre} {' '.join(rubros_de_obra(rubros))}")
    if ESTUDIOS.search(t):
        return LINEAS[3]
    obra = AFIN_FUERTE.search(t) or AFIN_OBRA.search(t) or AFIN_MANT.search(t)
    if _material(t) and (SUMINISTRO.search(t) or not obra):
        return LINEAS[1]
    if MAQUINARIA.search(t) and not obra:
        return LINEAS[2]
    return LINEAS[0]


# Clasificación referencial del organismo comprador: (patrón, sector, ministerio).
# El primer patrón que coincida define el resultado. Editable.
REGLAS_SECTOR = [
    (r"gobierno regional|\bgore\b", "Gobierno Regional", None),
    (r"municipal|\bdaem\b|\bcormu\b", "Municipalidades", None),
    (r"servicio de salud|hospital|cesfam|cecosf|\bsapu\b|subsecretaria de salud|seremi de salud|"
     r"cenabast|fonasa|instituto de salud publica", "Salud", "Ministerio de Salud"),
    (r"serviu|vivienda y urbanismo|minvu|seremi de vivienda", "Vivienda y Urbanismo",
     "Ministerio de Vivienda y Urbanismo"),
    (r"obras publicas|vialidad|direccion de arquitectura|obras hidraulicas|direccion general de aguas|"
     r"agua potable rural|concesiones|direccion de planeamiento|obras portuarias|direccion de aeropuertos|"
     r"\bmop\b", "Obras Públicas", "Ministerio de Obras Públicas"),
    (r"universidad|instituto profesional|centro de formacion tecnica|\bcft\b|\bduoc\b|\binacap\b",
     "Educación superior", None),
    (r"junji|junaeb|integra|servicio local de educacion|\bslep\b|educacion|escuela|liceo|colegio|"
     r"jardin infantil", "Educación", "Ministerio de Educación"),
    (r"carabineros|policia de investigaciones|\bpdi\b|ejercito|armada|fuerza aerea|\bfach\b|defensa|"
     r"estado mayor|bomberos|senapred|onemi|delegacion presidencial|seguridad publica",
     "Defensa, seguridad y emergencias", None),
    (r"gendarmeria|registro civil|reinsercion|mejor ninez|sename|servicio medico legal|justicia|"
     r"tribunal|asistencia judicial|fiscalia|defensoria", "Justicia", None),
    (r"transportes|telecomunicaciones|ferrocarriles|\befe\b|sectra", "Transportes",
     "Ministerio de Transportes y Telecomunicaciones"),
    (r"agricultura|\bsag\b|indap|conaf|\binia\b|riego|\bcnr\b|forestal|\bodepa\b",
     "Agricultura", "Ministerio de Agricultura"),
    (r"energia|\bsec\b|\bcne\b", "Energía", "Ministerio de Energía"),
    (r"medio ambiente|evaluacion ambiental|\bsma\b|\bsea\b", "Medio Ambiente",
     "Ministerio del Medio Ambiente"),
    (r"bienes nacionales", "Bienes Nacionales", "Ministerio de Bienes Nacionales"),
    (r"corfo|sercotec|sernatur|turismo|economia|pesca|mineria|sernageomin|enami",
     "Economía, minería y fomento", None),
    (r"desarrollo social|fosis|senama|senadis|injuv|conadi", "Desarrollo social y familia",
     "Ministerio de Desarrollo Social y Familia"),
    (r"deporte|\bind\b|cultura|patrimonio", "Deporte, cultura y patrimonio", None),
    (r"trabajo|sence|previsional|\bips\b|seguridad social", "Trabajo y previsión",
     "Ministerio del Trabajo y Previsión Social"),
    (r"hacienda|servicio de impuestos|tesoreria|aduanas|dipres|chilecompra|compras publicas|contraloria",
     "Hacienda y control", None),
]


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #
def normalizar(texto) -> str:
    """Minúsculas, sin tildes ni apóstrofes, espacios simples."""
    t = unicodedata.normalize("NFD", str(texto or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").lower()
    t = t.replace("'", "").replace("’", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def ocultar(texto) -> str:
    """Quita el ticket de cualquier texto antes de imprimirlo."""
    t = str(texto)
    if TICKET:
        t = t.replace(TICKET, "***")
    return re.sub(r"(ticket=)[^&\s'\"]+", r"\1***", t, flags=re.I)


def log(*partes) -> None:
    print(ocultar(" ".join(str(p) for p in partes)), flush=True)


def fecha_iso(valor) -> str | None:
    """'2026-11-20T15:00:00.000' -> '2026-11-20T15:00:00'."""
    if not valor:
        return None
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})", str(valor))
    if m:
        return f"{m.group(1)}T{m.group(2)}"
    m = re.match(r"(\d{4}-\d{2}-\d{2})$", str(valor))
    return f"{m.group(1)}T23:59:59" if m else None


def es_numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# --------------------------------------------------------------------------- #
# Acceso a la API
# --------------------------------------------------------------------------- #
class ErrorApi(Exception):
    pass


class ErrorTicket(Exception):
    pass


class ErrorCuota(Exception):
    pass


SESION = requests.Session()
SESION.headers.update({"User-Agent": "CChC-OHiggins-PanelLicitaciones/1.0"})


def consultar(params: dict, intentos: int = 5) -> dict:
    """Consulta la API con reintentos. Nunca deja el ticket en mensajes de error."""
    ultimo = "sin respuesta"
    for n in range(1, intentos + 1):
        try:
            r = SESION.get(ENDPOINT, params={**params, "ticket": TICKET}, timeout=60)
            try:
                datos = r.json()
            except ValueError:
                datos = None
            if isinstance(datos, dict) and "Listado" in datos and r.status_code < 400:
                return datos
            mensaje = ""
            if isinstance(datos, dict):
                mensaje = str(datos.get("Mensaje") or datos.get("mensaje") or "")
            bajo = normalizar(mensaje)
            if "simult" not in bajo:
                if "ticket" in bajo and any(p in bajo for p in ("invalid", "no valid", "no existe", "inexistente")):
                    raise ErrorTicket(mensaje)
                if any(p in bajo for p in ("excedido", "limite", "maximo de", "cuota")):
                    raise ErrorCuota(mensaje)
            ultimo = f"HTTP {r.status_code}: {mensaje or r.text[:120]}"
        except (ErrorTicket, ErrorCuota):
            raise
        except requests.RequestException as e:
            ultimo = f"{type(e).__name__}: {e}"
        if n < intentos:
            time.sleep(min(60, 2 * n * n))  # 2, 8, 18, 32 s
    raise ErrorApi(ocultar(ultimo))


# --------------------------------------------------------------------------- #
# Lógica de negocio
# --------------------------------------------------------------------------- #
# (slug, nombre, patrón sobre el texto normalizado de RegionUnidad, comunas de la región)
REGIONES = [
    ("arica", "Arica y Parinacota", r"arica|parinacota", 4),
    ("tarapaca", "Tarapacá", r"tarapaca", 7),
    ("antofagasta", "Antofagasta", r"antofagasta", 9),
    ("atacama", "Atacama", r"atacama", 9),
    ("coquimbo", "Coquimbo", r"coquimbo", 15),
    ("valparaiso", "Valparaíso", r"valparaiso", 38),
    ("metropolitana", "Metropolitana de Santiago", r"metropolitana|santiago", 52),
    ("ohiggins", "O'Higgins", r"higgins|sexta region", 33),
    ("maule", "Maule", r"\bmaule\b", 30),
    ("nuble", "Ñuble", r"nuble", 21),
    ("biobio", "Biobío", r"bio ?bio", 33),
    ("araucania", "La Araucanía", r"araucania", 32),
    ("losrios", "Los Ríos", r"los rios", 12),
    ("loslagos", "Los Lagos", r"los lagos", 30),
    ("aysen", "Aysén", r"aysen|ibanez del campo", 10),
    ("magallanes", "Magallanes y la Antártica Chilena", r"magallanes|antartica", 11),
]
SLUGS = [r[0] for r in REGIONES]
NOMBRE_REGION = {r[0]: r[1] for r in REGIONES}
_PATRONES_REGION = [(r[0], re.compile(r[2])) for r in REGIONES]
_ROMANOS = {"i": "tarapaca", "ii": "antofagasta", "iii": "atacama", "iv": "coquimbo", "v": "valparaiso",
            "vi": "ohiggins", "vii": "maule", "viii": "biobio", "ix": "araucania", "x": "loslagos",
            "xi": "aysen", "xii": "magallanes", "xiii": "metropolitana", "xiv": "losrios",
            "xv": "arica", "xvi": "nuble"}
_RE_ROMANO = re.compile(r"^(?:region\s+)?(xvi|xv|xiv|xiii|xii|xi|x|ix|viii|vii|vi|v|iv|iii|ii|i)\s+region\b|"
                        r"^region\s+(xvi|xv|xiv|xiii|xii|xi|x|ix|viii|vii|vi|v|iv|iii|ii|i)\b")


def region_de(region, comuna):
    """Región (slug) de la unidad compradora, o None si no se puede determinar.
    Ojo: es la región de quien compra, no necesariamente donde se ejecuta la obra."""
    t = normalizar(region)
    if t:
        for slug, patron in _PATRONES_REGION:
            if patron.search(t):
                return slug
        m = _RE_ROMANO.match(t)
        if m:
            return _ROMANOS.get(m.group(1) or m.group(2))
        return None
    return REGION_PRINCIPAL if normalizar(comuna) in COMUNAS_OHIGGINS else None


def es_ohiggins(region, comuna) -> bool:
    r = normalizar(region)
    if r:
        return "higgins" in r or r.startswith("vi region") or "sexta region" in r
    return normalizar(comuna) in COMUNAS_OHIGGINS


def clasificar(organismo: str, unidad: str):
    texto = normalizar(f"{organismo} {unidad}")
    for patron, sector, ministerio in REGLAS_SECTOR:
        if re.search(patron, texto):
            return sector, ministerio
    return "Otros organismos", None


def tipo_de(codigo: str, lic: dict):
    t = lic.get("Tipo")
    if not t:
        m = re.search(r"-([A-Z0-9]{2})\d{2}$", codigo or "")
        t = m.group(1) if m else None
    return t, TIPOS.get(t, t)


ESTADOS = {5: "Publicada", 6: "Cerrada", 7: "Desierta", 8: "Adjudicada", 15: "Revocada", 18: "Revocada", 19: "Suspendida"}


def estado_norm(texto) -> str:
    """Deja el estado con un nombre simple: Publicada, Cerrada, Desierta, Adjudicada, Revocada o Suspendida."""
    t = normalizar(texto)
    for clave, nombre in (("desiert", "Desierta"), ("revoc", "Revocada"), ("adjudic", "Adjudicada"),
                          ("suspend", "Suspendida"), ("cerrad", "Cerrada"), ("public", "Publicada")):
        if t.startswith(clave):
            return nombre
    return str(texto or "").strip() or "Cerrada"


def estado_de(lic: dict, item_lista: dict) -> str:
    """Estado del proceso según Mercado Público (las licitaciones activas llegan como 'Publicada')."""
    texto = str(lic.get("Estado") or "").strip()
    if texto:
        return texto
    try:
        return ESTADOS.get(int(lic.get("CodigoEstado") or item_lista.get("CodigoEstado")), "Publicada")
    except (TypeError, ValueError):
        return "Publicada"


def construir_registro(lic: dict, item_lista: dict, hoy: str, g: str = REGION_PRINCIPAL) -> dict:
    codigo = lic.get("CodigoExterno") or item_lista.get("CodigoExterno")
    comp = lic.get("Comprador") or {}
    fechas = lic.get("Fechas") or {}
    items = (lic.get("Items") or {}).get("Listado") or []

    organismo = (comp.get("NombreOrganismo") or "").strip()
    unidad = (comp.get("NombreUnidad") or "").strip()
    sector, ministerio = clasificar(organismo, unidad)

    rubros = []
    con_codigo = de_obra = 0
    for it in items:
        nombre = (it.get("Categoria") or "").strip()
        if nombre and nombre not in rubros:
            rubros.append(nombre)
        cods = [re.sub(r"\D", "", str(it.get(campo) or "")) for campo in ("CodigoCategoria", "CodigoProducto")]
        cods = [c for c in cods if len(c) >= 8]          # UNSPSC de 8 dígitos
        if cods:
            con_codigo += 1
            if any(c.startswith(AFIN_PREFIJOS) for c in cods):
                de_obra += 1
    # Por código solo si la mayoría de los productos de la licitación son de obra: un único ítem de obra
    # (una tubería, una pintura) en una compra de insumos o mobiliario no la hace "afín a construcción".
    afin_codigo = con_codigo > 0 and de_obra / con_codigo >= PROPORCION_CODIGO
    nombre_lic = (lic.get("Nombre") or item_lista.get("Nombre") or "").strip()
    descripcion = (lic.get("Descripcion") or "").strip()[:(DESC_MAX_OH if g == REGION_PRINCIPAL else DESC_MAX_OTRAS)]
    motivo = motivo_afin(nombre_lic, rubros, sector, descripcion, por_codigo=afin_codigo)
    afin = motivo is not None

    monto = lic.get("MontoEstimado")
    monto = monto if es_numero(monto) and monto > 0 else None
    tipo, tipo_nombre = tipo_de(codigo, lic)
    cierre = fecha_iso(lic.get("FechaCierre") or fechas.get("FechaCierre") or item_lista.get("FechaCierre"))

    return {
        "id": codigo,
        "nombre": nombre_lic,
        "descripcion": descripcion,
        "tipo": tipo,
        "tipo_nombre": tipo_nombre,
        "organismo": organismo,
        "unidad": unidad,
        "comuna": (comp.get("ComunaUnidad") or "").strip(),
        "region": (comp.get("RegionUnidad") or "").strip(),
        "reg": g,
        "sector": sector,
        "ministerio": ministerio,
        "rubros": rubros[:6],
        "afin": afin,
        "afin_cod": afin_codigo,   # parte por código de rubro; el resto se reevalúa en cada ejecución
        "afin_motivo": motivo,
        "linea": linea_de(nombre_lic, rubros) if afin else None,
        "reglas": REGLAS_VERSION,
        "monto": monto,
        "moneda": (lic.get("Moneda") or "").strip() or None,
        "publicacion": fecha_iso(fechas.get("FechaPublicacion")),
        "estado": estado_de(lic, item_lista),
        "cierre": cierre,
        "url": URL_FICHA.format(codigo=codigo),
    }


def construir_entrada(lic: dict, item_lista: dict, hoy: str) -> dict:
    """Entrada de caché: r=1 (región identificada, con su registro en d y la región en g) o
    r=0 (sin región identificable; n=1 marca que ya se consultó con la versión nacional)."""
    comp = lic.get("Comprador") or {}
    g = region_de(comp.get("RegionUnidad"), comp.get("ComunaUnidad"))
    if g is None:
        return {"r": 0, "t": hoy, "n": 1}
    return {"r": 1, "g": g, "t": hoy, "d": construir_registro(lic, item_lista, hoy, g)}


# --------------------------------------------------------------------------- #
# Seguimiento de licitaciones cerradas
# --------------------------------------------------------------------------- #
# Cuando una licitación de la región deja de estar activa, queda en cache["cerradas"]. Cada cierto
# tiempo se consulta su estado y, si fue adjudicada, la empresa y el monto adjudicado.
CAMPOS_CERRADA = ("id", "nombre", "descripcion", "tipo_nombre", "organismo", "unidad", "comuna", "sector",
                  "rubros", "afin_cod", "afin_motivo", "reg", "reglas", "monto", "moneda", "publicacion", "cierre", "url")


def a_fecha(texto):
    try:
        return datetime.strptime(str(texto)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def compactar(reg: dict) -> dict:
    """Deja solo lo necesario de una licitación para la tabla de seguimiento."""
    c = {k: reg.get(k) for k in CAMPOS_CERRADA}
    c["descripcion"] = (c.get("descripcion") or "")[:500]
    c["rubros"] = (c.get("rubros") or [])[:4]
    return c


def extraer_adjudicacion(lic: dict):
    """Datos de adjudicación que informa la API: fecha, oferentes, acta y empresas con su monto.
    Devuelve None si la licitación aún no informa nada de esto."""
    adj = lic.get("Adjudicacion") if isinstance(lic.get("Adjudicacion"), dict) else {}
    items = (lic.get("Items") or {}).get("Listado") or []
    por_empresa = {}
    for it in items:
        a = it.get("Adjudicacion") if isinstance(it.get("Adjudicacion"), dict) else None
        if not a:
            continue
        rut = str(a.get("RutProveedor") or "").strip()
        nombre = str(a.get("NombreProveedor") or "").strip()
        if not (rut or nombre):
            continue
        cant, unit = a.get("Cantidad"), a.get("MontoUnitario")
        monto = cant * unit if es_numero(cant) and es_numero(unit) else 0
        e = por_empresa.setdefault(rut or normalizar(nombre), {"rut": rut, "nombre": nombre, "monto": 0})
        e["monto"] += monto
        if nombre and not e["nombre"]:
            e["nombre"] = nombre
    empresas = sorted(por_empresa.values(), key=lambda e: (-e["monto"], e["nombre"]))[:10]
    try:
        oferentes = int(adj.get("NumeroOferentes"))
    except (TypeError, ValueError):
        oferentes = None
    acta = str(adj.get("UrlActa") or "").strip()
    out = {
        "fecha": fecha_iso(adj.get("Fecha")),
        "oferentes": oferentes,
        "acta": acta if acta.lower().startswith(("http://", "https://")) else None,
        "empresas": [{"rut": e["rut"], "nombre": e["nombre"], "monto": round(e["monto"])} for e in empresas],
    }
    out["monto"] = sum(e["monto"] for e in out["empresas"]) or None
    if not (out["empresas"] or out["fecha"] or out["oferentes"] or out["acta"]):
        return None
    return out


def aplicar_detalle(c: dict, lic: dict, item_lista: dict, hoy: str, ahora_iso: str) -> bool:
    """Actualiza una licitación en seguimiento con lo que informa la API (estado y adjudicación).
    Devuelve False si resultó estar abierta de nuevo (plazo ampliado): ya no corresponde a esta lista."""
    estado = estado_norm(estado_de(lic, item_lista))
    cierre = fecha_iso((lic.get("Fechas") or {}).get("FechaCierre") or lic.get("FechaCierre")) or c.get("cierre")
    if estado == "Publicada":
        if cierre and cierre >= ahora_iso:
            return False
        estado = "Cerrada"
    c["cierre"] = cierre
    if estado != c.get("estado"):
        c["estado"], c["estado_desde"] = estado, hoy
    c["adj"] = extraer_adjudicacion(lic)
    c["revisado"] = hoy
    return True


def resultado_final(c: dict, hoy_d) -> bool:
    """True cuando ya no hace falta seguir consultando la licitación."""
    e = c.get("estado")
    if e in ("Desierta", "Revocada"):
        return True
    if e == "Adjudicada":
        if (c.get("adj") or {}).get("empresas"):
            return True
        desde = a_fecha(c.get("estado_desde"))
        return desde is not None and (hoy_d - desde).days >= 10   # la API no informó la empresa
    return False


def toca_revisar(c: dict, hoy_d) -> bool:
    """Cada 2 días durante las 2 primeras semanas tras el cierre, cada 7 hasta los 60 días y cada 14 después."""
    if c.get("final") or c.get("sin_resultado"):
        return False
    if not c.get("revisado"):
        return True
    cierre = a_fecha(c.get("cierre")) or a_fecha(c.get("desde")) or hoy_d
    edad = (hoy_d - cierre).days
    if edad > SEG_MAX_DIAS:
        c["sin_resultado"] = True
        return False
    cada = 2 if edad <= 14 else 7 if edad <= 60 else 14
    ultima = a_fecha(c.get("revisado"))
    return ultima is None or (hoy_d - ultima).days >= cada


def _seguible(d: dict, g: str) -> bool:
    """Se siguen todas las licitaciones de todas las regiones."""
    return True


def _compacta_region(d: dict, g: str) -> dict:
    c = compactar(d)
    if g != REGION_PRINCIPAL:
        c["descripcion"] = (c.get("descripcion") or "")[:DESC_CERRADA_OTRAS]
    c["reg"] = g
    return c


def pasar_a_seguimiento(cache: dict, activas: dict, ahora_iso: str, hoy: str) -> int:
    """Las licitaciones que ya no están activas (o cuyo plazo venció) pasan a seguimiento.
    Debe llamarse ANTES de borrar de la caché las que dejaron de estar activas."""
    cerradas = cache.setdefault("cerradas", {})
    cache.setdefault("seguimiento_desde", hoy)
    nuevas = 0
    for cod, e in cache["detalles"].items():
        if e.get("r") != 1 or cod in cerradas or not e.get("d"):
            continue
        d = e["d"]
        g = e.get("g") or REGION_PRINCIPAL
        if not _seguible(d, g):
            continue
        cierre = fecha_iso((activas.get(cod) or {}).get("FechaCierre")) or d.get("cierre")
        if cod in activas and not (cierre and cierre < ahora_iso):
            continue                      # sigue abierta
        c = _compacta_region(d, g)
        c["cierre"] = cierre
        c.update(estado="Cerrada", estado_desde=hoy, revisado=None, adj=None, desde=hoy)
        cerradas[cod] = c
        nuevas += 1
    hoy_d = a_fecha(hoy)
    for cod in [k for k, c in cerradas.items()
                if (a_fecha(c.get("cierre")) or hoy_d) < hoy_d - timedelta(
                    days=SEG_RETENCION_DIAS if (c.get("reg") or REGION_PRINCIPAL) == REGION_PRINCIPAL else SEG_RETENCION_OTRAS)]:
        del cerradas[cod]
    return nuevas


def _reclasificar(c: dict, lic: dict, hoy: str) -> None:
    """Vuelve a calcular lo que depende del código de rubro con las reglas vigentes."""
    g = c.get("reg") or REGION_PRINCIPAL
    nuevo = construir_registro(lic, {}, hoy, g)
    c["afin_cod"] = nuevo["afin_cod"]
    c["rubros"] = (nuevo.get("rubros") or [])[:4]
    c["reg"] = g
    c["reglas"] = REGLAS_VERSION


def seguimiento(cache: dict, activas: dict, hoy: str, ahora_iso: str, t0: float):
    """Consulta el estado de las licitaciones cerradas. Devuelve (consultadas, cupo_agotado)."""
    cerradas = cache.setdefault("cerradas", {})
    historial = cache.get("historial") or {}
    descartadas = set(cache.setdefault("descartadas", []))
    hoy_d = a_fecha(hoy)
    # Las de O'Higgins que el panel ya había registrado en su historial pero no están en seguimiento (cerraron
    # antes de existir esta función) se recuperan consultándolas por su código.
    recuperar = [c for c, v in historial.items()
                 if (len(v) < 4 or v[3] == REGION_PRINCIPAL)
                 and c not in activas and c not in cerradas and c not in descartadas]
    # Registros guardados con otra versión de las reglas de clasificación: se consultan de nuevo.
    rehacer = sorted(c for c, v in cerradas.items() if v.get("reglas") != REGLAS_VERSION)
    set_rehacer = set(rehacer)
    revisar = sorted((c for c, v in cerradas.items() if c not in set_rehacer and toca_revisar(v, hoy_d)),
                     key=lambda c: cerradas[c].get("revisado") or "")
    cola = [(c, False) for c in rehacer] + [(c, True) for c in recuperar] + [(c, False) for c in revisar]
    log(f"Seguimiento: {len(cerradas)} en la lista; por reclasificar: {len(rehacer)}; "
        f"por recuperar del historial: {len(recuperar)}; por revisar: {len(revisar)}")
    consultadas = seguidas = 0
    for cod, recuperando in cola:
        if consultadas >= SEG_MAX_CONSULTAS:
            log(f"Seguimiento: tope de {SEG_MAX_CONSULTAS} consultas por ejecución; el resto sigue en la próxima.")
            break
        if (time.monotonic() - t0) / 60 >= MAX_MINUTOS:
            log("Seguimiento: se acabó el tiempo de esta ejecución; el resto sigue en la próxima.")
            break
        try:
            resp = consultar({"codigo": cod})
        except ErrorCuota as e:
            log(f"Seguimiento: cupo diario de la API agotado ({e}).")
            cache["descartadas"] = sorted(descartadas)
            return consultadas, True
        except ErrorApi as e:
            seguidas += 1
            log(f"Aviso: falló el seguimiento de {cod}: {e}")
            if seguidas >= 10:
                break
            continue
        seguidas = 0
        consultadas += 1
        listado = resp.get("Listado") or []
        if not listado:                      # la API no la devolvió: no se insiste en cada ejecución
            if recuperando:
                descartadas.add(cod)
            else:
                c = cerradas[cod]
                c["revisado"] = hoy
                if c.get("reglas") != REGLAS_VERSION:     # no se puede recalcular el código: se descarta por prudencia
                    c["afin_cod"], c["reglas"] = False, REGLAS_VERSION
        else:
            lic = listado[0]
            if recuperando:
                entrada = construir_entrada(lic, {}, hoy)
                if entrada.get("r") != 1 or not _seguible(entrada["d"], entrada["g"]):
                    descartadas.add(cod)
                    time.sleep(PAUSA_SEG)
                    continue
                c = _compacta_region(entrada["d"], entrada["g"])
                c.update(estado="Cerrada", estado_desde=hoy, revisado=None, adj=None, desde=hoy)
                cerradas[cod] = c
            else:
                c = cerradas[cod]
            if aplicar_detalle(c, lic, {}, hoy, ahora_iso):
                if c.get("reglas") != REGLAS_VERSION:
                    _reclasificar(c, lic, hoy)
                c["final"] = resultado_final(c, hoy_d)
            else:
                cerradas.pop(cod, None)
        if consultadas % 100 == 0:
            guardar_cache(cache)
        time.sleep(PAUSA_SEG)
    cache["descartadas"] = sorted(descartadas)
    return consultadas, False


def clasificar_cerrada(r: dict):
    """Motivo por el que una cerrada es afín (o None), con las reglas vigentes. El código de rubro solo se
    respeta si el registro se calculó con la versión actual de las reglas (los antiguos marcaban de más)."""
    vigente = r.get("reglas") == REGLAS_VERSION
    motivo = motivo_afin(r.get("nombre", ""), r.get("rubros"), r.get("sector", ""), r.get("descripcion", ""),
                         por_codigo=bool(r.get("afin_cod")) and vigente)
    if motivo is None and vigente and r.get("afin_motivo") == "descripcion":
        motivo = "descripcion"        # se clasificó por la descripción completa, que aquí está recortada
    return motivo


def exportar_cerradas(cache: dict, hoy: str) -> dict:
    """Escribe docs/regiones/<region>-cerradas.json (una por región) y, para O'Higgins, docs/cerradas.json.
    Devuelve {region: (total, afines)}."""
    por_region = {s: [] for s in SLUGS}
    for c in (cache.get("cerradas") or {}).values():
        r = dict(c)
        g = r.get("reg") or REGION_PRINCIPAL
        if g not in por_region:
            continue
        motivo = clasificar_cerrada(r)
        r.pop("afin_cod", None)
        r["reg"] = g
        r["afin"] = motivo is not None
        r["afin_motivo"] = motivo
        r["linea"] = linea_de(r.get("nombre", ""), r.get("rubros")) if motivo else None
        for k in ("final", "desde"):
            r.pop(k, None)
        por_region[g].append(r)
    ahora = datetime.now(TZ)
    cuentas = {}
    for g, regs in por_region.items():
        regs.sort(key=lambda r: (r.get("cierre") or "", r.get("id") or ""), reverse=True)
        if g == REGION_PRINCIPAL:
            desde = cache.get("historial_desde") or cache.get("seguimiento_desde") or hoy
        else:
            desde = cache.get("seguimiento_desde_nac") or hoy
        salida = {
            "generado": ahora.isoformat(timespec="seconds"),
            "generado_texto": ahora.strftime("%d-%m-%Y %H:%M"),
            "fuente": "Dirección ChileCompra - API de Mercado Público",
            "reg": g,
            "region_nombre": NOMBRE_REGION[g],
            "solo_afines": False,
            "desde": desde,
            "total": len(regs),
            "licitaciones": regs,
        }
        texto = json.dumps(salida, ensure_ascii=False, separators=(",", ":"))
        escribir_atomico(RUTA_REGIONES / f"{g}-cerradas.json", texto)
        if g == REGION_PRINCIPAL:
            escribir_atomico(RUTA_CERRADAS, texto)     # copia con el nombre de siempre
        cuentas[g] = (len(regs), sum(1 for r in regs if r.get("afin")))
    return cuentas


# --------------------------------------------------------------------------- #
# Caché
# --------------------------------------------------------------------------- #
def cargar_cache() -> dict:
    if RUTA_CACHE.exists():
        try:
            c = json.loads(RUTA_CACHE.read_text(encoding="utf-8"))
            if isinstance(c, dict) and isinstance(c.get("detalles"), dict):
                return c
        except (OSError, ValueError):
            log("Aviso: no se pudo leer la caché; se reconstruirá desde cero.")
    return {"version": 1, "detalles": {}}


def escribir_atomico(ruta: Path, contenido: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(contenido, encoding="utf-8")
    tmp.replace(ruta)


def _j(o) -> str:
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def serializar_cache(cache: dict) -> str:
    """JSON válido con una entrada por línea en los diccionarios grandes: git guarda solo las líneas que
    cambian y el historial del repositorio no crece con cada ejecución."""
    partes = []
    for k in sorted(cache):
        v = cache[k]
        if k in ("detalles", "cerradas", "historial") and isinstance(v, dict):
            filas = ",\n".join(f"{_j(str(c))}:{_j(x)}" for c, x in sorted(v.items()))
            partes.append(f"{_j(k)}:{{\n{filas}\n}}" if filas else f"{_j(k)}:{{}}")
        else:
            partes.append(f"{_j(k)}:{_j(v)}")
    return "{\n" + ",\n".join(partes) + "\n}\n"


def guardar_cache(cache: dict) -> None:
    escribir_atomico(RUTA_CACHE, serializar_cache(cache))


def _reevaluar(reg: dict) -> str | None:
    """Motivo de afinidad con las reglas vigentes, sobre lo ya guardado."""
    if reg.get("reglas") != REGLAS_VERSION:
        # Aún no se vuelve a consultar con las reglas nuevas: se aplican solo las de texto (sin el código de
        # rubro, que era la causa de los falsos positivos) hasta que se actualice.
        return motivo_afin(reg.get("nombre", ""), reg.get("rubros"), reg.get("sector", ""), reg.get("descripcion", ""))
    return motivo_afin(reg.get("nombre", ""), reg.get("rubros"), reg.get("sector", ""), reg.get("descripcion", ""),
                       por_codigo=bool(reg.get("afin_cod")))


def _escribir_regiones(por_region, historial, activas, cache, hoy, parcial, sin_clasificar, sin_migrar):
    """Un archivo de vigentes por región + el índice con los conteos."""
    hist_por_region = {s: [] for s in SLUGS}
    for v in historial.values():
        g = v[3] if len(v) > 3 else REGION_PRINCIPAL
        if g in hist_por_region:
            hist_por_region[g].append(v[:3])
    ahora = datetime.now(TZ)
    base = {
        "generado": ahora.isoformat(timespec="seconds"),   # hora de término, no de inicio
        "generado_texto": ahora.strftime("%d-%m-%Y %H:%M"),
        "fuente": "Dirección ChileCompra - API de Mercado Público",
        "total_activas_pais": len(activas),
        "sin_clasificar": sin_clasificar,
        "sin_migrar": sin_migrar,
        "parcial": parcial,
        "demo": DEMO,
    }
    indice = dict(base)
    indice["regiones"] = {}
    for g in SLUGS:
        regs = por_region[g]
        desde = (cache.get("historial_desde") if g == REGION_PRINCIPAL else cache.get("historial_desde_nac"))
        salida = dict(base)
        salida.update({
            "reg": g,
            "region_nombre": NOMBRE_REGION[g],
            "total_region": len(regs),
            "historial_desde": desde,
            "historial": sorted(hist_por_region[g]),
            "licitaciones": regs,
        })
        texto = json.dumps(salida, ensure_ascii=False, separators=(",", ":"))
        escribir_atomico(RUTA_REGIONES / f"{g}.json", texto)
        if g == REGION_PRINCIPAL:
            salida_legacy = dict(salida)
            escribir_atomico(RUTA_SALIDA, json.dumps(salida_legacy, ensure_ascii=False, separators=(",", ":")))
        indice["regiones"][g] = {
            "nombre": NOMBRE_REGION[g],
            "comunas": next(r[3] for r in REGIONES if r[0] == g),
            "vigentes": len(regs),
            "afines": sum(1 for r in regs if r.get("afin")),
        }
    sin_region = sum(1 for c in activas if (cache["detalles"].get(c) or {}).get("r") == 0
                     and (cache["detalles"].get(c) or {}).get("n"))
    indice["sin_region"] = sin_region
    return indice


# --------------------------------------------------------------------------- #
# Programa principal
# --------------------------------------------------------------------------- #
def main() -> int:
    if not TICKET:
        log("ERROR: falta la variable MERCADO_PUBLICO_TICKET (secreto del repositorio).")
        return 2
    if not (BASE_URL.startswith("https://") or re.match(r"http://(127\.0\.0\.1|localhost)(:\d+)?$", BASE_URL)):
        log("ERROR: MP_BASE_URL debe ser https (o http solo hacia localhost).")
        return 2

    ahora = datetime.now(TZ)
    hoy = ahora.strftime("%Y-%m-%d")
    ahora_iso = ahora.strftime("%Y-%m-%dT%H:%M:%S")

    log("Consultando licitaciones activas del país...")
    try:
        lista = consultar({"estado": "activas"})
    except ErrorTicket as e:
        log(f"ERROR: la API rechazó el ticket ({e}). Revise el secreto MERCADO_PUBLICO_TICKET.")
        return 3
    except (ErrorCuota, ErrorApi) as e:
        log(f"ERROR: no se pudo obtener el listado de activas: {e}")
        return 1

    activas = {}
    for it in lista.get("Listado") or []:
        cod = it.get("CodigoExterno")
        if cod:
            activas[cod] = it
    if not activas:
        log("La API devolvió 0 licitaciones activas; no se modifican los datos.")
        return 1
    log(f"Licitaciones activas en el país: {len(activas)}")

    cache = cargar_cache()
    detalles = cache["detalles"]
    inicializado = bool(cache.get("inicializado"))
    cache.setdefault("seguimiento_desde_nac", hoy)
    cache.setdefault("historial_desde_nac", hoy)
    nuevas_cerradas = pasar_a_seguimiento(cache, activas, ahora_iso, hoy)   # antes de borrar las inactivas
    if nuevas_cerradas:
        log(f"Licitaciones que pasan a seguimiento (ya no están activas): {nuevas_cerradas}")
    for cod in [c for c in detalles if c not in activas]:  # ya no están activas
        del detalles[cod]

    for e in detalles.values():   # registros guardados con otra versión de las reglas: se vuelven a consultar
        if e.get("r") == 1 and (e.get("d") or {}).get("reglas") != REGLAS_VERSION:
            e["t"] = "2000-01-01"

    lim_oh = (ahora - timedelta(days=REFRESCO_DIAS)).strftime("%Y-%m-%d")
    lim_otras = (ahora - timedelta(days=REFRESCO_DIAS_OTRAS)).strftime("%Y-%m-%d")
    refrescar_oh, refrescar_otras, sin_migrar_lista = [], [], []
    for c, e in detalles.items():
        if e.get("r") == 1:
            if (e.get("g") or REGION_PRINCIPAL) == REGION_PRINCIPAL:
                if e.get("t", hoy) < lim_oh:
                    refrescar_oh.append(c)
            elif e.get("t", hoy) < lim_otras:
                refrescar_otras.append(c)
        elif not e.get("n"):     # entradas de la versión anterior (solo O'Higgins): se consultan una vez más
            sin_migrar_lista.append(c)
    nuevas = [c for c in activas if c not in detalles]
    # Orden: primero lo de O'Higgins y lo nuevo, luego la migración nacional y al final el refresco de las demás.
    pendientes = refrescar_oh + nuevas + sin_migrar_lista + refrescar_otras
    log(f"Por consultar en detalle: {len(nuevas)} nuevas + {len(refrescar_oh)} de O'Higgins a refrescar + "
        f"{len(sin_migrar_lista)} por clasificar por región + {len(refrescar_otras)} de otras regiones a refrescar")

    consultadas = fallidas = seguidas = 0
    parcial, motivo = False, ""
    cuota_agotada = False
    inicio_detalles = time.monotonic()
    for cod in pendientes:
        if consultadas >= MAX_DETALLES:
            parcial, motivo = True, "se alcanzó el tope de consultas de esta ejecución"
            break
        if (time.monotonic() - inicio_detalles) / 60 >= MAX_MINUTOS:
            parcial, motivo = True, f"se alcanzó el tiempo máximo de la ejecución ({MAX_MINUTOS:g} min); el resto sigue en la próxima"
            break
        try:
            resp = consultar({"codigo": cod})
        except ErrorTicket as e:
            log(f"ERROR: la API rechazó el ticket ({e}).")
            guardar_cache(cache)
            return 3
        except ErrorCuota as e:
            parcial, motivo = True, f"cupo diario de la API agotado ({e})"
            cuota_agotada = True
            break
        except ErrorApi as e:
            fallidas += 1
            seguidas += 1
            log(f"Aviso: falló {cod}: {e}")
            if seguidas >= 10:
                parcial, motivo = True, "demasiados errores seguidos de la API"
                break
            continue
        seguidas = 0
        consultadas += 1
        listado = resp.get("Listado") or []
        if listado:
            era_nueva = cod not in detalles
            previa = detalles.get(cod, {})
            entrada = construir_entrada(listado[0], activas[cod], hoy)
            # "v" = fecha en que el panel vio la licitación por primera vez. Solo se marca
            # cuando la caché ya estaba completa (si no, la primera carga entera sería "nueva").
            if entrada.get("r") == 1:
                if era_nueva and inicializado:
                    entrada["v"] = hoy
                elif previa.get("v"):
                    entrada["v"] = previa["v"]
            detalles[cod] = entrada
        else:
            fallidas += 1
        if consultadas % 100 == 0:
            guardar_cache(cache)
            log(f"  ...{consultadas} consultadas")
        time.sleep(PAUSA_SEG)
    guardar_cache(cache)

    # Seguimiento de las cerradas (estado, empresa adjudicada, monto). Si falla, el panel de vigentes igual se actualiza.
    if not cuota_agotada:
        try:
            n_seg, cuota_agotada = seguimiento(cache, activas, hoy, ahora_iso, inicio_detalles)
            log(f"Seguimiento: {n_seg} consultas")
        except ErrorTicket as e:
            log(f"ERROR: la API rechazó el ticket ({e}).")
            guardar_cache(cache)
            return 3
        except Exception as e:  # noqa: BLE001 - nada del seguimiento debe impedir publicar los vigentes
            log(f"Aviso: el seguimiento de cerradas falló y se reintentará en la próxima ejecución: {ocultar(type(e).__name__ + ': ' + str(e))}")
        guardar_cache(cache)

    sin_clasificar = sum(1 for c in activas if c not in detalles)
    sin_migrar = sum(1 for c in activas if (detalles.get(c) or {}).get("r") == 0 and not detalles[c].get("n"))
    if not sin_clasificar and not inicializado:  # primera carga completa: desde ahora se marcan las nuevas
        cache["inicializado"] = True
        guardar_cache(cache)
    if not sin_migrar:
        cache["nacional"] = True
    if sin_clasificar:
        parcial = True
        motivo = motivo or "algunas consultas fallaron y se reintentarán en la próxima ejecución"
    if sin_migrar:
        parcial = True
        motivo = motivo or f"falta clasificar por región {sin_migrar} licitaciones; sigue en la próxima ejecución"
    log(f"Detalles consultados: {consultadas}; fallidos: {fallidas}; sin clasificar: {sin_clasificar}; por clasificar por región: {sin_migrar}")
    if parcial:
        log(f"Actualización PARCIAL: {motivo}.")

    por_region = {s: [] for s in SLUGS}
    for cod, e in detalles.items():
        if e.get("r") != 1 or cod not in activas:
            continue
        g = e.get("g") or REGION_PRINCIPAL
        if g not in por_region:
            continue
        reg = dict(e["d"])
        reg["reg"] = g
        reg["visto"] = e.get("v")
        # Las reglas de texto pueden mejorar entre ejecuciones: se reevalúan sobre lo ya guardado.
        motivo_a = _reevaluar(reg)
        reg["afin"] = motivo_a is not None
        reg["afin_motivo"] = motivo_a
        reg["linea"] = linea_de(reg.get("nombre", ""), reg.get("rubros")) if motivo_a else None
        cierre_lista = fecha_iso(activas[cod].get("FechaCierre"))
        if cierre_lista:  # el listado trae el cierre vigente (por si se amplió el plazo)
            reg["cierre"] = cierre_lista
        if reg.get("cierre") and reg["cierre"] < ahora_iso:  # ya no recibe ofertas
            continue
        por_region[g].append(reg)
    for regs in por_region.values():
        regs.sort(key=lambda r: (r.get("cierre") or "9999", r.get("id") or ""))

    # Historial: cada licitación queda registrada (aunque luego cierre), con su fecha de publicación, monto en
    # CLP y si es de construcción. Con él se arma la evolución mensual. O'Higgins: [pub, clp, afin];
    # otras regiones: [pub, clp, afin, región].
    historial = cache.setdefault("historial", {})
    cache.setdefault("historial_desde", hoy)
    for g, regs in por_region.items():
        for r in regs:
            pub = (r.get("publicacion") or r.get("visto") or hoy)[:10]
            clp = r["monto"] if (r.get("moneda") in (None, "CLP", "Peso Chileno") and r.get("monto")) else 0
            fila = [pub, int(clp), 1 if r.get("afin") else 0]
            if g != REGION_PRINCIPAL:
                fila.append(g)
            historial[r["id"]] = fila
    corte_oh = (ahora - timedelta(days=HISTORIAL_DIAS_OH)).strftime("%Y-%m-%d")
    corte_otras = (ahora - timedelta(days=HISTORIAL_DIAS_OTRAS)).strftime("%Y-%m-%d")
    for cod in [k for k, v in historial.items() if v[0] < (corte_oh if len(v) < 4 else corte_otras)]:
        del historial[cod]
    guardar_cache(cache)

    indice = _escribir_regiones(por_region, historial, activas, cache, hoy, parcial, sin_clasificar, sin_migrar)
    log(f"Listo: {sum(len(v) for v in por_region.values())} licitaciones vigentes en el país; "
        f"{len(por_region[REGION_PRINCIPAL])} en la Región de O'Higgins.")
    try:
        cuentas = exportar_cerradas(cache, hoy)
        for g, (n, na) in cuentas.items():
            indice["regiones"][g]["cerradas"] = n
            indice["regiones"][g]["cerradas_afines"] = na
        log(f"Seguimiento: {sum(n for n, _ in cuentas.values())} licitaciones cerradas exportadas "
            f"({cuentas[REGION_PRINCIPAL][0]} en O'Higgins)")
    except Exception as e:  # noqa: BLE001
        log(f"Aviso: no se pudo escribir las cerradas: {ocultar(type(e).__name__ + ': ' + str(e))}")
    escribir_atomico(RUTA_INDICE, json.dumps(indice, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
