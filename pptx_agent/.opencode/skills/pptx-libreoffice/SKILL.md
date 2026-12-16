---
name: pptx-libreoffice
description: Concevoir et améliorer visuellement une présentation PPTX avec python-pptx, en la vérifiant par des captures LibreOffice.
---

# Conception de PPTX vérifiée par LibreOffice

## Méthode
1. Lire `brief.md` (contenu, public, contraintes).
2. Écrire `build_deck.py` avec **python-pptx** ; il génère `deck.pptx` dans le dossier courant. Toute correction passe par ce script, jamais par une édition de `deck.pptx`.
3. Exécuter `python build_deck.py`.
4. (Optionnel) Se contrôler soi-même : `bash .opencode/skills/pptx-libreoffice/rendre.sh` produit `captures/agent/slide-N.png`, à regarder avec l'outil de lecture d'images.

## Structure du script
- Constantes en tête : couleurs, polices, tailles (`COULEUR_FOND`, `TAILLE_TITRE`, `TAILLE_CORPS`...) pour pouvoir corriger sans tout réécrire.
- Format 16:9 : `prs.slide_width = Inches(13.333)`, `prs.slide_height = Inches(7.5)`.
- Une fonction par type de diapositive, utilisant la mise en page vierge (`prs.slide_layouts[6]`) avec zones de texte placées explicitement.

## Règles visuelles
- Une idée principale par diapositive ; 6 puces maximum, 12 mots par puce.
- Titre 32 à 40 pt, corps 18 à 24 pt, jamais moins de 14 pt.
- Marges d'au moins 0,5 po ; rien ne dépasse du cadre.
- Contraste fort entre texte et fond ; 3 couleurs maximum.
- Alignements cohérents d'une diapositive à l'autre (même position des titres).
- Schémas dessinés avec des formes (rectangles, flèches) plutôt que du texte brut ; le texte reste dans ses formes.

## Rendu LibreOffice
- Polices sûres : `Liberation Sans` (équivalent Arial), `Carlito` (équivalent Calibri), `DejaVu Sans`. Une police absente est remplacée et change les largeurs de texte.
- Le texte ne se réduit pas tout seul : estimer sa longueur et agrandir la zone ou raccourcir le texte.
- Une capture montre le rendu réel : en cas de doute entre le script et l'image, l'image a raison.
