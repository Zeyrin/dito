#!/usr/bin/env python3
"""
Signatures mail Hello Dito : une seule signature, installée dans le Gmail de toute l'équipe.

À lancer dans Google Cloud Shell, après installer.sh.

    python3 signatures.py liste          montre ce que chacun va recevoir (ne change rien)
    python3 signatures.py apercu         écrit apercu.html (ne change rien)
    python3 signatures.py test           installe sur COMPTE_TEST seulement
    python3 signatures.py test x@y.com   installe sur un autre compte seulement
    python3 signatures.py test-simple    pareil, version simple (sans message ni bouton)
    python3 signatures.py simple a@.. b@..  version simple sur ces adresses précises
    python3 signatures.py tous           installe sur toute l'équipe

Pour changer la signature : modifiez le bloc RÉGLAGES ci-dessous
(commande : cloudshell edit signatures.py), enregistrez, relancez "tous".
"""

import html
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

# ============================== RÉGLAGES ==============================

# Compte utilisé par "test" et dont on reprend le logo actuel.
COMPTE_TEST = "avd@hellodito.com"

# Logo à gauche. "auto" = reprend le logo déjà présent dans la signature actuelle
# de COMPTE_TEST (le logo DITO print, design & more + Imprim'Vert).
# Sinon, collez l'adresse d'une image PNG/JPG en ligne.
URL_LOGO = "auto"
LOGO_LARGEUR = 150
LOGO_HAUTEUR = 120

# Message sous la signature. \n = retour à la ligne. "" = pas de message.
MESSAGE = (
    "Dito sera fermé du 24 décembre au 3 janvier 2027.\n"
    "Nous vous souhaitons de très belles fêtes et, chut, un scoop : en 2027, ça déménage…"
)
# Ligne en italique sous le message. "" = rien.
MESSAGE_PS = ""

# Variante gardée de côté :
# MESSAGE = ("Merci pour votre email, nous vous souhaitons de très belles fêtes. "
#            "L'équipe est actuellement en vacances et nous serons de retour en forme le 4 janvier. "
#            "À l'année prochaine !")
# MESSAGE_PS = "PS : En 2027, ça déménage…"

# Adresse postale. "" = masquée.
ADRESSE = ""

# Réseaux sociaux. "" = lien masqué.
INSTAGRAM = "https://www.instagram.com/ditomonaco/"
FACEBOOK = ""

# Bouton orange en bas. Mettez BANNIERE = None pour l'enlever.
BANNIERE = {"texte": "Découvrez notre catalogue PRINT !", "lien": "https://www.hellodito.com"}

# Valeurs utilisées quand l'annuaire Google est vide pour une personne.
TELEPHONE_PAR_DEFAUT = "+377 93 10 11 60"
POSTE_PAR_DEFAUT = "Team Dito"

# Boîtes communes, jamais touchées par "tous". Pour en inclure une, enlevez-la de cette liste.
BOITES_COMMUNES = [
    "accueil@hellodito.com",
    "assistance@hellodito.com",
    "contact@hellodito.com",
    "dito@hellodito.com",
    "grandformat@hellodito.com",
    "office@hellodito.com",
    "pao@hellodito.com",
]

# Autres comptes à ne jamais toucher.
COMPTES_EXCLUS = []

# Infos par personne. Elles passent AVANT l'annuaire Google.
# La clé est l'adresse mail OU le prénom (tel qu'il est dans Google, accents et majuscules ignorés).
# Champs possibles : nom, poste, telephone, email (adresse AFFICHÉE si différente du compte).
# Un champ absent = annuaire Google, sinon valeur par défaut.
EQUIPE = {
    "avd@hellodito.com": {"nom": "Anne-Valérie Dray", "poste": "Fondatrice", "telephone": "+377 93 10 11 62"},
    "david@hellodito.com": {"nom": "David-Alexandre Garoscio", "poste": "Directeur exécutif",
                            "telephone": "+377 93 10 11 66"},
    "natacha@hellodito.com": {"nom": "Natacha Morsain", "poste": "Couteau suisse 😊", "telephone": "+377 93 10 11 60"},
    "accueil@hellodito.com": {"nom": "Jenny", "poste": "Accueil clientèle", "telephone": "+377 93 10 11 68",
                              "email": "jenny@hellodito.com"},
    "dito@hellodito.com": {"nom": "Dito", "poste": "Accueil clientèle", "telephone": "+377 93 10 11 60"},
    "grandformat@hellodito.com": {"nom": "L'équipe Grand Format", "poste": "Signalétique / Tirage de plan",
                                  "telephone": "+377 93 10 11 65"},
    "pao@hellodito.com": {"nom": "Gabriel", "poste": "Studio graphique", "telephone": "+377 93 10 11 64",
                          "email": "gabriel@hellodito.com"},
    "romain@hellodito.com": {"nom": "Romain", "poste": "Chargé de production", "telephone": "+377 93 10 11 61"},
    "yelena@hellodito.com": {"nom": "Yelena", "poste": "Chargée de clientèle", "telephone": "+377 93 10 11 69"},
}

