#!/bin/bash
# Met à jour signatures.py dans Cloud Shell SANS perdre les réglages modifiés sur place.
# Usage : curl -fsSL https://raw.githubusercontent.com/Zeyrin/dito/claude/project-thread-5wsv76/signatures/maj.sh | bash
set -eu
SOURCE="${SOURCE:-https://raw.githubusercontent.com/Zeyrin/dito/claude/project-thread-5wsv76/signatures}"
cd "$HOME/signatures-dito"

STAMP="$(date +%Y%m%d-%H%M%S)"
cp signatures.py "sauvegarde-signatures-$STAMP.py"
echo "▶ Sauvegarde : sauvegarde-signatures-$STAMP.py"

# Première mise à jour : on recopie vos réglages actuels (équipe, exclusions, liens...) dans reglages.py.
# Le message et le bouton ne sont pas recopiés : ce sont eux qui changent.
if [ ! -f reglages.py ]; then
  python3 - "sauvegarde-signatures-$STAMP.py" <<'EOF'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("ancien", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
noms = ["COMPTE_TEST", "URL_LOGO", "LOGO_LARGEUR", "LOGO_HAUTEUR", "ADRESSE", "INSTAGRAM", "FACEBOOK",
        "TELEPHONE_PAR_DEFAUT", "POSTE_PAR_DEFAUT", "COMPTES_EXCLUS", "EQUIPE"]
with open("reglages.py", "w", encoding="utf-8") as f:
    f.write("# Vos réglages. Ils passent avant ceux de signatures.py et ne sont jamais écrasés.\n")
    f.write("# Pour changer le message, ajoutez par exemple : MESSAGE = \"...\" et MESSAGE_PS = \"...\"\n\n")
    for n in noms:
        if hasattr(m, n):
            f.write("%s = %r\n\n" % (n, getattr(m, n)))
print("▶ Vos réglages sont dans reglages.py")
EOF
fi

curl -fsSL "$SOURCE/signatures.py" -o signatures.py.nouveau
python3 -m py_compile signatures.py.nouveau
mv signatures.py.nouveau signatures.py
echo "✅ signatures.py à jour. Pour tester : python3 signatures.py test"
