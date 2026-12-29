#!/usr/bin/env python3
"""Qué entra a la Sala de Situación: una sola regla para el motor de hechos y para las listas de notas del sitio.

Entra lo que cuenta una amenaza en curso o un daño a personas. No entran las notas que solo nombran un lugar (Navidad, turismo,
controles, política), los delitos e incidentes por alcohol, ni las piezas que no cuentan un suceso (explicativas, rogativas,
homenajes, balances). La nota descartada queda en el registro; solo deja de mostrarse como evento."""
import re
from clasificador import norm

# Los titulares llegan normalizados (sin tildes, «ñ» como «n», minúsculas).
AMENAZA = re.compile(r"\b(?:" + "|".join([
    # agua y tiempo
    r"inundaci\w*|inundad\w*|riadas?|desbord\w*|crecidas?|anegad\w*|turbion\w*|lluvias?|granizad\w*|granizos?|tormentas?|temporales",
    r"(?:el|un|fuerte|intenso) temporal|vientos? (?:fuertes?|intensos?|huracanad\w*|de (?:hasta )?\d+)|fuertes vientos|rafagas?|ventarron\w*|vendaval\w*|heladas?|nevadas?|surazo\w*|frente frio|ola de (?:calor|frio)",
    r"(?:altas|bajas) temperaturas|golpes? de calor|calor (?:extremo|intenso)|intenso calor|por el calor|sensacion termica|sequias?|super nino|fenomeno (?:de |del )?(?:el )?nino",
    r"sin agua|(?:corte|cortes|escasez|racionamiento) de agua",
    # tierra y fuego
    r"derrumbes?|deslizamientos?|mazamorras?|aluvion\w*|aludes?|sismos?|temblor\w*|terremotos?|socavon\w*|hundimientos?|erupcion\w*|incendi\w*|focos? de calor|humareda",
    # salud
    r"dengue|chikungu\w*|zika|influenza|gripe|covid\w*|coronavirus|brotes?|epidemi\w*|pandemi\w*|rabia|rabios\w*|sarampion|tos ferina|coqueluche|hantavirus",
    r"leishmani\w*|malaria|fiebre amarilla|intoxica\w*|contagi\w*|viruela|ebola|mpox|carbunco|salmonel\w*|mordedur\w*|desnutricion|(?:alerta|emergencia) sanitaria",
    # tecnológicas y respuesta
    r"explosion\w*|explot\w*|fuga de gas|derrames?|apagon\w*|colaps\w*|desplom\w*|naufragi\w*|avioneta|desastre\w*|damnificad\w*|evacua\w*|alerta (?:roja|naranja|amarilla)"]) + r")\b")
# un accidente entra solo si dejó víctimas
ACCIDENTE = re.compile(r"\b(?:accident\w*|choqu\w*|chocar?on|vuelc\w*|volc\w*|embarranc\w*|atropell\w*|arrollad\w*|colision\w*|despist\w*|embesti\w*|impact\w*|"
                       r"cae[rn]?\b|caida|ahog\w*|electrocut\w*|mina)")
VICTIMA = re.compile(r"\b(?:muert\w*|muere\w*|murio|murieron|fallec\w*|herid\w*|lesionad\w*|desaparecid\w*|atrapad\w*|sin vida|pierde la vida|decesos?|victimas?)\b")
DELITO = re.compile(r"\b(?:asalt\w*|atrac[oa]\w*|robos?|roban|robad[oa]s?|hurtos?|balead[oa]s?|balacera|tiroteo|ataques? armad\w*|sicari\w*|acribill\w*|linch\w*|asesin\w*|homicid\w*|feminicid\w*|"
                    r"infanticid\w*|violacion|violad[oa]s?|abusos? sexual\w*|estafa\w*|narco\w*|cocaina|marihuana|drogas?|aprehend\w*|arrestad\w*|capturan|capturad[oa]s?|condenad?[oa]?s?|"
                    r"sentencia\w*|juicio|audiencia|exigen justicia|piden justicia|delincuen\w*|antisocial\w*|ebri[oa]s?|ebriedad|alcohol\w*|borrach\w*|celos|rina|golpiza|acuchill\w*|apunal\w*)\b")
NO_SUCESO = re.compile(r"\b(?:se llama|que significa|conozca|sabias que|rogativa\w*|ultimo adios|despiden|homenaje\w*|rinden tributo|horoscopo|asi (?:enfrentan|viven)|pesebre\w*|villancico\w*|simulacro\w*)\b")
BALANCE = re.compile(r"\b(?:en lo que va (?:del|de) (?:la )?(?:ano|gestion)|(?:suma|registra|acumula|contabiliza)\w* \d[\w ]* en 20\d\d|concentra (?:el )?\d+|balance (?:anual|de (?:la )?gestion)|estadisticas?)\b")
NATURALES = ("hidrológica", "meteorológica", "climatológica", "geológica")
# un medio de otro país que no dice «Bolivia» está contando algo de allá (un «San Pablo» de El Salvador no es el de Potosí)
MEDIO_EXT = re.compile(r"(?:el ?salvador|guatemala|honduras|nicaragua|costa ?rica|panama|dominicana|argentina|chile|peru\b|colombia|ecuador|venezuela|paraguay|uruguay|mexico)")


def medio_extranjero(fuente, titulo):
    return bool(MEDIO_EXT.search(norm(fuente))) and "bolivi" not in norm(titulo)


def es_delito(titulo, tipo="", fal=0, her=0):
    """Crimen o incidente por alcohol sin víctimas masivas: no es un hecho de la Sala ni puede sumarse a otro."""
    return tipo not in NATURALES and (fal or 0) < 5 and (her or 0) < 10 and bool(DELITO.search(norm(titulo)))


def es_de_sala(titulo, tipo="", fal=0, her=0, fam=0):
    """True si la nota o el hecho describe una amenaza en curso o un daño a personas."""
    t = norm(titulo)
    fal, her, fam = fal or 0, her or 0, fam or 0
    if NO_SUCESO.search(t):
        return False
    if fal >= 5 or her >= 10:
        return True
    if tipo not in NATURALES and (DELITO.search(t) or BALANCE.search(t)):
        return False
    if fam or AMENAZA.search(t):
        return True
    return bool(ACCIDENTE.search(t) and (fal or her or VICTIMA.search(t)))


def marcar(eventos):
    """Marca con «sala»: False las notas de prensa que no son de la Sala (el sitio no las lista)."""
    fuera = 0
    for e in eventos:
        if e.get("origen") != "prensa":
            continue
        c = e.get("cifras") or {}
        if not medio_extranjero(e.get("fuente"), e.get("titulo")) and es_de_sala(e.get("titulo"), e.get("categoria"), c.get("fallecidos"), c.get("heridos"), c.get("familias")):
            e.pop("sala", None)
        else:
            e["sala"] = False
            fuera += 1
    return fuera
