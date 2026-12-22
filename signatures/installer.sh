#!/usr/bin/env bash
# Installation des signatures mail Hello Dito, à lancer dans Google Cloud Shell
# avec le compte super administrateur. Peut être relancé sans risque.
set -euo pipefail

SOURCE="${SOURCE:-https://raw.githubusercontent.com/Zeyrin/dito/claude/project-thread-5wsv76/signatures}"
DOSSIER_CODE="$HOME/signatures-dito"
DOSSIER_CONF="$HOME/.signatures-dito"
mkdir -p "$DOSSIER_CODE" "$DOSSIER_CONF"

echo "▶ Téléchargement du script"
curl -fsSL "$SOURCE/signatures.py" -o "$DOSSIER_CODE/signatures.py"

ADMIN="$(gcloud config get-value account 2>/dev/null)"
if [[ -z "$ADMIN" ]]; then
  echo "❌ Cloud Shell n'est connecté à aucun compte. Rechargez la page et réessayez."; exit 1
fi
echo "▶ Compte admin : $ADMIN"

# Projet Google Cloud dédié (réutilisé si on relance le script)
if [[ -f "$DOSSIER_CONF/config.env" ]]; then
  PROJET="$(grep '^PROJET=' "$DOSSIER_CONF/config.env" | cut -d= -f2)"
else
  PROJET="signatures-dito-$(date +%s | tail -c 7)"
  echo "▶ Création du projet $PROJET"
  gcloud projects create "$PROJET" --name="Signatures Dito" --quiet
fi
gcloud config set project "$PROJET" --quiet >/dev/null

echo "▶ Activation des API Gmail, Annuaire et IAM (1 à 2 minutes)"
gcloud services enable gmail.googleapis.com admin.googleapis.com iamcredentials.googleapis.com --quiet

SA="signatures@$PROJET.iam.gserviceaccount.com"
if ! gcloud iam service-accounts describe "$SA" >/dev/null 2>&1; then
  echo "▶ Création du compte de service"
  gcloud iam service-accounts create signatures --display-name="Signatures mail Dito" --quiet
  sleep 5
fi

echo "▶ Autorisation de $ADMIN à utiliser ce compte de service (aucune clé n'est créée)"
gcloud iam service-accounts add-iam-policy-binding "$SA" \
  --member="user:$ADMIN" --role="roles/iam.serviceAccountTokenCreator" --quiet >/dev/null

CLIENT_ID="$(gcloud iam service-accounts describe "$SA" --format='value(uniqueId)')"

cat > "$DOSSIER_CONF/config.env" <<EOF
PROJET=$PROJET
COMPTE_SERVICE=$SA
ADMIN=$ADMIN
CLIENT_ID=$CLIENT_ID
EOF

cat <<EOF

✅ Partie Google Cloud terminée.

══════════ DERNIÈRE ÉTAPE (dans un autre onglet) ══════════
1. Ouvrez : https://admin.google.com/ac/owl/domainwidedelegation
2. Cliquez « Ajouter »
3. ID client :
   $CLIENT_ID
4. Champs d'application OAuth (copiez la ligne entière) :
   https://www.googleapis.com/auth/gmail.settings.basic,https://www.googleapis.com/auth/admin.directory.user.readonly
5. « Autoriser »
═══════════════════════════════════════════════════════════

Ensuite, ici :
   cd ~/signatures-dito
   python3 signatures.py liste
EOF