# Portables : à mettre dans reglages.py (jamais en ligne), par exemple
# MOBILES = {"david@hellodito.com": "+33 6 .. .. .. .."}
MOBILES = {}

# Couleurs du logo DITO actuel.
ORANGE = "#CB4F1C"
MARRON = "#4D3101"
MARRON_CLAIR = "#5E441B"
FOND_MESSAGE = "#F7F1EA"

# Réglages locaux : reglages.py (dans le même dossier) remplace les valeurs ci-dessus.
# Il n'est jamais écrasé par une mise à jour. Pour l'ouvrir : cloudshell edit reglages.py
_EQUIPE_KIT = EQUIPE
try:
    from reglages import *  # noqa: F401,F403
except ImportError:
    pass
# Vos fiches de reglages.py complètent celles du kit, champ par champ.
EQUIPE = {k: {**_EQUIPE_KIT.get(k, {}), **EQUIPE.get(k, {})} for k in set(_EQUIPE_KIT) | set(EQUIPE)}

# ======================================================================

DOSSIER = os.path.expanduser("~/.signatures-dito")
SCOPE_GMAIL = "https://www.googleapis.com/auth/gmail.settings.basic"
SCOPE_ANNUAIRE = "https://www.googleapis.com/auth/admin.directory.user.readonly"


def lire_reglages_installation():
    chemin = os.path.join(DOSSIER, "config.env")
    if not os.path.exists(chemin):
        sortir("Installation introuvable : lancez d'abord installer.sh.")
    conf = {}
    for ligne in open(chemin, encoding="utf-8"):
        if "=" in ligne:
            cle, val = ligne.strip().split("=", 1)
            conf[cle] = val
    return conf


def sortir(message):
    print("\n❌ " + message)
    sys.exit(1)


# ---------- Accès Google (sans clé : le compte de service signe via IAM) ----------

def http(methode, url, jeton=None, corps=None, formulaire=None, entetes=None):
    donnees = None
    h = dict(entetes or {})
    if jeton:
        h["Authorization"] = "Bearer " + jeton
    if corps is not None:
        donnees = json.dumps(corps).encode()
        h["Content-Type"] = "application/json"
    if formulaire is not None:
        donnees = urllib.parse.urlencode(formulaire).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=donnees, headers=h, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=30) as rep:
            return rep.status, json.loads(rep.read() or b"{}")
    except urllib.error.HTTPError as e:
        texte = e.read().decode(errors="replace")
        try:
            return e.code, json.loads(texte)
        except ValueError:
            return e.code, {"error": texte}


