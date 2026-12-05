"""Anzeige-Text: ersetzt ae/oe/ue-Umschreibungen in Berichtstexten durch echte Umlaute.

Nur Woerter aus einer festen Liste werden ersetzt - Plugin-Namen, Pfade und Einstellungs-Schluessel bleiben unveraendert.
"""
import re

MAP = {
    "abhaengen": "abhängen",
    "abhaengigkeiten": "abhängigkeiten",
    "aeltere": "ältere",
    "aendern": "ändern",
    "aendert": "ändert",
    "aenderungen": "änderungen",
    "affinitaet": "affinität",
    "armorstaender": "armorständer",
    "auffaellig": "auffällig",
    "auffaelligen": "auffälligen",
    "aufraeumen": "aufräumen",
    "ausfuehren": "ausführen",
    "ausgeloest": "ausgelöst",
    "aussagekraeftig": "aussagekräftig",
    "baumgroesse": "baumgröße",
    "befehlsbloecken": "befehlsblöcken",
    "befuellen": "befüllen",
    "begruendung": "begründung",
    "behaelter": "behälter",
    "benoetigt": "benötigt",
    "benoetigte": "benötigte",
    "berufsbloecken": "berufsblöcken",
    "beschaedigt": "beschädigt",
    "bewaehrte": "bewährte",
    "bewaehrten": "bewährten",
    "blockaenderung": "blockänderung",
    "bloecke": "blöcke",
    "bloecken": "blöcken",
    "datentraeger": "datenträger",
    "eintraege": "einträge",
    "enthaelt": "enthält",
    "erfuellt": "erfüllt",
    "erhoehen": "erhöhen",
    "erhoeht": "erhöht",
    "erwaegen": "erwägen",
    "faehigkeiten": "fähigkeiten",
    "faellt": "fällt",
    "fledermaeuse": "fledermäuse",
    "fluessigkeits": "flüssigkeits",
    "frueh": "früh",
    "frueher": "früher",
    "fuegt": "fügt",
    "fuellen": "füllen",
    "fuellt": "füllt",
    "fuer": "für",
    "geaendert": "geändert",
    "gebuendelt": "gebündelt",
    "gefuellt": "gefüllt",
    "gegenueber": "gegenüber",
    "gegenueberstellen": "gegenüberstellen",
    "geloescht": "gelöscht",
    "geprueft": "geprüft",
    "geprueften": "geprüften",
    "gesamtgroesse": "gesamtgröße",
    "geschaetztem": "geschätztem",
    "geschuetzte": "geschützte",
    "gewaehlten": "gewählten",
    "gewaehlter": "gewählter",
    "gleichmaessig": "gleichmäßig",
    "gleichmaessiger": "gleichmäßiger",
    "graeber": "gräber",
    "groesse": "größe",
    "groessen": "größen",
    "groesser": "größer",
    "groesste": "größte",
    "groessten": "größten",
    "groesster": "größter",
    "grundstuecks": "grundstücks",
    "guenstigsten": "günstigsten",
    "haelt": "hält",
    "haendler": "händler",
    "haengt": "hängt",
    "haeufig": "häufig",
    "haeufige": "häufige",
    "haeufigem": "häufigem",
    "haeufigeres": "häufigeres",
    "haeufiges": "häufiges",
    "haeufigste": "häufigste",
    "haeufung": "häufung",
    "hoechstens": "höchstens",
    "hoeher": "höher",
    "hoehere": "höhere",
    "hoeheres": "höheres",
    "huehner": "hühner",
    "kettenlaenge": "kettenlänge",
    "koennen": "können",
    "koennten": "könnten",
    "kompatibilitaet": "kompatibilität",
    "kuehe": "kühe",
    "kuerzen": "kürzen",
    "laedt": "lädt",
    "laenger": "länger",
    "laeuft": "läuft",
    "loesen": "lösen",
    "loesungen": "lösungen",
    "messqualitaet": "messqualität",
    "mitgefuehrtem": "mitgeführtem",
    "moeglich": "möglich",
    "moegliche": "mögliche",
    "moegliches": "mögliches",
    "moeglichst": "möglichst",
    "muell": "müll",
    "naechsten": "nächsten",
    "naechster": "nächster",
    "natuerliche": "natürliche",
    "noetig": "nötig",
    "noetige": "nötige",
    "oberflaeche": "oberfläche",
    "oeffentlich": "öffentlich",
    "oeffne": "öffne",
    "oeffnet": "öffnet",
    "praefix": "präfix",
    "praeziser": "präziser",
    "prioritaet": "priorität",
    "pruefen": "prüfen",
    "pruefsumme": "prüfsumme",
    "prueft": "prüft",
    "pruefung": "prüfung",
    "pruefungen": "prüfungen",
    "qualitaet": "qualität",
    "regelmaessig": "regelmäßig",
    "regelmaessige": "regelmäßige",
    "rueckgabe": "rückgabe",
    "rueckmeldungen": "rückmeldungen",
    "rueckstand": "rückstand",
    "ruestungsstaender": "rüstungsständer",
    "schaetzen": "schätzen",
    "schlaegt": "schlägt",
    "schluessel": "schlüssel",
    "schraegstrich": "schrägstrich",
    "schuetzt": "schützt",
    "spaeter": "später",
    "spuerbar": "spürbar",
    "staerkste": "stärkste",
    "taeglich": "täglich",
    "traege": "träge",
    "ueber": "über",
    "ueberdimensionieren": "überdimensionieren",
    "ueberhaupt": "überhaupt",
    "ueberlappende": "überlappende",
    "uebernommen": "übernommen",
    "ueberschreibt": "überschreibt",
    "uebersetzt": "übersetzt",
    "uebersichtliche": "übersichtliche",
    "uebersprungen": "übersprungen",
    "ueblichen": "üblichen",
    "unauffaellig": "unauffällig",
    "ungueltig": "ungültig",
    "ungueltige": "ungültige",
    "unnoetige": "unnötige",
    "unnoetiges": "unnötiges",
    "unterstuetzt": "unterstützt",
    "unterstuetzte": "unterstützte",
    "unveraendert": "unverändert",
    "unverschluesselt": "unverschlüsselt",
    "unvollstaendig": "unvollständig",
    "unzuverlaessig": "unzuverlässig",
    "veraendert": "verändert",
    "veraenderungen": "veränderungen",
    "verdaechtig": "verdächtig",
    "verfaelscht": "verfälscht",
    "verfuegbar": "verfügbar",
    "vergroessern": "vergrößern",
    "verkuerzt": "verkürzt",
    "verlaessliche": "verlässliche",
    "veroeffentlicht": "veröffentlicht",
    "verschluesseln": "verschlüsseln",
    "verschluesselt": "verschlüsselt",
    "verschluesselung": "verschlüsselung",
    "verzoegerung": "verzögerung",
    "vollstaendige": "vollständige",
    "vollstaendiges": "vollständiges",
    "waechst": "wächst",
    "waehlen": "wählen",
    "widersprueche": "widersprüche",
    "wofuer": "wofür",
    "zaehlt": "zählt",
    "zeitueberschreitung": "zeitüberschreitung",
    "zuechten": "züchten",
    "zurueck": "zurück",
    "zurueckgesetzt": "zurückgesetzt",
    "zuruecknehmen": "zurücknehmen",
    "zusaetzliche": "zusätzliche",
}

