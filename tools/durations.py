"""A duration in a plan.intent line is never a bare {duration} slot – "in
{duration}" would take "turn on the light in the hallway". Each language
says a duration as a number and a unit, or as one of a few fixed phrases.
tools/texts.py writes every {duration} line once for each."""

DURATIONS = {
    "en-US": ("(minute|minutes|hour|hours)", "(an hour|a minute|half an hour|a quarter of an hour|an hour and a half)"),
    "da-DK": ("(minut|minutter|time|timer)", "(en time|et minut|en halv time|et kvarter|halvanden time)"),
    "sv-SE": ("(minut|minuter|timme|timmar)", "(en timme|en minut|en halvtimme|en kvart|en och en halv timme)"),
    "nb-NO": ("(minutt|minutter|time|timer)", "(en time|ett minutt|en halvtime|et kvarter|halvannen time)"),
    "de-DE": ("(minute|minuten|stunde|stunden)",
              "(einer stunde|einer minute|einer halben stunde|einer viertelstunde|anderthalb stunden)"),
    "nl-NL": ("(minuut|minuten|uur)", "(een uur|een minuut|een half uur|een kwartier|anderhalf uur)"),
    "fr-FR": ("(minute|minutes|heure|heures)",
              "(une heure|une minute|une demi-heure|un quart d'heure|une heure et demie)"),
    "es-ES": ("(minuto|minutos|hora|horas)", "(una hora|un minuto|media hora|un cuarto de hora|una hora y media)"),
    "it-IT": ("(minuto|minuti|ora|ore)", "(un'ora|un minuto|mezz'ora|un quarto d'ora|un'ora e mezza)"),
    "pt-PT": ("(minuto|minutos|hora|horas)", "(uma hora|um minuto|meia hora|um quarto de hora|uma hora e meia)"),
    "pt-BR": ("(minuto|minutos|hora|horas)", "(uma hora|um minuto|meia hora|quinze minutos|uma hora e meia)"),
    "ca-ES": ("(minut|minuts|hora|hores)", "(una hora|un minut|mitja hora|un quart d'hora|una hora i mitja)"),
    "gl-ES": ("(minuto|minutos|hora|horas)", "(unha hora|un minuto|media hora|un cuarto de hora|unha hora e media)"),
    "eu-ES": ("(minutu|ordu)", "(ordu bat|minutu bat|ordu erdi|ordu laurden bat)"),
}


def expand(lang, lines):
    units, fixed = DURATIONS[lang]
    out = []
    for line in lines:
        if "{duration}" in line:
            out.append(line.replace("{duration}", "{n} " + units))
            out.append(line.replace("{duration}", fixed))
        else:
            out.append(line)
    return out
