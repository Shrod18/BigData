"""Outils Robot Framework pour la conception agentique d'un PPTX.

Boucle : OpenCode écrit build_deck.py -> deck.pptx ; LibreOffice en fait des
captures ; OpenCode regarde les captures et corrige ; on recommence.
"""
import hashlib
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image
from pptx import Presentation


def preparer_travail(brief, travail, sorties, ressources=None):
    """Crée un dossier de travail propre pour l'agent.

    Le brief et le dossier `.opencode` (skills) y sont copiés : le dossier de
    travail devient ainsi lui-même la racine du projet pour OpenCode, et l'agent
    n'écrit plus à côté (ex. dans le dossier parent).
    """
    travail, sorties = Path(travail), Path(sorties)
    if not Path(brief).is_file():
        raise FileNotFoundError(f"Brief introuvable : {brief}")
    shutil.rmtree(travail, ignore_errors=True)
    shutil.rmtree(sorties, ignore_errors=True)
    travail.mkdir(parents=True)
    sorties.mkdir(parents=True)
    shutil.copy(brief, travail / "brief.md")
    if ressources and Path(ressources).is_dir():
        shutil.copytree(ressources, travail / ".opencode")


def lancer_agent(prompt, travail, etiquette, sorties, fichiers=None,
                 opencode="opencode", flags="--auto", modele="", delai=900):
    """Lance `opencode run` dans le dossier de travail et garde sa trace."""
    # Le message vient en premier : --file accepte plusieurs valeurs et
    # avalerait sinon le texte du message.
    commande = [opencode, "run", prompt, *shlex.split(flags)]
    if modele:
        commande += ["--model", modele]
    for f in fichiers or []:
        commande += ["--file", str(f)]
    try:
        r = subprocess.run(commande, cwd=travail, capture_output=True, text=True,
                           timeout=float(delai))
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Agent '{etiquette}' : délai de {delai} s dépassé")
    trace = Path(sorties) / f"agent_{etiquette}.log"
    trace.write_text(f"$ {' '.join(commande[:3])} ...\n\n{r.stdout}\n{r.stderr}")
    if r.returncode != 0:
        raise RuntimeError(f"Agent '{etiquette}' en erreur ({r.returncode}) : "
                           f"{(r.stderr or r.stdout)[-400:]} (trace : {trace})")
    return trace.as_posix()


def verifier_pptx(chemin, trace=None):
    """Ouvre le PPTX ; retourne son nombre de diapositives.

    Si le fichier manque, l'erreur montre le contenu du dossier de travail et la
    fin de la réponse de l'agent (trace), pour comprendre sans chercher.
    """
    chemin = Path(chemin)
    if not chemin.is_file():
        contenu = sorted(p.name for p in chemin.parent.iterdir()) if chemin.parent.is_dir() else []
        fin = ""
        if trace and Path(trace).is_file():
            fin = "\n--- fin de la réponse de l'agent ---\n" + Path(trace).read_text()[-1500:]
        raise AssertionError(
            f"{chemin.name} n'a pas été créé par l'agent. "
            f"Contenu du dossier de travail : {contenu}{fin}")
    n = len(Presentation(str(chemin)).slides)
    if n == 0:
        raise AssertionError("Le PPTX ne contient aucune diapositive")
    return n


def empreinte(chemin):
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()[:12]


def controler_pptx(chemin, taille_min_pt=14):
    """Contrôles automatiques complétant le regard de l'agent."""
    prs = Presentation(str(chemin))
    largeur, hauteur = prs.slide_width, prs.slide_height
    problemes = []
    for n, slide in enumerate(prs.slides, 1):
        for forme in slide.shapes:
            nom = forme.name
            if None not in (forme.left, forme.top, forme.width, forme.height) and (
                forme.left < 0 or forme.top < 0
                or forme.left + forme.width > largeur
                or forme.top + forme.height > hauteur
            ):
                problemes.append(f"diapositive {n} : « {nom} » dépasse du cadre")
            if not forme.has_text_frame:
                continue
            if forme.is_placeholder and not forme.text_frame.text.strip():
                problemes.append(f"diapositive {n} : zone de texte vide « {nom} »")
            for par in forme.text_frame.paragraphs:
                for run in par.runs:
                    if run.font.size and run.font.size.pt < taille_min_pt:
                        problemes.append(
                            f"diapositive {n} : texte de {run.font.size.pt:g} pt "
                            f"dans « {nom} » (minimum {taille_min_pt} pt)")
                        break
    return sorted(set(problemes))


def _numero(chemin):
    return int(re.search(r"(\d+)\.png$", chemin.name).group(1))


def rendre_pptx(pptx, sortie, largeur=1280):
    """PPTX -> PDF (LibreOffice) -> une image PNG par diapositive."""
    pptx, sortie = Path(pptx), Path(sortie)
    shutil.rmtree(sortie, ignore_errors=True)
    sortie.mkdir(parents=True)
    profil = Path(tempfile.gettempdir()) / "lo_profil_rpa"
    subprocess.run(
        ["soffice", f"-env:UserInstallation=file://{profil}", "--headless",
         "--convert-to", "pdf", "--outdir", str(sortie), str(pptx)],
        check=True, capture_output=True, timeout=240)
    pdf = sortie / f"{pptx.stem}.pdf"
    subprocess.run(
        ["pdftoppm", "-png", "-scale-to-x", str(largeur), "-scale-to-y", "-1",
         str(pdf), str(sortie / "slide")],
        check=True, capture_output=True, timeout=120)
    images = sorted(sortie.glob("slide-*.png"), key=_numero)
    if not images:
        raise RuntimeError("LibreOffice n'a produit aucune image")
    return [str(i) for i in images]


def planche_contact(images, sortie, colonnes=3, largeur_vignette=520):
    """Assemble toutes les diapositives en une seule image d'aperçu."""
    vignettes = []
    for chemin in images:
        im = Image.open(chemin).convert("RGB")
        im.thumbnail((largeur_vignette, 10_000))
        vignettes.append(im)
    h = max(v.height for v in vignettes)
    lignes = (len(vignettes) + colonnes - 1) // colonnes
    marge = 12
    planche = Image.new(
        "RGB", (colonnes * (largeur_vignette + marge) + marge, lignes * (h + marge) + marge),
        (225, 225, 225))
    for i, v in enumerate(vignettes):
        planche.paste(v, (marge + (i % colonnes) * (largeur_vignette + marge),
                          marge + (i // colonnes) * (h + marge)))
    planche.save(sortie)
    return str(sortie)
