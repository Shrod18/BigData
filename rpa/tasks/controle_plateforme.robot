*** Settings ***
Documentation     Robot RPA : contrôle les dashboards comme le ferait un opérateur,
...               capture chaque page et publie le résultat dans Redpanda.
Library           Browser    run_on_failure=${None}
Library           Collections
Library           ../libraries/redpanda_publish.py
Library           ../libraries/controle_http.py
Variables         ../config.py
Suite Teardown    Run Keyword And Ignore Error    Close Browser    ALL

*** Variables ***
${PUBLIER}        ${True}
${NAVIGATEUR_ACTIF}    ${True}
${MEMOIRE_MIN_MO}    ${800}
${ATTENTE}        5s
${NAVIGATEUR}     ${EMPTY}
@{ARGS}           --disable-gpu    --disable-dev-shm-usage

*** Tasks ***
Controler les dashboards
    @{resultats}=    Create List
    @{en_panne}=    Create List
    # Phase 1 : contrôle HTTP de tous les services (rapide, sans navigateur)
    FOR    ${nom}    ${url}    IN    &{DASHBOARDS}
        ${http}    ${ms}=    Controle Http    ${url}
        ${joignable}=    Evaluate    0 < ${http} < 400 or ${http} in (401, 403)
        &{resultat}=    Create Dictionary    dashboard=${nom}    url=${url}    http=${http}    temps_ms=${ms}
        ...    joignable=${joignable}    navigateur=non_teste    detail=${EMPTY}    etat=KO
        IF    not ${joignable}    Set To Dictionary    ${resultat}    detail=Service injoignable ou en erreur (HTTP ${http})
        Append To List    ${resultats}    ${resultat}
    END
    # Phase 2 : contrôle visuel dans le navigateur (captures, exceptions affichées).
    # Ignorée si la mémoire est trop basse : Chromium aggraverait la saturation.
    ${memoire}=    Memoire Disponible Mo
    ${assez}=    Evaluate    ${memoire} == -1 or ${memoire} >= ${MEMOIRE_MIN_MO}
    IF    ${NAVIGATEUR_ACTIF} and not ${assez}
        Log To Console    Navigateur ignoré : ${memoire} Mo disponibles (minimum ${MEMOIRE_MIN_MO} Mo)
    END
    IF    ${NAVIGATEUR_ACTIF} and ${assez}
        New Browser    chromium    headless=${True}    executablePath=${NAVIGATEUR}    args=${ARGS}
        Set Browser Timeout    20s
        FOR    ${resultat}    IN    @{resultats}
            IF    not ${resultat}[joignable]    CONTINUE
            ${statut}    ${message}=    Run Keyword And Ignore Error
            ...    Verifier Dashboard    ${resultat}[dashboard]    ${resultat}[url]
            IF    '${statut}' == 'PASS'
                Set To Dictionary    ${resultat}    navigateur=OK
            ELSE
                Set To Dictionary    ${resultat}    navigateur=KO    detail=${message}
            END
        END
    END
    # Verdict : KO si injoignable ou exception applicative affichée
    FOR    ${resultat}    IN    @{resultats}
        ${erreur_appli}=    Evaluate    "Exception Streamlit" in $resultat['detail']
        IF    ${resultat}[joignable] and not ${erreur_appli}
            Set To Dictionary    ${resultat}    etat=OK
        ELSE
            Append To List    ${en_panne}    ${resultat}[dashboard]
        END
        Log To Console    ${resultat}[dashboard] : ${resultat}[etat] (HTTP ${resultat}[http], ${resultat}[temps_ms] ms, navigateur ${resultat}[navigateur]) ${resultat}[detail]
    END
    IF    ${PUBLIER}
        # Redpanda indisponible : simple avertissement, le contrôle reste valable
        Run Keyword And Warn On Failure    Publier Resultats    ${BROKER}    ${TOPIC}    ${resultats}
    END
    Should Be Empty    ${en_panne}    Dashboards en panne : ${en_panne}

*** Keywords ***
Verifier Dashboard
    [Arguments]    ${nom}    ${url}
    New Page
    Set Viewport Size    1600    1000
    # wait_until=commit : on n'attend pas l'événement "load", qui reste bloqué
    # si la page charge une ressource externe injoignable (CDN, polices...).
    Go To    ${url}    wait_until=commit    timeout=20s
    Wait For Elements State    body    attached    timeout=20s
    Sleep    ${ATTENTE}
    # La capture est un bonus : son échec ne rend pas le dashboard KO.
    Run Keyword And Warn On Failure    Take Screenshot    ${OUTPUT_DIR}${/}${nom}    timeout=15s
    ${texte}=    Get Text    body
    Should Not Be Empty    ${texte}    Page vide
    # Erreur Streamlit : on cible le bloc d'exception, pas le mot "Traceback",
    # qui peut apparaître normalement dans des logs affichés.
    ${erreurs}=    Get Element Count    [data-testid="stException"]
    Should Be Equal As Integers    ${erreurs}    0    Exception Streamlit affichée    values=False
