#!/usr/bin/env python3
"""
Réponse automatique d'absence (répondeur Gmail) pour une ou plusieurs adresses Dito.
Utilise la même autorisation que signatures.py (aucun réglage en plus).

    python3 absence.py etat                              montre le répondeur de chaque adresse (ne change rien)
    python3 absence.py activer contact@hellodito.com ... active le répondeur sur ces adresses
    python3 absence.py activer                           active sur la liste ADRESSES ci-dessous
    python3 absence.py desactiver contact@hellodito.com  coupe le répondeur (sans adresse : liste ADRESSES)
    python3 absence.py tester avd@hellodito.com          active le texte TOUT DE SUITE pour 15 min, puis s'arrête seul
    python3 absence.py restaurer avd@hellodito.com       remet le répondeur qu'il y avait avant le test

Le répondeur démarre et s'arrête tout seul aux dates DEBUT et FIN : on peut l'activer dès maintenant.
"""

import html
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from signatures import DOSSIER, Google, http, lire_reglages_installation, sortir, urllib, SCOPE_GMAIL

# ============================== RÉGLAGES ==============================

# Adresses concernées si on n'en donne pas dans la commande. Vide tant que la liste n'est pas validée.
ADRESSES = [
    "dito@hellodito.com",
    "accueil@hellodito.com",
    "david@hellodito.com",
    "grandformat@hellodito.com",
    "natacha@hellodito.com",
    "pao@hellodito.com",
    "romain@hellodito.com",
    "yelena@hellodito.com",
]

# Heure de Monaco en hiver (UTC+1).
MONACO = timezone(timedelta(hours=1))
DEBUT = datetime(2026, 12, 24, 0, 0, tzinfo=MONACO)   # premier jour de fermeture, minuit
FIN = datetime(2027, 1, 4, 0, 0, tzinfo=MONACO)       # jour de reprise, minuit (le répondeur s'arrête)

SUJET = "Dito en pause jusqu'au 4 janvier / Back on 4 January"

# Texte en français, un paragraphe par ligne.
TEXTE_FR = [
    "Merci pour votre message !",
    "Nous faisons une petite pause pour les fêtes de fin d’année et serons de retour le lundi 4 janvier au matin.",
    "Toute l’équipe DITO vous souhaite de très belles fêtes et vous réserve de belles surprises pour 2027…",
    "Une chose est sûre : ça déménage !",
    "À très bientôt,",
    "L’équipe DITO",
]

# Texte en anglais, affiché en italique sous le français. [] = pas d'anglais.
TEXTE_EN = [
    "Thank you for your message!",
    "We are taking a short break for the festive season and will be back on Monday, 4 January, in the morning.",
    "The entire DITO team wishes you a wonderful festive season, and we have some exciting surprises in store for 2027…",
    "One thing is certain: we’re making moves!",
    "See you in the New Year!",
    "The DITO Team",
]

# True = ne répond qu'aux personnes de vos contacts. False = répond à tout le monde.
SEULEMENT_CONTACTS = False

# ======================================================================


def corps_html():
    fr = "".join("<p>%s</p>" % html.escape(t, quote=False) for t in TEXTE_FR)
    en = "".join("<p><i>%s</i></p>" % html.escape(t, quote=False) for t in TEXTE_EN)
    return fr + ("<br>" + en if en else "")


def url_vacation(email):
    e = urllib.parse.quote(email)
    return "https://gmail.googleapis.com/gmail/v1/users/%s/settings/vacation" % e


def ms(dt):
    return int(dt.timestamp() * 1000)


def date_lisible(valeur):
    if not valeur:
        return "-"
    return datetime.fromtimestamp(int(valeur) / 1000, MONACO).strftime("%d/%m/%Y %H:%M")


def cmd_etat(g):
    print("%-32s %-10s %-17s %-17s %s" % ("ADRESSE", "RÉPONDEUR", "DÉBUT", "FIN", "SUJET"))
    for u in g.utilisateurs():
        if u.get("suspended") or u.get("archived"):
            continue
        email = u["primaryEmail"]
        try:
            code, v = http("GET", url_vacation(email), g.jeton(email, SCOPE_GMAIL))
        except RuntimeError as ex:
            print("%-32s ❌ %s" % (email, ex))
            continue
        if code != 200:
            print("%-32s ❌ %s" % (email, v.get("error", v)))
            continue
        actif = "✅ oui" if v.get("enableAutoReply") else "non"
        print("%-32s %-10s %-17s %-17s %s" % (email, actif, date_lisible(v.get("startTime")),
                                              date_lisible(v.get("endTime")), v.get("responseSubject", "")[:40]))


