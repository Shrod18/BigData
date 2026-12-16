"""Déploie les modèles BPMN de operaton/processus/ dans Operaton.

--si-absent : ne déploie que les processus inconnus du moteur, pour ne pas
remplacer une version plus récente déployée depuis Camunda Modeler.
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from client import URL, session

BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"


def main():
    s = session()
    for fichier in sorted((Path(__file__).parent / "processus").glob("*.bpmn")):
        cle = ET.parse(fichier).getroot().find(f"{BPMN}process").get("id")
        if "--si-absent" in sys.argv:
            connu = s.get(f"{URL}/process-definition/key/{cle}", timeout=10)
            if connu.ok:
                print(f"{cle} : déjà déployé (version {connu.json()['version']}).")
                continue
        rep = s.post(
            f"{URL}/deployment/create",
            data={
                "deployment-name": fichier.stem,
                "deployment-source": "bigdata",
                "enable-duplicate-filtering": "true",
            },
            files={fichier.name: fichier.read_bytes()},
            timeout=30,
        )
        if not rep.ok:
            sys.exit(f"{fichier.name} refusé : {rep.text}")
        nouveau = rep.json().get("deployedProcessDefinitions")
        print(f"{cle} : {'déployé' if nouveau else 'inchangé'}.")


if __name__ == "__main__":
    main()
