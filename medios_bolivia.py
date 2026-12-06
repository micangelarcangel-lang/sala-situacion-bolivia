# -*- coding: utf-8 -*-
"""Registro de fuentes de información de Bolivia por categoría (televisión, radio, prensa nacional y regional, agencias, instituciones, gobernaciones, SEDES, alcaldías).

Cada portal se lee con captacion.captar_portal (RSS, API de WordPress, sitemap, buscador de noticias, portada o navegador) y el resultado por portal queda
en docs/captacion_estado.json: lo que no responda se ve ahí y se corrige o se retira; nada se da por funcionando sin esa lectura.
La lista NO es definitiva: los dominios marcados con «?» son probables y se confirman con la primera lectura real."""

# categoría → {nombre: url base}
REGISTRO = {
    "prensa": {
        "La Razón": "https://www.la-razon.com", "Opinión": "https://www.opinion.com.bo", "Los Tiempos": "https://www.lostiempos.com", "El Deber": "https://eldeber.com.bo",
        "Página Siete": "https://www.paginasiete.bo", "Visión 360": "https://www.vision360.bo", "El Nuevo Cambio": "https://elnuevocambio.com.bo", "Brújula Digital": "https://brujuladigital.net",
        "Eju.tv": "https://eju.tv", "El Alteño": "https://elalteno.com.bo", "Bolivia Verifica": "https://boliviaverifica.bo", "El Diario": "https://www.eldiario.net",
        "La Patria": "https://lapatriaenlinea.com", "Correo del Sur": "https://correodelsur.com", "El Día": "https://eldia.com.bo", "Bolivia.com": "https://www.bolivia.com",
        "Oxígeno": "https://oxigeno.bo", "Urgente.bo": "https://urgente.bo", "Infodeinteres": "https://infodeinteres.com",
        "Jornada": "https://www.jornadanet.com", "Hoy Bolivia": "https://www.hoybolivia.com", "Ahora el Pueblo": "https://ahoraelpueblo.bo",
        "El Potosí": "https://elpotosi.net", "La Voz de Tarija": "https://lavozdetarija.com", "El País Tarija": "https://elpais.bo", "El Mundo": "https://www.elmundo.com.bo",
        "Sol de Pando": "https://soldepando.com", "La Palabra del Beni": "https://lapalabradelbeni.com.bo", "El Nuevo Día": "https://elnuevodia.com.bo",
        "Nuevo Sur": "https://www.nuevosur.com.bo", "Prensa Mercosur": "https://prensamercosur.com", "Sociedad Nueva": "https://sociedadnueva.com.bo",
        "Chaco Digital": "https://www.chacodigital.com.bo", "Radar Bolivia": "https://www.radarbolivia.com", "Visión Beni": "https://www.visionbeni.com",
    },
    "television": {
        "Unitel": "https://unitel.bo", "Red Uno": "https://www.reduno.com.bo", "ATB": "https://www.atb.com.bo", "Bolivia TV": "https://www.boliviatv.bo",
        "Bolivisión": "https://redbolivision.tv.bo", "PAT": "https://redpat.tv", "Cadena A": "https://cadenaa.tv", "Gigavisión": "https://gigavision.tv",
        "Red UNO Santa Cruz": "https://www.reduno.com.bo/nacional", "TVU": "https://www.tvu.bo", "Canal 11 Tarija": "https://www.canal11.bo",
        "Telesur Bolivia": "https://www.telesurtv.net/bolivia",
    },
    "radio": {
        "Radio Panamericana": "https://panamericana.bo", "Radio Fides": "https://www.radiofides.com", "Noticias Fides": "https://noticiasfides.com", "Erbol": "https://erbol.com.bo",
        "FM Bolivia": "https://www.fmbolivia.com", "Radio Compañera": "https://www.radiocompanera.com", "Radio Patria Nueva": "https://www.patrianueva.bo",
        "Radio Illimani": "https://www.radioilimani.gob.bo", "Radio Kollasuyo": "https://www.radiokollasuyo.com", "Radio Santa Cruz": "https://www.radiosantacruz.com.bo",
        "Radio Metropolitana": "https://www.radiometropolitana.com.bo", "Radio Deseo": "https://www.radiodeseo.com", "Radio Líder": "https://www.radiolider.com.bo",
        "Radio Mundial": "https://www.radiomundial.com.bo", "Radio Pío XII": "https://www.radiopioxii.org", "Radio Aclo": "https://www.radioaclo.org",
        "Radio Sucre": "https://www.radiosucre.com", "Radio San Gabriel": "https://radiosangabriel.org.bo", "Radio Loyola": "https://www.radioloyola.org", "Radio Nacional de Huanuni": "https://www.radiohuanuni.com",
        "Red Patria Nueva": "https://www.redpatrianueva.bo",
    },
    "agencia": {
        "ABI": "https://abi.bo", "Erbol Digital": "https://erbol.com.bo", "Chaski Clandestina": "https://www.chaskiclandestina.com",
        "Bolivia Verifica (agencia)": "https://boliviaverifica.bo",
    },
    "oficial": {
        "SENAMHI": "https://www.senamhi.gob.bo", "Defensa Civil / VIDECI": "https://defensacivil.gob.bo", "Min. Defensa": "https://www.mindef.gob.bo", "ABC": "https://www.abc.gob.bo",
        "Min. Salud": "https://www.minsalud.gob.bo", "INE": "https://www.ine.gob.bo",
        "Presidencia": "https://www.presidencia.gob.bo", "Min. Gobierno": "https://www.mingobierno.gob.bo", "Policía Boliviana": "https://www.policia.bo",
        "Min. Obras Públicas": "https://www.oopp.gob.bo", "Min. Medio Ambiente y Agua": "https://www.mmaya.gob.bo", "Min. Desarrollo Rural": "https://www.desarrollorural.gob.bo",
        "ABT (incendios)": "https://www.abt.gob.bo", "SERNAP": "https://www.sernap.gob.bo", "SENASAG": "https://www.senasag.gob.bo", "SERGEOMIN": "https://www.sergeomin.gob.bo",
        "ANH": "https://www.anh.gob.bo", "YPFB": "https://www.ypfb.gob.bo", "ENDE": "https://www.ende.bo", "AASANA": "https://www.aasana.gob.bo", "BoA": "https://www.boa.bo",
        "Observatorio San Calixto": "https://www.osc.org.bo", "AGETIC": "https://www.agetic.gob.bo", "Min. Educación": "https://www.minedu.gob.bo",
        "Defensoría del Pueblo": "https://www.defensoria.gob.bo", "Min. Trabajo": "https://www.mintrabajo.gob.bo", "Min. Planificación": "https://www.planificacion.gob.bo",
        "SEMAPA / Aguas": "https://www.mmaya.gob.bo/noticias",
        "INLASA": "https://www.inlasa.gob.bo", "CENETROP": "https://www.cenetrop.org.bo", "SNIS-VE": "https://snis.minsalud.gob.bo", "ASUSS": "https://www.asuss.gob.bo",
    },
    "gobernacion": {
        "Gob. La Paz": "https://lapaz.gob.bo", "Gob. Cochabamba": "https://gobernaciondecochabamba.bo", "Gob. Santa Cruz": "https://santacruz.gob.bo", "Gob. Oruro": "https://www.oruro.gob.bo",
        "Gob. Potosí": "https://potosi.gob.bo", "Gob. Chuquisaca": "https://www.chuquisaca.gob.bo", "Gob. Tarija": "https://www.tarija.gob.bo", "Gob. Beni": "https://beni.gob.bo",
        "Gob. Pando": "https://pando.gob.bo",
    },
    # los nueve SEDES, con las direcciones que indicó el Dr. Quispe el 05/12/2026 (Santa Cruz tiene dominio propio y portal ciudadano; Tarija y Beni van dentro del portal de su gobernación)
    "sedes": {
        "SEDES La Paz": "https://www.sedeslapaz.gob.bo", "SEDES Cochabamba": "https://www.sedescochabamba.gob.bo", "SEDES Santa Cruz": "https://sedescz.gob.bo",
        "SEDES Santa Cruz (portal ciudadano)": "https://ciudadano.santacruz.gob.bo/sedes/servicios",
        "SEDES Oruro": "https://www.sedesoruro.gob.bo", "SEDES Potosí": "https://www.sedespotosi.gob.bo", "SEDES Chuquisaca": "https://sedeschuquisaca.gob.bo",
        "SEDES Tarija": "https://www.tarija.gob.bo/gobierno/servicios-departamentales/sedes", "SEDES Beni": "https://beni.gob.bo/unidades-desconcentradas",
        "SEDES Pando": "https://pando.gob.bo/sedes",
    },
    "internacional": {
        "OPS Bolivia": "https://www.paho.org/es/bolivia", "ONU Bolivia": "https://bolivia.un.org/es", "UNICEF Bolivia": "https://www.unicef.org/bolivia", "PMA Bolivia": "https://es.wfp.org/paises/bolivia",
        "GRUS": "https://grus.org.bo/gestionderiesgodedesastres", "ORAS-CONHU": "https://orasconhu.org",
    },
    "ong": {
        "Cruz Roja Boliviana": "https://www.ifrc.org/es/national-societies-directory/cruz-roja-boliviana", "Practical Action": "https://practicalaction.org",
    },
    "municipio": {
        "GAMEA El Alto": "https://www.elalto.gob.bo", "GAM La Paz": "https://www.lapaz.bo", "GAM Cochabamba": "https://www.cochabamba.bo", "GAM Santa Cruz": "https://www.gamscz.bo",
        "GAM Sucre": "https://www.sucre.bo", "GAM Tarija": "https://www.tarija.bo", "GAM Oruro": "https://www.oruro.bo", "GAM Potosí": "https://www.potosi.bo",
        "GAM Trinidad": "https://www.trinidad.bo", "GAM Cobija": "https://www.cobija.bo", "GAM Quillacollo": "https://www.quillacollo.bo", "GAM Sacaba": "https://www.sacaba.bo",
        "GAM Montero": "https://www.montero.bo", "GAM Yacuiba": "https://www.yacuiba.bo", "GAM Riberalta": "https://www.riberalta.bo",
    },
}

# los de lectura más valiosa (agencia estatal, señal oficial y medios nacionales de mayor volumen) se leen en cada ejecución;
# el resto se lee por turnos (los menos recientes primero) para no pasar el presupuesto de tiempo de la ejecución
NUCLEO = {"La Razón", "Opinión", "Los Tiempos", "El Deber", "Eju.tv", "Unitel", "Red Uno", "ATB", "Correo del Sur", "El Diario", "Brújula Digital", "Visión 360",
          "El Nuevo Cambio", "Bolivisión", "PAT", "Gigavisión", "Noticias Fides", "ABI", "Erbol", "Radio Panamericana", "SENAMHI", "Defensa Civil / VIDECI", "Min. Salud", "ABC", "Policía Boliviana", "El Alteño"}


def plano():
    """{nombre: base} sin repetidos (el primero que aparece gana) y {nombre: categoría}."""
    p, c = {}, {}
    for cat, d in REGISTRO.items():
        for n, u in d.items():
            if n not in p and u.rstrip("/") not in {x.rstrip("/") for x in p.values()}:
                p[n] = u; c[n] = cat
    return p, c