def regler(g, adresses, activer):
    if not adresses:
        sortir("Aucune adresse. Exemple : python3 absence.py %s contact@hellodito.com accueil@hellodito.com"
               % ("activer" if activer else "desactiver"))
    corps = {"enableAutoReply": False}
    if activer:
        corps = {
            "enableAutoReply": True,
            "responseSubject": SUJET,
            "responseBodyHtml": corps_html(),
            "restrictToContacts": SEULEMENT_CONTACTS,
            "restrictToDomain": False,
            "startTime": str(ms(DEBUT)),
            "endTime": str(ms(FIN)),
        }
    erreurs = 0
    for email in adresses:
        try:
            code, rep = http("PUT", url_vacation(email), g.jeton(email, SCOPE_GMAIL), corps)
            if code != 200:
                raise RuntimeError("Gmail a répondu %s : %s" % (code, rep.get("error", rep)))
            print("  ✅ %s : répondeur %s" % (email, "programmé du %s au %s" % (
                DEBUT.strftime("%d/%m/%Y"), (FIN - timedelta(days=1)).strftime("%d/%m/%Y")) if activer else "coupé"))
        except RuntimeError as ex:
            erreurs += 1
            print("  ❌ %s : %s" % (email, ex))
    if erreurs:
        print("\n%d erreur(s)." % erreurs)


def cmd_tester(g, email, minutes):
    """Active le répondeur tout de suite, pour quelques minutes seulement, puis il s'arrête seul."""
    jeton = g.jeton(email, SCOPE_GMAIL)
    code, actuel = http("GET", url_vacation(email), jeton)
    if code != 200:
        sortir("Répondeur de %s illisible (%s) : %s" % (email, code, actuel))
    os.makedirs(DOSSIER, exist_ok=True)
    sauvegarde = os.path.join(DOSSIER, "repondeur-avant-test-%s.json" % email)
    if not os.path.exists(sauvegarde):  # on garde la toute première version
        with open(sauvegarde, "w", encoding="utf-8") as f:
            json.dump(actuel, f, ensure_ascii=False, indent=1)
    maintenant = datetime.now(timezone.utc)
    fin = maintenant + timedelta(minutes=minutes)
    corps = {
        "enableAutoReply": True, "responseSubject": SUJET, "responseBodyHtml": corps_html(),
        "restrictToContacts": False, "restrictToDomain": False,
        "startTime": str(ms(maintenant - timedelta(minutes=1))), "endTime": str(ms(fin)),
    }
    code, rep = http("PUT", url_vacation(email), jeton, corps)
    if code != 200:
        sortir("Gmail a répondu %s : %s" % (code, rep.get("error", rep)))
    print("✅ Répondeur de test actif sur %s jusqu'à %s (heure de Monaco), puis il s'arrête seul."
          % (email, fin.astimezone(MONACO).strftime("%H:%M")))
    print("   Envoyez-lui un mail depuis une AUTRE adresse (Gmail ne répond pas à soi-même,")
    print("   et ne répond qu'une fois par expéditeur tant que le texte ne change pas).")
    if actuel.get("enableAutoReply"):
        print("   Son ancien répondeur est gardé de côté. Pour le remettre : python3 absence.py restaurer %s" % email)


def cmd_restaurer(g, email):
    sauvegarde = os.path.join(DOSSIER, "repondeur-avant-test-%s.json" % email)
    if not os.path.exists(sauvegarde):
        sortir("Aucune sauvegarde pour %s." % email)
    ancien = json.load(open(sauvegarde, encoding="utf-8"))
    code, rep = http("PUT", url_vacation(email), g.jeton(email, SCOPE_GMAIL), ancien)
    if code != 200:
        sortir("Gmail a répondu %s : %s" % (code, rep.get("error", rep)))
    print("✅ Ancien répondeur remis sur %s." % email)


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("etat", "activer", "desactiver", "tester", "restaurer"):
        print(__doc__)
        return
    g = Google(lire_reglages_installation())
    adresses = args[1:] or ADRESSES
    if args[0] == "etat":
        cmd_etat(g)
    elif args[0] == "tester":
        if len(args) < 2:
            sortir("Exemple : python3 absence.py tester avd@hellodito.com")
        cmd_tester(g, args[1], int(args[2]) if len(args) > 2 else 15)
    elif args[0] == "restaurer":
        if len(args) < 2:
            sortir("Exemple : python3 absence.py restaurer avd@hellodito.com")
        cmd_restaurer(g, args[1])
    else:
        regler(g, adresses, args[0] == "activer")


if __name__ == "__main__":
    main()
