# Signatures Dito : le déroulé de l'appel (15 à 20 minutes)

Anne-Valérie partage son écran, connectée avec son compte **super administrateur** Google (avd@hellodito.com).
Tout est déjà réglé : le logo, le message des fêtes, la suppression de l'adresse et des horaires, et l'équipe.

## 1. Ouvrir Cloud Shell (1 min)

Ouvrir <https://shell.cloud.google.com> avec son compte.
La première fois, il faut accepter les conditions et cliquer sur « Continuer ». Un terminal noir s'ouvre en bas.

## 2. Coller UNE ligne (3 min)

```
curl -fsSL https://raw.githubusercontent.com/Zeyrin/dito/claude/project-thread-5wsv76/signatures/installer.sh | bash
```

Si une fenêtre « Autoriser Cloud Shell » apparaît, cliquer **Autoriser**.
À la fin, le script affiche un **ID client** (un long nombre) et une ligne d'autorisations.

## 3. Autoriser le robot dans la console admin (2 min)

Dans un autre onglet : <https://admin.google.com/ac/owl/domainwidedelegation>

**Ajouter**, puis :
- **ID client** : le nombre affiché par le script.
- **Champs d'application OAuth** : la ligne affichée par le script, qui commence par `https://www.googleapis.com/auth/gmail...`
- **Autoriser**

Google peut mettre 1 à 5 minutes à l'appliquer. Si l'étape 4 renvoie « délégation pas encore active », attendre une minute et relancer.

## 4. Vérifier l'équipe (5 min)

Retour dans Cloud Shell :

```
cd ~/signatures-dito
python3 signatures.py liste
```

Le terminal affiche chaque adresse avec le nom, le poste et le téléphone qui seront utilisés, et dit si le logo est bien en ligne.

Pour corriger quelque chose :

```
cloudshell edit signatures.py
```

L'éditeur s'ouvre. Dans le bloc `EQUIPE`, ajouter ou corriger une personne. La clé peut être l'adresse mail ou le prénom :

```
"jenny@hellodito.com": {"poste": "Boutique", "telephone": "+377 93 10 11 68"},
```

Les boîtes partagées (info@, compta@...) vont dans `COMPTES_EXCLUS`. On enregistre (Ctrl+S) et on relance `liste`.

## 5. Tester sur Anne-Valérie (1 min)

```
python3 signatures.py test
```

Elle ouvre Gmail, puis Nouveau message : sa nouvelle signature apparaît. Si besoin, recharger la page.

## 6. Tout le monde (1 min)

```
python3 signatures.py tous
```

C'est fini. Chaque compte affiche ✅ ou une erreur expliquée.

---

## Après l'appel

**Le 4 janvier, enlever le message des fêtes :** ouvrir Cloud Shell, puis

```
cd ~/signatures-dito && cloudshell edit signatures.py
```

Mettre `MESSAGE = ""`, enregistrer, puis lancer `python3 signatures.py tous`.

On fait pareil pour changer le bouton (`BANNIERE`), remettre une adresse après le déménagement (`ADRESSE`) ou ajouter Facebook (`FACEBOOK`).

**Un nouvel arrivant :** on relance `python3 signatures.py tous`.

## Bon à savoir

- **Aucune clé secrète n'est créée.** Le robot ne peut que lire l'annuaire et modifier les réglages Gmail, pas lire les mails. Pour tout couper, il suffit de supprimer la ligne dans admin.google.com (étape 3).
- **Si un salarié modifie sa signature à la main**, elle sera remplacée au prochain `tous`.
- **Appli Gmail sur téléphone** : elle a sa propre « signature mobile ». Il faut la désactiver dans l'appli pour que la signature centrale soit utilisée.
- **Outlook ou Apple Mail** : ils gardent leur propre signature, le script ne les touche pas.
- **Si le projet ne se crée pas** (« permission denied » sur `projects create`) : le compte n'a pas le droit de créer des projets Google Cloud. Dans <https://console.cloud.google.com/iam-admin/iam>, au niveau de l'organisation, donnez-lui le rôle « Créateur de projets », puis relancez la ligne de l'étape 2.
