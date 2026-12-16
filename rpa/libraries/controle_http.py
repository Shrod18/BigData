"""Contrôle HTTP direct (sans navigateur) : disponibilité et temps de réponse."""
import time
import urllib.error
import urllib.request


def controle_http(url, delai=10):
    """Retourne (code HTTP, temps en ms). Code 0 si le service ne répond pas."""
    debut = time.monotonic()
    requete = urllib.request.Request(url, headers={"User-Agent": "robot-rpa"})
    try:
        with urllib.request.urlopen(requete, timeout=float(delai)) as reponse:
            code = reponse.status
    except urllib.error.HTTPError as erreur:
        code = erreur.code  # le serveur a répondu (401, 403, 500...)
    except Exception:
        code = 0
    return code, int((time.monotonic() - debut) * 1000)


def memoire_disponible_mo():
    """Mémoire disponible (Mo) lue dans /proc/meminfo ; -1 si illisible."""
    try:
        with open("/proc/meminfo") as f:
            for ligne in f:
                if ligne.startswith("MemAvailable:"):
                    return int(ligne.split()[1]) // 1024
    except OSError:
        pass
    return -1
