#!/bin/bash
# Installe la signature Dito dans l'app Mail du Mac.
# Usage (dans le Terminal du Mac) :
#   curl -fsSL https://raw.githubusercontent.com/Zeyrin/dito/claude/project-thread-5wsv76/signatures/mac-mail.sh | bash -s avd@hellodito.com
#   ... | bash -s avd@hellodito.com simple     (version sans message ni bouton)
#
# Avant : dans Mail > Réglages > Signatures, créer une signature nommée "Dito" contenant juste "x",
# décocher "Toujours utiliser ma police par défaut", puis quitter Mail.
set -eu

EMAIL="${1:-}"
VARIANTE="${2:-}"   # "simple" = sans message ni bouton
SOURCE="${SOURCE:-https://raw.githubusercontent.com/Zeyrin/dito/claude/project-thread-5wsv76/signatures}"
if [ -z "$EMAIL" ]; then
  echo "❌ Indiquez l'adresse : ... | bash -s prenom@hellodito.com"; exit 1
fi

# 1. Récupère la signature
TMP="$(mktemp)"
NOMFICHIER="$EMAIL"
[ -n "$VARIANTE" ] && NOMFICHIER="$EMAIL-$VARIANTE"
if ! curl -fsSL "$SOURCE/mac/$NOMFICHIER.html" -o "$TMP"; then
  echo "❌ Pas de signature prête pour $NOMFICHIER. Demandez-la à donkey."; exit 1
fi

# 2. Ferme Mail (sinon il réécrit le fichier)
osascript -e 'tell application "Mail" to quit' >/dev/null 2>&1 || true
sleep 2

# 3. Trouve la signature créée le plus récemment (Mail local ou synchronisé par iCloud)
FICHIER="$(ls -t "$HOME"/Library/Mail/V*/MailData/Signatures/*.mailsignature \
  "$HOME"/Library/Mobile\ Documents/com~apple~mail/Data/V*/Signatures/*.mailsignature 2>/dev/null | head -n 1 || true)"
if [ -z "$FICHIER" ]; then
  if ! ls "$HOME/Library/Mail" >/dev/null 2>&1; then
    echo "❌ Le Terminal n'a pas accès aux fichiers de Mail."
    echo "   Réglages Système > Confidentialité et sécurité > Accès complet au disque > activer Terminal,"
    echo "   puis quitter et rouvrir le Terminal, et relancer la commande."
  else
    echo "❌ Aucune signature trouvée. Créez d'abord une signature \"Dito\" dans Mail > Réglages > Signatures."
  fi
  exit 1
fi
echo "▶ Signature remplacée : $FICHIER"

# 4. Sauvegarde, puis remplace le contenu en gardant l'en-tête de Mail
cp "$FICHIER" "$HOME/Desktop/signature-mail-sauvegarde-$(date +%Y%m%d-%H%M%S).mailsignature"
chflags nouchg "$FICHIER" 2>/dev/null || true
{
  sed -n '1,/^$/p' "$FICHIER" | sed -e 's/charset=[A-Za-z0-9-]*/charset=us-ascii/' -e 's/^Content-Transfer-Encoding:.*/Content-Transfer-Encoding: 7bit/'
  printf '<body style="word-wrap: break-word; -webkit-nbsp-mode: space; line-break: after-white-space;">'
  cat "$TMP"
  printf '</body>\n'
} > "$TMP.new"
mv "$TMP.new" "$FICHIER"
# Verrouille le fichier : sinon Mail le remet à "x" au redémarrage
chflags uchg "$FICHIER"
rm -f "$TMP"

open -a Mail
echo "✅ C'est fait. Dans Mail : Nouveau message, puis choisir la signature que vous venez de créer."
echo "   (L'aperçu dans Réglages > Signatures peut rester vide ou bizarre : c'est normal, le mail est bon.)"
echo "   Sauvegarde de l'ancienne version sur le Bureau."
