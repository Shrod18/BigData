"""Streamlit page: read the local dbt export, never start a Spark session in Streamlit."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

STATE = Path.home() / '.local/state/bigdata'
CACHE = STATE / 'dashboard_cache'
PROJECT = Path(__file__).resolve().parent


def load(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def worker_active():
    try:
        pid = int((STATE / 'dbt-worker.pid').read_text())
        args = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        return str(PROJECT / 'dbt_worker.py').encode() in args and b'--loop' in args
    except (OSError, ValueError):
        return False


def dbt_busy():
    return load(CACHE / 'dbt_status.json').get('status') == 'running' and worker_pid_active()


def worker_pid_active():
    try:
        pid = int((STATE / 'dbt-worker.pid').read_text())
        return str(PROJECT / 'dbt_worker.py').encode() in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    except (OSError, ValueError):
        return False


def frame(table):
    return pd.DataFrame(table.get('rows', []), columns=table.get('columns', []))


def render_dbt_dashboard():
    st.header('🔧 dbt — Analyse OpenCode')
    st.caption('Tables Gold Iceberg · transformations SQL · qualité des données · lineage')
    status = load(CACHE / 'dbt_status.json')
    data = load(CACHE / 'dbt_data.json')
    active = worker_active()
    busy = dbt_busy()
    queued = (STATE / 'dbt.request').exists()
    c1, c2 = st.columns(2)
    if c1.button('▶ Lancer dbt build', disabled=not active or busy or queued, key='dbt_build'):
        STATE.mkdir(parents=True, exist_ok=True)
        (STATE / 'dbt.request').touch()
        st.rerun()
    if c2.button('🔄 Actualiser les résultats', key='dbt_refresh'):
        st.rerun()
    if not active:
        st.info('Worker arrêté. Lance ./start-all.sh (ou dbt_worker.py --once pour un traitement ponctuel).')
    if busy:
        st.warning('Construction et contrôle qualité en cours. Actualise pour suivre le résultat.')
    elif queued and active:
        st.info('Build demandé, en attente du worker.')
    elif status.get('status') == 'success':
        st.success('Dernier build et export réussis.')
    elif status.get('status') in ('error', 'deferred', 'stopped'):
        st.warning(status.get('message', status['status']))
    elif status.get('status') == 'running':
        st.warning('Dernière exécution interrompue ; aucun worker actif.')
    else:
        st.info('Aucune exécution enregistrée.')
    st.caption('Dernière tentative : ' + status.get('started_at', '—'))
    if data:
        st.caption('Dernier cache validé : ' + data.get('generated_at', '—') + ' (UTC)')
        if status.get('status') != 'success':
            st.info('Les données affichées proviennent du dernier export réussi, pas de la tentative actuelle.')
        tables = data.get('tables', {})
        dim = tables.get('dim_sessions', {})
        mart = tables.get('mart_opencode_daily_activity', {})
        results = data.get('results', [])
        test_results = [r for r in results if r.get('kind') == 'test']
        cols = st.columns(3)
        cols[0].metric('Sessions (lignes dimension)', dim.get('count', '—'))
        cols[1].metric('Lignes du mart journalier', mart.get('count', '—'))
        cols[2].metric('Tests réussis', f"{sum(r.get('status') == 'pass' for r in test_results)}/{len(test_results)}")
        activity, sessions, quality = st.tabs(['Activité journalière', 'Sessions', 'Qualité et lineage'])
        with activity:
            df = frame(mart)
            if df.empty:
                st.info('Aucune ligne dans le mart.')
            else:
                st.caption(f"Aperçu : {len(df)} / {mart.get('count', len(df))} lignes (500 maximum).")
                date_candidates = [c for c in df.columns if c.lower() in ('activity_date','activity_day','day','date','session_date','timestamp','log_date','event_date') or c.lower().endswith('_date')]
                numeric = {}
                for c in df.columns:
                    if c in date_candidates or c.lower().endswith('_id'):
                        continue
                    s = pd.to_numeric(df[c], errors='coerce')
                    if s.notna().any() and s.notna().sum() == df[c].notna().sum():
                        numeric[c] = s
                if date_candidates and numeric:
                    date_col = st.selectbox('Colonne de date', date_candidates)
                    metrics = st.multiselect('Indicateurs SQL', list(numeric), default=list(numeric)[:2])
                    chart = pd.DataFrame({c: numeric[c] for c in metrics})
                    chart['date'] = pd.to_datetime(df[date_col], errors='coerce')
                    chart = chart.dropna(subset=['date']).set_index('date').sort_index()
                    if metrics and not chart.empty:
                        if chart.index.is_unique:
                            st.line_chart(chart)
                        else:
                            st.info('Plusieurs lignes par date : tableau détaillé affiché sans agrégation arbitraire.')
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.download_button('Exporter cet aperçu CSV', df.to_csv(index=False).encode(), 'dbt_daily_activity.csv', 'text/csv')
        with sessions:
            df = frame(dim)
            st.caption(f"Aperçu : {len(df)} / {dim.get('count', 0)} lignes (500 maximum).")
            st.dataframe(df, use_container_width=True, hide_index=True)
        with quality:
            st.subheader('Résultats du dernier build exporté')
            st.dataframe(pd.DataFrame(results), use_container_width=True, hide_index=True)
            st.subheader('Lineage réel (manifest dbt)')
            lineage = data.get('lineage', [])
            dot = ['digraph {', 'rankdir=LR;', 'node [shape=box];']
            for node in lineage:
                name = json.dumps(node['name'])
                dot.append(f'{name};')
                for parent in node['parents']:
                    dot.append(f'{json.dumps(parent)} -> {name};')
            dot.append('}')
            try:
                st.graphviz_chart('\n'.join(dot))
            except Exception:
                st.code('\n'.join(dot), language='text')
            st.dataframe(pd.DataFrame([{'Modèle / source': n['name'], 'Type': n['kind'], 'Dépendances': ', '.join(n['parents'])} for n in lineage]), hide_index=True, use_container_width=True)
    with st.expander('Journal du dernier traitement'):
        try:
            st.code((STATE / 'dbt-worker.log').read_text(errors='replace')[-16000:])
        except OSError:
            st.caption('Aucun journal disponible.')