_WORD = re.compile(r"(?<![\w./\\])[A-Za-z]+(?![\w./\\])")


def umlaute(text):
    if not text:
        return text

    def rep(m):
        w = m.group(0)
        r = MAP.get(w.lower())
        if r is None:
            return w
        if w.isupper() and len(w) > 1:
            return r.upper()
        return r[0].upper() + r[1:] if w[0].isupper() else r
    return _WORD.sub(rep, text)


def schoener(text):
    """Umlaute + Pfeile fuer die Anzeige."""
    return umlaute(text).replace(" -> ", " → ").replace("->", "→") if text else text


# ---------------------------------------------------------------------------
# Einsteiger-Formulierungen fuer typische Befunde (Rohtext -> Alltagssprache)
# ---------------------------------------------------------------------------
_PLAIN = [
    (r"^TPS nur ([\d.]+) von 20", "Der Server ist zu langsam: nur {0} von 20 Ticks pro Sekunde (Ziel: 20). Spieler merken das als Ruckeln und verzögerte Aktionen."),
    (r"^MSPT Median ([\d.]+) ms > 50", "Jeder Server-Schritt dauert im Schnitt {0} ms, erlaubt sind 50 ms. Deshalb hängt das Spiel."),
    (r"^Heap ([\d.,]+ \w+) von ([\d.,]+ \w+) \((\d+)%\)\. Fast voll",
     "Der Arbeitsspeicher ist fast voll ({2} % von {1} belegt). Es drohen Ruckeln oder ein Absturz."),
    (r"^Heap .*\((\d+)%\)\.?$", "Der Arbeitsspeicher ist zu {0} % belegt."),
    (r"-> ([\d.]+)% der Zeit in Garbage Collection|→ ([\d.]+)% der Zeit in Garbage Collection",
     "Java verbringt {0}{1} % der Zeit mit Speicher-Aufräumen (Garbage Collection). Das bremst den Server."),
    (r"^Veraltete Java-Version \(([^)]+)\)", "Die Java-Version ({0}) ist veraltet. Aktuelle Minecraft-Versionen brauchen Java 17 oder 21."),
    (r"^(\d+) Entities geladen \(Top: ([^)]*)\)", "Sehr viele Tiere, Monster und Items sind geladen ({0}). Das kostet viel Rechenzeit. Am häufigsten: {1}."),
    (r"^Zusammenhang: MSPT folgt der (\w+)", "Der Lag wird schlimmer, je höher die {0} ist."),
    (r"Beim Profil waren 0 Spieler online", "Beim Profil war niemand online. Es zeigt nur den Leerlauf – für die Lag-Suche ein Profil aufnehmen, während es lagt."),
    (r"^Ticked-Modus", "Das Profil zeichnet nur sehr langsame Ticks auf. Die Prozente gelten für Lag-Spitzen, nicht für den Normalbetrieb."),
]


def einfach_text(text):
    """Fachsprache -> verstaendlicher Satz; ohne passende Regel der Originaltext."""
    if not text:
        return text
    m0 = re.match(r"^(\d+) kritische Probleme gefunden - zuerst: (.*)$", text)
    if m0:
        return f"Es gibt {m0.group(1)} dringende Probleme. Das wichtigste: " + einfach_text(m0.group(2))
    for rx, out in _PLAIN:
        m = re.search(rx, text)
        if m:
            g = [x or "" for x in m.groups()] + [""] * 3
            return out.format(*g)
    return text