class Google:
    def __init__(self, conf):
        self.sa = conf["COMPTE_SERVICE"]
        self.projet = conf["PROJET"]
        self.admin = conf["ADMIN"]
        self.jetons = {}
        self.jeton_gcloud = subprocess.run(
            ["gcloud", "auth", "print-access-token"], capture_output=True, text=True, check=True
        ).stdout.strip()

    def jeton(self, email, scope):
        cle = (email, scope)
        if cle in self.jetons:
            return self.jetons[cle]
        maintenant = int(time.time())
        contenu = {
            "iss": self.sa, "sub": email, "scope": scope,
            "aud": "https://oauth2.googleapis.com/token",
            "iat": maintenant, "exp": maintenant + 3600,
        }
        url = "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/%s:signJwt" % self.sa
        for essai in range(6):  # les droits tout juste donnés mettent parfois une minute à s'appliquer
            code, rep = http("POST", url, self.jeton_gcloud, {"payload": json.dumps(contenu)},
                             entetes={"x-goog-user-project": self.projet})
            if code == 200:
                break
            if code == 403 and essai < 5:
                time.sleep(15)
                continue
            raise RuntimeError("signature refusée (%s) : %s" % (code, rep))
        code, rep2 = http("POST", "https://oauth2.googleapis.com/token", formulaire={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": rep["signedJwt"],
        })
        if code != 200:
            if "unauthorized_client" in json.dumps(rep2):
                raise RuntimeError(
                    "la délégation n'est pas (encore) active. Vérifiez l'étape admin.google.com "
                    "(ID client + 2 autorisations), puis attendez 1 à 5 minutes.")
            raise RuntimeError("accès refusé pour %s : %s" % (email, rep2))
        self.jetons[cle] = rep2["access_token"]
        return self.jetons[cle]

    def utilisateurs(self):
        jeton = self.jeton(self.admin, SCOPE_ANNUAIRE)
        tous, page = [], None
        while True:
            params = {"customer": "my_customer", "maxResults": 200, "orderBy": "email"}
            if page:
                params["pageToken"] = page
            code, rep = http("GET", "https://admin.googleapis.com/admin/directory/v1/users?"
                             + urllib.parse.urlencode(params), jeton)
            if code != 200:
                raise RuntimeError("annuaire illisible (%s) : %s" % (code, rep))
            tous += rep.get("users", [])
            page = rep.get("nextPageToken")
            if not page:
                return tous

    def utilisateur(self, email):
        jeton = self.jeton(self.admin, SCOPE_ANNUAIRE)
        code, rep = http("GET", "https://admin.googleapis.com/admin/directory/v1/users/"
                         + urllib.parse.quote(email), jeton)
        if code != 200:
            raise RuntimeError("%s introuvable dans l'annuaire (%s)" % (email, code))
        return rep

    def _url_sendas(self, email):
        e = urllib.parse.quote(email)
        return "https://gmail.googleapis.com/gmail/v1/users/%s/settings/sendAs/%s" % (e, e)

    def signature_actuelle(self, email):
        code, rep = http("GET", self._url_sendas(email), self.jeton(email, SCOPE_GMAIL))
        if code != 200:
            raise RuntimeError("signature de %s illisible (%s) : %s" % (email, code, rep))
        return rep.get("signature", "")

    def installer(self, email, signature_html):
        code, rep = http("PATCH", self._url_sendas(email), self.jeton(email, SCOPE_GMAIL),
                         {"signature": signature_html})
        if code != 200:
            raise RuntimeError("Gmail a répondu %s : %s" % (code, rep.get("error", rep)))


# ---------- Logo ----------

def url_logo(g):
    if URL_LOGO != "auto":
        return URL_LOGO
    memo = os.path.join(DOSSIER, "logo_url")
    if os.path.exists(memo):
        return open(memo, encoding="utf-8").read().strip()
    actuelle = g.signature_actuelle(COMPTE_TEST)
    trouve = re.search(r'<img[^>]+src="([^"]+)"', actuelle)
    if not trouve:
        sortir("Pas de logo trouvé dans la signature actuelle de %s. Collez l'adresse d'une image "
               "dans URL_LOGO (cloudshell edit signatures.py)." % COMPTE_TEST)
    url = html.unescape(trouve.group(1))
    os.makedirs(DOSSIER, exist_ok=True)
    with open(memo, "w", encoding="utf-8") as f:
        f.write(url)
    return url


