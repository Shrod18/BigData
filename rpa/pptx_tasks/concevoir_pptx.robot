*** Settings ***
Documentation     Conception agentique d'un PPTX à partir d'un brief texte :
...               OpenCode génère -> LibreOffice capture -> OpenCode regarde et corrige (x3).
Library           OperatingSystem
Library           ../libraries/agent_pptx.py

*** Variables ***
${BRIEF}          ${CURDIR}${/}..${/}..${/}pptx_agent${/}brief.md
${ITERATIONS}     3
${OPENCODE}       opencode
${MODELE}         ${EMPTY}
${FLAGS}          --auto
${DELAI_AGENT}    900

*** Tasks ***
Concevoir une presentation
    ${racine}=    Normalize Path    ${CURDIR}${/}..${/}..
    ${travail}=    Set Variable    ${racine}${/}pptx_agent${/}work
    ${sorties}=    Set Variable    ${racine}${/}logs${/}rpa${/}pptx
    ${pptx}=    Set Variable    ${travail}${/}deck.pptx
    ${nombre}=    Convert To Integer    ${ITERATIONS}
    Preparer Travail    ${BRIEF}    ${travail}    ${sorties}    ressources=${racine}${/}pptx_agent${/}.opencode

    # 1. Création initiale à partir du brief
    ${prompt}=    Evaluate    $PROMPT_CREATION.format(travail=$travail)
    ${trace}=    Lancer Agent    ${prompt}    ${travail}    creation    ${sorties}
    ...    opencode=${OPENCODE}    flags=${FLAGS}    modele=${MODELE}    delai=${DELAI_AGENT}
    ${diapos}=    Verifier Pptx    ${pptx}    ${trace}
    Log To Console    Création : ${diapos} diapositives

    # 2. Boucle : capture -> analyse visuelle -> correction
    FOR    ${i}    IN RANGE    1    ${{ $nombre + 1 }}
        ${images}=    Rendre Pptx    ${pptx}    ${travail}${/}captures${/}iteration_${i}
        Planche Contact    ${images}    ${sorties}${/}planche_iteration_${i}.png
        ${defauts}=    Controler Pptx    ${pptx}
        ${liste}=    Evaluate    "\\n".join("- " + d for d in $defauts) or "aucun défaut détecté automatiquement"
        ${avant}=    Empreinte    ${pptx}
        ${prompt}=    Evaluate    $PROMPT_OPTIMISATION.format(i=${i}, n=${nombre}, defauts=$liste, travail=$travail)
        Log To Console    Itération ${i}/${nombre} : ${images.__len__()} captures, ${defauts.__len__()} défaut(s) automatique(s)
        ${trace}=    Lancer Agent    ${prompt}    ${travail}    iteration_${i}    ${sorties}
        ...    fichiers=${images}    opencode=${OPENCODE}    flags=${FLAGS}    modele=${MODELE}    delai=${DELAI_AGENT}
        Verifier Pptx    ${pptx}    ${trace}
        ${apres}=    Empreinte    ${pptx}
        IF    '${avant}' == '${apres}'
            Log To Console    ATTENTION : l'agent n'a pas modifié le PPTX à l'itération ${i}
        END
    END

    # 3. Résultat final
    ${images}=    Rendre Pptx    ${pptx}    ${travail}${/}captures${/}finale
    Planche Contact    ${images}    ${sorties}${/}planche_finale.png
    Copy File    ${pptx}    ${sorties}${/}deck_final.pptx
    Copy File    ${travail}${/}build_deck.py    ${sorties}${/}build_deck.py
    ${restants}=    Controler Pptx    ${pptx}
    Log To Console    Terminé. Défauts automatiques restants : ${restants.__len__()}
    Log To Console    Résultat : ${sorties}${/}deck_final.pptx
    Log To Console    Aperçu : ${sorties}${/}planche_finale.png

*** Variables ***
${PROMPT_CREATION}    Dossier de travail (chemin absolu) : {travail}. Fais TOUT dans ce dossier : place-toi dedans avant chaque commande et n'écris aucun fichier en dehors ni à côté. Charge la skill pptx-libreoffice et suis-la. Lis brief.md. Écris le script build_deck.py (python-pptx) qui génère deck.pptx, puis exécute-le avec python. Reste dans le dossier courant. Réponds par un résumé de 3 lignes.
${PROMPT_OPTIMISATION}    Dossier de travail (chemin absolu) : {travail}. Fais TOUT dans ce dossier : place-toi dedans avant chaque commande et n'écris aucun fichier en dehors ni à côté. Itération {i}/{n} d'optimisation visuelle. Les images jointes sont les captures LibreOffice des diapositives de deck.pptx (slide-1.png, slide-2.png, ...). Contrôle automatique :\n{defauts}\nRegarde chaque capture et repère les défauts visuels : débordements, texte trop petit ou illisible, contraste faible, alignements, marges, densité, cohérence des couleurs et des polices. Corrige les 3 défauts les plus graves en modifiant build_deck.py (jamais deck.pptx directement) puis exécute-le pour régénérer deck.pptx. Ne change ni le fond ni l'ordre du contenu du brief. Réponds par la liste des corrections faites.