def verifier_logo(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as rep:
            type_ = rep.headers.get("Content-Type", "")
            return rep.status == 200 and type_.startswith("image/"), type_
    except Exception as e:  # noqa: BLE001
        return False, str(e)


# ---------- Construction de la signature ----------

def simplifier(texte):
    t = unicodedata.normalize("NFD", texte or "")
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower().strip()


def infos_personne(user):
    email = user["primaryEmail"].lower()
    prenom = simplifier((user.get("name") or {}).get("givenName", ""))
    fiche = {}
    for cle, val in EQUIPE.items():
        if cle.lower() == email or ("@" not in cle and simplifier(cle) == prenom):
            fiche = val
            break
    orgs = user.get("organizations") or []
    org = next((o for o in orgs if o.get("primary")), orgs[0] if orgs else {})
    tels = user.get("phones") or []
    tel = next((p for p in tels if p.get("type") == "work"), None) \
        or next((p for p in tels if p.get("type") == "mobile"), None) \
        or (tels[0] if tels else {})
    return {
        "compte": user["primaryEmail"],
        "email": fiche.get("email") or user["primaryEmail"],
        "nom": fiche.get("nom") or (user.get("name") or {}).get("fullName") or user["primaryEmail"],
        # poste "" dans EQUIPE = pas de ligne poste du tout
        "poste": fiche["poste"] if "poste" in fiche else (org.get("title") or POSTE_PAR_DEFAUT),
        "telephone": fiche.get("telephone") or tel.get("value") or TELEPHONE_PAR_DEFAUT,
        "mobile": fiche.get("mobile") or MOBILES.get(user["primaryEmail"].lower(), ""),
    }


def e(texte):
    return html.escape(str(texte), quote=True)


def construire(p, logo, simple=False):
    lien = "color:%s;font-weight:bold;text-decoration:none;" % ORANGE
    reseaux = ""
    if INSTAGRAM:
        reseaux += '&nbsp;·&nbsp;<a href="%s" target="_blank" style="%s">Instagram</a>' % (e(INSTAGRAM), lien)
    if FACEBOOK:
        reseaux += '&nbsp;·&nbsp;<a href="%s" target="_blank" style="%s">Facebook</a>' % (e(FACEBOOK), lien)
    adresse = e(ADRESSE) + "&nbsp;·&nbsp;" if ADRESSE else ""
    tel_lien = re.sub(r"[^\d+]", "", p["telephone"])
    ligne_poste = ('<div style="font-size:13px;font-weight:bold;color:%s;padding-bottom:6px;">%s</div>'
                   % (ORANGE, e(p["poste"]))) if p["poste"] else '<div style="padding-bottom:6px;"></div>'
    mobile = ""
    if p.get("mobile"):
        mobile = ('&nbsp;&nbsp;<span style="color:%s;font-weight:bold;">m.</span>&nbsp;<a href="tel:%s" '
                  'style="color:%s;text-decoration:none;">%s</a>'
                  % (ORANGE, e(re.sub(r"[^\d+]", "", p["mobile"])), MARRON, e(p["mobile"])))
    police = "font-family:Arial,Helvetica,sans-serif;"

    message = ""
    if not simple and (MESSAGE or MESSAGE_PS):
        texte = e(MESSAGE).replace("\n", "<br>")
        if MESSAGE_PS:
            texte += ("<br>" if MESSAGE else "") + '<span style="font-style:italic;">%s</span>' % e(MESSAGE_PS)
        message = (
            '<tr><td style="padding-top:12px;"><div style="background:%s;border-left:3px solid %s;'
            'padding:8px 12px;%sfont-size:13px;line-height:1.5;color:%s;">%s</div></td></tr>'
            % (FOND_MESSAGE, ORANGE, police, MARRON, texte))
    banniere = ""
    if not simple and BANNIERE and BANNIERE.get("texte"):
        banniere = (
            '<tr><td style="padding-top:12px;"><a href="%s" target="_blank" style="display:inline-block;'
            'background:%s;color:#ffffff;%sfont-size:12px;font-weight:bold;text-decoration:none;'
            'padding:7px 16px;border-radius:4px;">%s</a></td></tr>'
            % (e(BANNIERE["lien"]), ORANGE, police, e(BANNIERE["texte"])))

    s = f"""
<table cellpadding="0" cellspacing="0" border="0" style="{police}color:{MARRON};font-size:13px;line-height:1.4;">
<tr><td>
<table cellpadding="0" cellspacing="0" border="0" style="{police}color:{MARRON};font-size:13px;line-height:1.4;">
<tr>
<td valign="top" style="padding:4px 14px 0 0;">
<a href="https://www.hellodito.com" target="_blank" style="text-decoration:none;">
<img src="{e(logo)}" width="{LOGO_LARGEUR}" height="{LOGO_HAUTEUR}" alt="DITO print, design &amp; more"
 style="display:block;border:0;width:{LOGO_LARGEUR}px;height:{LOGO_HAUTEUR}px;"></a>
</td>
<td valign="top" style="border-left:2px solid {ORANGE};padding:0 0 0 14px;">
<div style="font-size:17px;font-weight:bold;color:{MARRON};">{e(p['nom'])}</div>
{ligne_poste}
<div style="font-size:12px;color:{MARRON_CLAIR};">
<span style="color:{ORANGE};font-weight:bold;">t.</span>&nbsp;<a href="tel:{e(tel_lien)}" style="color:{MARRON};text-decoration:none;">{e(p['telephone'])}</a>
{mobile}
&nbsp;&nbsp;<span style="color:{ORANGE};font-weight:bold;">@</span>&nbsp;<a href="mailto:{e(p['email'])}" style="color:{MARRON};text-decoration:none;">{e(p['email'])}</a>
</div>
<div style="font-size:12px;color:{MARRON_CLAIR};">
{adresse}<a href="https://www.hellodito.com" target="_blank" style="{lien}">hellodito.com</a>{reseaux}
</div>
</td>
</tr>
</table>
</td></tr>
{message}
{banniere}
</table>"""
    s = re.sub(r"\s*\n\s*", " ", s).strip()
    if len(s) > 10000:
        raise RuntimeError("signature trop longue (%d caractères, max 10 000)" % len(s))
    return s


# ---------- Commandes ----------

def equipe_active(g):
    exclus = {x.lower() for x in list(COMPTES_EXCLUS) + list(BOITES_COMMUNES)}
    return [u for u in g.utilisateurs()
            if not u.get("suspended") and not u.get("archived") and u["primaryEmail"].lower() not in exclus]


def cmd_liste(g):
    logo = url_logo(g)
    ok, info = verifier_logo(logo)
    print("Logo : %s\n       %s\n" % (logo, "✅ image en ligne" if ok else "⚠️  injoignable : " + info))
    print("%-32s %-26s %-28s %s" % ("ADRESSE", "NOM", "POSTE", "TÉLÉPHONE"))
    for u in equipe_active(g):
        p = infos_personne(u)
        print("%-32s %-26s %-28s %s" % (p["compte"], p["nom"][:26], p["poste"][:28], p["telephone"]))
    print("\nÀ corriger ? cloudshell edit signatures.py (bloc EQUIPE), puis relancez cette commande.")


def cmd_apercu(g):
    p = infos_personne(g.utilisateur(COMPTE_TEST))
    with open("apercu.html", "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset=utf-8><body style='padding:24px'>" + construire(p, url_logo(g)))
    print("apercu.html écrit (signature de %s)." % COMPTE_TEST)


def cmd_test(g, email, simple=False):
    p = infos_personne(g.utilisateur(email))
    g.installer(p["compte"], construire(p, url_logo(g), simple))
    print("✅ Signature installée sur %s. Dans Gmail : Nouveau message pour la voir "
          "(rechargez la page si besoin)." % p["compte"])


def cmd_tous(g):
    logo = url_logo(g)
    ok, erreurs = [], []
    for u in equipe_active(g):
        p = infos_personne(u)
        try:
            g.installer(p["compte"], construire(p, logo))
            ok.append(p["compte"])
            print("  ✅ " + p["compte"])
        except Exception as ex:  # noqa: BLE001
            erreurs.append(p["compte"])
            print("  ❌ %s : %s" % (p["compte"], ex))
    print("\n%d signature(s) installée(s), %d erreur(s)." % (len(ok), len(erreurs)))
    if erreurs:
        print("Une erreur « Mail service not enabled » = compte sans Gmail : ajoutez-le à COMPTES_EXCLUS.")


def cmd_simple(g, adresses):
    """Installe la version simple sur les adresses données (même les boîtes communes)."""
    if not adresses:
        sortir("Exemple : python3 signatures.py simple david@hellodito.com natacha@hellodito.com")
    logo = url_logo(g)
    erreurs = 0
    for email in adresses:
        try:
            p = infos_personne(g.utilisateur(email))
            g.installer(p["compte"], construire(p, logo, simple=True))
            print("  ✅ %s (%s, %s, %s)" % (p["compte"], p["nom"], p["poste"], p["telephone"]))
        except Exception as ex:  # noqa: BLE001
            erreurs += 1
            print("  ❌ %s : %s" % (email, ex))
    print("\n%d installée(s), %d erreur(s)." % (len(adresses) - erreurs, erreurs))


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("liste", "apercu", "test", "test-simple", "simple", "tous"):
        print(__doc__)
        return
    g = Google(lire_reglages_installation())
    try:
        if args[0] == "liste":
            cmd_liste(g)
        elif args[0] == "apercu":
            cmd_apercu(g)
        elif args[0] == "test":
            cmd_test(g, args[1] if len(args) > 1 else COMPTE_TEST)
        elif args[0] == "simple":
            cmd_simple(g, args[1:])
        elif args[0] == "test-simple":
            cmd_test(g, args[1] if len(args) > 1 else COMPTE_TEST, simple=True)
        else:
            cmd_tous(g)
    except RuntimeError as ex:
        sortir(str(ex))


if __name__ == "__main__":
    main()
