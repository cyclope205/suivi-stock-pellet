/* Carte Lovelace "Suivi Stock Pellet" - stock, consommation et achats de
 * granulés de bois. Servie automatiquement par l'intégration Home Assistant
 * du même nom : aucune ressource Lovelace à ajouter manuellement.
 *
 * Utilisation minimale dans un tableau de bord :
 *   type: custom:suivi-stock-pellet-card
 *h
 * Options de configuration (toutes optionnehlles, tout est affiché par défaut) :
 *   show_stats: true|false          Tuiles consommé / énergie / dépensé / jours
 *   show_cost_stats: true|false     Tuiles coût/jour, coût/mois, coût du sac
 *   show_actions: true|false        Boutons + formulaires de saisie
 *   show_monthly_chart: true|false  Graphique "Évolution de la consommation"
 *   show_price_chart: true|false    Graphique "Prix moyen du sac par saison"
 *   show_history: true|false        Historique complet des saisies
 *   show_comparison:  true|false        Bloc comparaison a la saison precedente, a date egale
 *
 * Un sélecteur de saison est affiché dans l'en-tête (à droite du titre) :
 * il permet de consulter les tuiles, l'historique, le graphique mensuel et
 * le bloc de comparaison d'une saison passée (comparée à la saison encore
 * précédente, à date équivalente). Les boutons de saisie (achat/consommation) restent
 * visibles et actifs même sur ces saisons : ils s'appliquent toujours à la
 * date du jour (donc à la saison en cours), jamais à la saison affichée.
 *
 * Le graphique "Évolution de la consommation" superpose deux courbes
 * (sacs consommés / coût en €) : deux boutons sous le graphique
 * permettent d'afficher les deux, ou une seule à la fois.
 */
(function () {
  "use strict";

  var STYLE = [
".pellet-dialog-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.5); display: flex; align-items: center; justify-content: center; z-index: 10000; }",
".pellet-dialog-backdrop.hidden { display: none; }",
".pellet-dialog { background: var(--card-background-color, #1c1c1c); color: var(--primary-text-color, inherit); border-radius: 14px; padding: 18px; width: min(360px, 90vw); max-height: 80vh; overflow-y: auto; box-shadow: 0 8px 30px rgba(0,0,0,0.4); }",
".pellet-dialog h3 { margin: 0 0 12px; font-size: 1.05em; }",
".pellet-dialog-group-title { font-size: 0.78em; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; opacity: 0.65; margin: 14px 0 6px; }",
".pellet-dialog-group-title:first-of-type { margin-top: 0; }",
".pellet-dialog-check-row { display: flex; align-items: center; gap: 8px; padding: 4px 0; font-size: 0.92em; }",
".pellet-dialog-check-row input { width: auto; margin: 0; }",
".pellet-dialog-actions { display: flex; gap: 8px; margin-top: 16px; }",
".pellet-dialog-actions button { flex: 1; border: none; border-radius: 10px; padding: 10px; font-weight: 600; cursor: pointer; }",
".pellet-dialog-actions button.primary { background: linear-gradient(135deg, var(--pellet-amber), #ff8f00); color: #1c1c1c; }",
".pellet-dialog-actions button.secondary { background: var(--secondary-background-color, rgba(127,127,127,0.15)); color: inherit; }",
    "ha-card { padding: 18px 18px 14px; border-radius: 18px; overflow: hidden; overflow-anchor: none; position: relative; }",
    "ha-card * { overflow-anchor: none; }",
    ".header { font-size: 1.15em; font-weight: 700; margin-bottom: 14px; display: flex; flex-wrap: wrap; row-gap: 8px; justify-content: space-between; align-items: center; }",
    ".header-title { display: flex; align-items: center; gap: 8px; }",
    ".header-title ha-icon { color: var(--pellet-amber); }",
  ".header-right { display: flex; align-items: center; gap: 8px; margin-left: auto; }",
      ".season { font-size: 0.68em; font-weight: 600; opacity: 0.85; background: var(--secondary-background-color, rgba(127,127,127,0.15)); padding: 4px 10px; border-radius: 999px; border: none; color: inherit; -webkit-appearance: none; appearance: none; cursor: pointer; font-family: inherit; }",
    ".season option { color: initial; }",
    ".season-note { font-size: 0.72em; opacity: 0.7; text-align: right; margin: -8px 0 12px; }",
    ".hidden { display: none !important; }",
    ".hero { display: flex; align-items: center; gap: 14px; margin-bottom: 16px; padding: 14px; border-radius: 14px; background: linear-gradient(135deg, rgba(255,167,38,0.16), rgba(255,167,38,0.03)); }",
    ".hero-icon { flex: 0 0 auto; width: 52px; height: 52px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,167,38,0.22); }",
    ".hero-icon ha-icon { color: var(--pellet-amber); --mdc-icon-size: 28px; }",
    ".hero-text { flex: 1; min-width: 0; }",
    ".stock { font-size: 1.9em; font-weight: 700; line-height: 1.1; }",
    ".stock-sub { font-size: 0.82em; opacity: 0.7; margin-top: 2px; }",
    ".stock-alert { margin-top: 8px; padding: 6px 10px; border-radius: 8px; background: rgba(248,81,73,0.15); color: #f85149; font-size: 0.78em; font-weight: 600; }",
    ".stats { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-bottom: 16px; }",
    ".stat { display: flex; align-items: center; gap: 10px; background: var(--secondary-background-color, rgba(127,127,127,0.1)); border-radius: 12px; padding: 10px 12px; }",
    ".stat-icon { flex: 0 0 auto; width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }",
    ".stat-icon ha-icon { --mdc-icon-size: 18px; }",
    ".stat-text { min-width: 0; }",
    ".stat-label { font-size: 0.68em; opacity: 0.75; text-transform: uppercase; letter-spacing: 0.02em; }",
    ".stat-value { font-size: 1.05em; font-weight: 700; margin-top: 1px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }",
    ".actions-row { display: flex; gap: 8px; margin-bottom: 8px; flex-wrap: nowrap; justify-content: center; }",
    ".actions-row button { flex: 0 1 calc((100% - 16px) / 3); min-width: 0; display: flex; align-items: center; justify-content: center; gap: 6px; border: none; border-radius: 12px; padding: 11px 12px; font-size: 0.92em; font-weight: 600; cursor: pointer; background: linear-gradient(135deg, var(--pellet-amber), #ff8f00); color: #1c1c1c; transition: filter 0.15s ease, transform 0.05s ease; }",
    ".actions-row button ha-icon { --mdc-icon-size: 18px; }",
    ".actions-row button:hover { filter: brightness(1.06); }",
    ".actions-row button:active { transform: scale(0.98); }",
    ".actions-row button.secondary { background: var(--secondary-background-color, rgba(127,127,127,0.15)); color: var(--primary-text-color, inherit); }",
    ".actions-row button.type-conso:not(.secondary) { background: linear-gradient(135deg, #ff6f61, rgb(229, 57, 53)); color: #fff; }",
    ".actions-row button.type-conso.secondary { background: rgba(229, 57, 53, 0.12); color: rgb(229, 57, 53); border: 1px solid rgba(229, 57, 53, 0.35); }",
    ".actions-row button.type-achat:not(.secondary) { background: linear-gradient(135deg, #66d18c, rgb(46, 173, 85)); color: #fff; }",
    ".actions-row button.type-achat.secondary { background: rgba(46, 173, 85, 0.12); color: rgb(46, 173, 85); border: 1px solid rgba(46, 173, 85, 0.35); }",
    "@keyframes pellet-quick-flash { 0% { box-shadow: 0 0 0 0 rgba(229, 57, 53, 0.9); } 100% { box-shadow: 0 0 0 14px rgba(229, 57, 53, 0); } }",
    ".actions-row button.flash { animation: pellet-quick-flash 0.45s ease-out; }",
    ".calendar-tip { background: rgba(15,15,15,0.98); color: #fff; font-size: 0.75em; padding: 6px 10px; border-radius: 6px; white-space: nowrap; z-index: 9999; pointer-events: none; border: 1px solid rgba(255,255,255,0.3); box-shadow: 0 4px 14px rgba(0,0,0,0.65); }",
".form { display: none; flex-direction: column; gap: 10px; margin-top: 6px; padding: 14px; border-radius: 14px; background: var(--secondary-background-color, rgba(127,127,127,0.1)); border: 1px solid var(--divider-color, rgba(127,127,127,0.2)); }",
    ".form.visible { display: flex; }",
    ".form label { font-size: 0.75em; opacity: 0.75; font-weight: 600; text-transform: uppercase; letter-spacing: 0.02em; }",
    ".form input { width: 100%; box-sizing: border-box; padding: 9px 10px; border-radius: 8px; border: 1px solid var(--divider-color, rgba(127,127,127,0.3)); background: var(--card-background-color, transparent); color: inherit; font-size: 1em; margin-top: 4px; }",
    ".form input:focus { outline: none; border-color: var(--pellet-amber); box-shadow: 0 0 0 2px rgba(255,167,38,0.25); }",
    ".form .obligation-check { display: flex; align-items: center; gap: 10px; font-size: 0.95em; opacity: 1; text-transform: none; letter-spacing: 0; cursor: pointer; }",
    ".form .obligation-check input { width: 24px; height: 24px; flex: none; margin: 0; padding: 0; accent-color: var(--pellet-amber, #ffa726); cursor: pointer; }",
    ".form .obligation-check-hint { display: block; font-weight: 400; font-size: 0.85em; opacity: 0.75; margin-top: 2px; }",
    ".form-row { display: flex; gap: 8px; }",
    ".form-row > div { flex: 1; }",
    ".form-actions { display: flex; gap: 8px; margin-top: 2px; }",
    ".form-actions button { flex: 1; border: none; border-radius: 10px; padding: 10px; font-weight: 600; cursor: pointer; background: linear-gradient(135deg, var(--pellet-amber), #ff8f00); color: #1c1c1c; }",
    ".undo-row { text-align: right; margin-top: 6px; }",
    ".undo-row button { display: inline-flex; align-items: center; gap: 4px; background: none; border: none; color: var(--secondary-text-color, #999); font-size: 0.78em; cursor: pointer; padding: 4px; }",
    ".undo-row button ha-icon { --mdc-icon-size: 14px; }",
    ".undo-row button:hover { color: var(--primary-text-color, inherit); }",
    ".nettoyage-reminder { display: none; margin: 0 0 12px; }",
    ".nettoyage-reminder.visible { display: flex; flex-direction: column; gap: 6px; }",
    ".nettoyage-reminder-badge { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: 12px; font-size: 0.85em; font-weight: 600; background: rgba(255,167,38,0.18); border: 1px solid rgba(255,167,38,0.55); }",
    ".nettoyage-reminder-badge ha-icon { --mdc-icon-size: 18px; color: var(--pellet-amber, #ffa726); flex: none; }",
    ".obligation-section { margin: 4px 0 16px; }",
    ".obligation-title { display: flex; align-items: center; gap: 6px; font-size: 0.78em; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em; opacity: 0.8; margin-bottom: 8px; }",
    ".obligation-title ha-icon { --mdc-icon-size: 16px; }",
    ".obligation-title { cursor: pointer; user-select: none; }",
    ".obligation-title .obligation-chevron { margin-left: auto; }",
    ".obligation-body.collapsed { display: none; }",
    ".obligation-poele { font-size: 0.74em; font-weight: 600; opacity: 0.7; margin: 6px 0 4px; }",
    ".obligation-row { margin-bottom: 8px; }",
    ".obligation-cell.obligation-last { cursor: pointer; }",
    ".obligation-cell.obligation-last:hover { filter: brightness(1.08); }",
    ".obligation-cell .stat-value { white-space: normal; }",
    ".obligation-legend { font-size: 0.72em; opacity: 0.8; margin-top: 2px; }",
    ".obligation-edit { margin-bottom: 8px; }",
    ".obligation-edit .form-actions { display: flex; gap: 8px; }",
    ".obligation-edit .form-actions button.obligation-secondary { background: var(--secondary-background-color, rgba(127,127,127,0.15)); color: inherit; }",
    ".chart-section { margin-top: 14px; }",
    ".chart-title { display: flex; align-items: center; gap: 6px; font-weight: 700; opacity: 0.85; margin-bottom: 10px; font-size: 0.78em; text-transform: uppercase; letter-spacing: 0.03em; }",
    ".chart-title.collapsible { cursor: pointer; user-select: none; }",
    ".chart-title-toggle { --mdc-icon-size: 18px; opacity: 0.7; transition: transform 0.15s ease; margin-left: auto; }",
    ".card-bottom-collapsible.collapsed { display: none; }",
    ".chart-title ha-icon { --mdc-icon-size: 15px; color: var(--pellet-amber); }",
    ".chart { display: flex; align-items: flex-end; gap: 4px; height: 90px; padding: 0 2px 8px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,0.2)); }",
    ".chart-col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; gap: 6px; }",
    ".chart-bar-wrap { flex: 1; display: flex; align-items: flex-end; width: 100%; justify-content: center; }",
    ".chart-bar { width: 55%; min-width: 4px; border-radius: 6px 6px 2px 2px; background: linear-gradient(180deg, rgb(229, 57, 53), rgba(229, 57, 53, 0.55)); transition: height 0.2s ease; }",
    ".chart-bar.empty { background: var(--divider-color, rgba(127,127,127,0.25)); }",
    ".chart-label { font-size: 0.62em; opacity: 0.65; }",
    ".chart-label.current { opacity: 1; font-weight: 700; color: var(--pellet-amber); }",
    ".chart-legend { display: flex; align-items: center; justify-content: center; gap: 16px; margin-top: 8px; font-size: 0.72em; }",
    ".chart-legend-item { display: inline-flex; align-items: center; gap: 6px; border: none; background: none; cursor: pointer; padding: 3px 8px; border-radius: 999px; color: inherit; font-family: inherit; font-size: 1em; opacity: 0.9; }",
    ".chart-legend-item.inactive { opacity: 0.3; }",
    ".chart-legend-dot { width: 9px; height: 9px; border-radius: 2px; background: rgb(239, 83, 80); }",
    ".chart-legend-dot.amber { border-radius: 50%; background: rgb(102, 187, 106); }",
    ".chart-svg-wrap { height: 100px; }",
    ".chart-svg-wrap svg { width: 100%; height: 100%; overflow: visible; }",
    ".chart-empty-note { opacity: 0.6; font-style: italic; font-size: 0.78em; padding: 16px 0; text-align: center; }",
    ".price-chart { position: relative; height: 110px; }",
    ".price-chart svg { width: 100%; height: 100%; overflow: visible; }",
    ".price-chart-empty { opacity: 0.6; font-style: italic; font-size: 0.82em; padding: 10px 0; }",
    ".chart-tabs { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }",
    ".chart-tab { border: none; border-radius: 999px; padding: 5px 12px; font-size: 0.75em; font-weight: 600; cursor: pointer; background: var(--secondary-background-color, rgba(127,127,127,0.15)); color: inherit; font-family: inherit; opacity: 0.75; }",
    ".chart-tab.active { background: var(--pellet-amber); color: #1c1c1c; opacity: 1; }",
    ".history { margin-top: 12px; font-size: 0.85em; }",
    ".history-title { font-weight: 700; opacity: 0.85; margin-bottom: 6px; font-size: 0.78em; text-transform: uppercase; letter-spacing: 0.03em; }",
    ".history-list { max-height: 260px; overflow-y: auto; }",
    ".history-row { display: flex; align-items: center; gap: 10px; padding: 6px 2px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,0.15)); }",
    ".history-row:last-child { border-bottom: none; }",
    ".history-dot { flex: 0 0 auto; width: 22px; height: 22px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }",
    ".history-dot ha-icon { --mdc-icon-size: 13px; }",
    ".history-label { flex: 1; opacity: 0.85; }",
    ".history-value { font-weight: 600; }",
    ".history-empty { opacity: 0.6; font-style: italic; }",
    ".history-edit-btn { flex: 0 0 auto; background: none; border: none; opacity: 0.4; cursor: pointer; padding: 4px; color: inherit; }",
    ".history-edit-btn ha-icon { --mdc-icon-size: 15px; }",
    ".history-edit-btn:hover { opacity: 1; }",
    ".history-row.editing { flex-wrap: wrap; }",
    ".history-edit-form { display: flex; flex-direction: column; gap: 6px; width: 100%; padding: 4px 0 2px; }",
    ".history-edit-form-row { display: flex; gap: 6px; }",
    ".history-edit-form-row input, .history-edit-form-row select { flex: 1; min-width: 0; box-sizing: border-box; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--divider-color, rgba(127,127,127,0.3)); background: var(--card-background-color, transparent); color: inherit; font-size: 0.85em; }",
    ".history-edit-form-actions { display: flex; gap: 6px; justify-content: flex-end; }",
    ".history-edit-form-actions button { border: none; border-radius: 8px; padding: 6px 10px; cursor: pointer; background: var(--secondary-background-color, rgba(127,127,127,0.15)); color: inherit; }",
    ".history-edit-form-actions button:first-child { background: linear-gradient(135deg, var(--pellet-amber), #ff8f00); color: #1c1c1c; }",
    ".history-edit-form-actions button ha-icon { --mdc-icon-size: 16px; display: block; }",
    ".history-delete-btn { background: rgba(239, 83, 80, 0.15) !important; color: rgb(239, 83, 80) !important; }",
    ".history-delete-btn.confirm { background: rgb(239, 83, 80) !important; color: #fff !important; }",
    ".actions-row button:disabled { opacity: 0.4; cursor: not-allowed; filter: none; }",
    ".comparison { display: flex; align-items: center; gap: 12px; margin: -4px 0 16px; padding: 10px 12px; border-radius: 12px; background: var(--secondary-background-color, rgba(127,127,127,0.1)); }",
    ".comparison-icon { flex: 0 0 auto; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(66,165,245,0.18); }",
    ".comparison-icon ha-icon { --mdc-icon-size: 16px; color: rgb(66,165,245); }",
    ".comparison-text { flex: 1; min-width: 0; }",
    ".comparison-main { font-size: 0.88em; font-weight: 700; }",
    ".comparison-sub { font-size: 0.72em; opacity: 0.7; margin-top: 1px; }",
    ".comparison-badge { flex: 0 0 auto; font-size: 0.85em; font-weight: 700; padding: 4px 10px; border-radius: 999px; background: var(--divider-color, rgba(127,127,127,0.2)); }",
    ".comparison-badge.up { background: rgba(239, 83, 80, 0.18); color: rgb(239, 83, 80); }",
    ".comparison-badge.down { background: rgba(102, 187, 106, 0.18); color: rgb(102, 187, 106); }",
    ".comparison-euro { font-size: 0.72em; opacity: 0.8; margin-top: 2px; font-weight: 600; }",
    ".comparison-euro.up { color: rgb(239, 83, 80); }",
    ".comparison-euro.down { color: rgb(102, 187, 106); }",
    ".calendar-nav { display: flex; align-items: center; justify-content: space-between; max-width: 320px; margin: 0 auto 6px auto; }",
    ".calendar-nav-btn { background: var(--secondary-background-color, rgba(127,127,127,0.15)); border: none; color: inherit; border-radius: 6px; width: 20px; height: 20px; font-size: 0.8em; cursor: pointer; }",
    ".calendar-label { font-size: 0.85em; font-weight: 700; }",
    ".calendar-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 3px; max-width: 320px; margin: 0 auto; }",
    ".calendar-dow { text-align: center; font-size: 0.85em; opacity: 0.6; padding-bottom: 1px; }",
    ".calendar-cell { aspect-ratio: 1; display: flex; align-items: center; justify-content: center; border-radius: 4px; font-size: 0.85em; background: var(--secondary-background-color, rgba(127,127,127,0.08)); }",
    ".calendar-cell.has-events { background-color: var(--secondary-background-color, rgba(127,127,127,0.08)); background-repeat: no-repeat; background-position: center; }",
    ".calendar-legend { display: flex; gap: 14px; flex-wrap: wrap; justify-content: center; max-width: 320px; margin: 6px auto 0 auto; font-size: 0.85em; opacity: 0.85; }",
    ".calendar-legend-item { display: inline-flex; align-items: center; gap: 5px; }",
    ".calendar-dot { width: 7px; height: 7px; border-radius: 50%; }",
    ".calendar-dot.purchase { background: rgb(46, 173, 85); }",
    ".calendar-dot.consumption { background: rgb(229, 57, 53); }",
    ".calendar-dot.maintenance { background: rgb(21, 101, 192); }",
    ".calendar-dot.entretien { background: rgb(255, 143, 0); }",
    ".calendar-dot.nettoyage { background: rgb(106, 27, 154); }",
    ".calendar-legend-count { font-weight: 700; }",
    ".actions-row button.type-maintenance:not(.secondary) { background: linear-gradient(135deg, #4b91e2, rgb(21, 101, 192)); color: #fff; }",
    ".actions-row button.type-maintenance.secondary { background: rgba(21, 101, 192, 0.12); color: rgb(21, 101, 192); border: 1px solid rgba(21, 101, 192, 0.35); }",
    ".actions-row button.type-entretien:not(.secondary) { background: linear-gradient(135deg, #ffb74d, rgb(255, 143, 0)); color: #fff; }",
    ".actions-row button.type-entretien.secondary { background: rgba(255, 143, 0, 0.12); color: rgb(255, 143, 0); border: 1px solid rgba(255, 143, 0, 0.35); }",
    ".actions-row button.type-nettoyage:not(.secondary) { background: linear-gradient(135deg, #9c4dcc, rgb(106, 27, 154)); color: #fff; }",
    ".actions-row button.type-nettoyage.secondary { background: rgba(106, 27, 154, 0.12); color: rgb(106, 27, 154); border: 1px solid rgba(106, 27, 154, 0.35); }",
    ".season-delete-btn { background: none; border: none; color: inherit; opacity: 0.55; cursor: pointer; padding: 4px; display: inline-flex; align-items: center; margin-left: 2px; }",
    ".season-delete-btn:hover { opacity: 1; color: rgb(239, 83, 80); }",
    ".season-delete-btn ha-icon { --mdc-icon-size: 16px; }",
    ".header-season-wrap { display: flex; align-items: center; gap: 2px; }"
  ].join("\n");

  var EDITOR_STYLE = [
    ":host { display: block; }",
    ".row { display: flex; align-items: center; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,0.2)); }",
    ".row:last-child { border-bottom: none; }",
    ".group-title { font-size: 0.78em; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; opacity: 0.6; margin: 18px 0 6px; }",
    ".group-title:first-child { margin-top: 0; }",
    ".row-label { font-size: 0.95em; }",
    ".row-sub { font-size: 0.78em; opacity: 0.65; margin-top: 2px; }",
    ".unit-label { font-size: 0.95em; margin: 10px 0 6px; }",
    ".unit-row { display: flex; gap: 8px; margin-bottom: 12px; }",
    ".unit-button { flex: 1; min-height: 42px; padding: 9px 12px; border-radius: 10px; border: 1px solid var(--divider-color, rgba(127,127,127,0.3)); background: var(--secondary-background-color, rgba(127,127,127,0.15)); color: inherit; font: inherit; font-weight: 600; cursor: pointer; }",
    ".unit-button.selected { background: rgba(255,167,38,0.22); border-color: var(--pellet-amber); }",
    ".unit-button:focus-visible { outline: 2px solid var(--pellet-amber); outline-offset: 2px; }"
  ].join("\n");

  var ROOT_VARS = "--pellet-amber: #ffa726;";

  var MONTHS_FR = ["", "Jan", "Fév", "Mar", "Avr", "Mai", "Jun", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"];

  var MONTHS_FULL_FR = ["", "Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];

  var KEYS = {
    stock: "stock",
    consomme_kg: "consomme_kg",
    consomme_kwh: "consomme_kwh",
    achete_kg: "achete_kg",
    depense: "depense",
    jours: "jours_utilisation"
  };

  var COLORS = {
    amber: "255, 167, 38",
    red: "239, 83, 80",
    blue: "66, 165, 245",
    green: "102, 187, 106",
    purple: "171, 71, 188",
    teal: "38, 166, 154",
    pink: "236, 64, 122",
    // Palette dediee aux 5 types de saisie (achat/consommation/maintenance/
    // entretien/nettoyage), utilisee partout ou un type est identifie
    // visuellement : boutons, historique, calendrier, legendes, graphiques
    // de cout par type. Valeurs exactes demandees (hex -> rgb) :
    //   Achat       #2EAD55 -> 46, 173, 85
    //   Consommation #E53935 -> 229, 57, 53
    //   Maintenance #1565C0 -> 21, 101, 192
    //   Entretien   #FF8F00 -> 255, 143, 0
    //   Nettoyage   #6A1B9A -> 106, 27, 154
    //   +1 sac : identique a Consommation (voir ci-dessous)
    achat: "46, 173, 85",
    consommation: "229, 57, 53",
    maintenance: "21, 101, 192",
    entretien: "255, 143, 0",
    nettoyage: "106, 27, 154"
  };
  // +1 sac reutilise exactement la couleur Consommation (meme teinte, meme
  // usage rapide de "j'ai consomme aujourd'hui").
  COLORS.quick = COLORS.consommation;

  var DEFAULT_CONFIG = {
    show_stats: true,
    show_cost_stats: true,
    show_actions: true,
    show_comparison: true,
    show_monthly_chart: true,
    show_price_chart: true,
    show_history: true,
    show_calendar: true,
    show_maintenance_chart: true,
    show_entretien_chart: true,
    show_achat_chart: true,
    show_cost_total_chart: true,
    show_csv_import: true,
    show_csv_export: true,
    show_secondary_actions: true,
    show_obligation: false,
  };

  var TOGGLE_FIELDS = [
    { key: "show_stats", label: "Tuiles consommé / énergie / dépensé / jours" },
    { key: "show_cost_stats", label: "Tuiles coût / mois, coût du sac" },
    { key: "show_actions", label: "Boutons et formulaires de saisie" },
    { key: "show_comparison", label: "Comparaison saison précédente à date égale" },
    { key: "show_monthly_chart", label: "Graphique évolution de la consommation" },
    { key: "show_price_chart", label: "Graphique prix moyen par unité par saison" },
    { key: "show_history", label: "Historique complet des saisies" },
    { key: "show_calendar", label: "Calendrier des ajouts avec navigation mensuelle" },
    { key: "show_maintenance_chart", label: "Graphique coût maintenance par saison" },
    { key: "show_entretien_chart", label: "Graphique coût entretien par saison" },
    { key: "show_achat_chart", label: "Graphique coût achat par saison" },
    { key: "show_cost_total_chart", label: "Graphique coût total par saison (achat + maintenance + entretien)" },
    { key: "show_csv_import", label: "Bouton Importer CSV" },
    { key: "show_csv_export", label: "Bouton Exporter CSV" },
    { key: "show_secondary_actions", label: "Boutons Maintenance / Achat / Entretien (2e rangée)" },
    { key: "show_obligation", label: "Section Obligation annuelle (entretien du poêle, ramonage)" }
  ];

  var TOGGLE_GROUPS = [
    { key: "group_season_tiles", title: "Indicateurs & tuiles de saison", fields: ["show_stats", "show_cost_stats", "show_comparison"] },
    { key: "group_cost_chart", title: "Graphique de coût par saison", fields: ["show_price_chart", "show_maintenance_chart", "show_entretien_chart", "show_achat_chart", "show_cost_total_chart"] },
    { key: "group_consumption_chart", title: "Graphique de consommation", fields: ["show_monthly_chart"] },
    { key: "group_history_calendar", title: "Historique & calendrier", fields: ["show_history", "show_calendar"] },
    { key: "group_actions", title: "Saisie & actions", fields: ["show_actions", "show_secondary_actions", "show_csv_import", "show_csv_export"] },
    { key: "group_obligation", title: "Obligation annuelle", fields: ["show_obligation"] }
  ];

  function findEntity(hass, key) {
    var ids = Object.keys(hass.states);
    for (var i = 0; i < ids.length; i++) {
      var id = ids[i];
      var state = hass.states[id];
      if (
        id.indexOf("sensor.") === 0 &&
        state.attributes &&
        state.attributes.suivi_stock_pellet_key === key
      ) {
        return id;
      }
    }
    return null;
  }

  function fmt(value, decimals) {
    if (value === null || value === undefined || isNaN(value)) return "--";
    return Number(value).toFixed(decimals === undefined ? 1 : decimals);
  }

  function todayIso() {
    var d = new Date();
    var m = String(d.getMonth() + 1).padStart(2, "0");
    var day = String(d.getDate()).padStart(2, "0");
    return d.getFullYear() + "-" + m + "-" + day;
  }

  function icon(name) {
    var el = document.createElement("ha-icon");
    el.setAttribute("icon", name);
    return el;
  }

  // Icone d'etat de l'obligation annuelle, en plus de la couleur.
  var OBLIGATION_STATE_ICONS = {
    ok: "mdi:check-circle",
    soon: "mdi:alert",
    overdue: "mdi:alert-circle"
  };

  function badge(name, color, size) {
    var wrap = document.createElement("div");
    wrap.className = size === "hero" ? "hero-icon" : "stat-icon";
    wrap.style.background = "rgba(" + color + ", 0.18)";
    var ic = icon(name);
    ic.style.color = "rgb(" + color + ")";
    wrap.appendChild(ic);
    return wrap;
  }

  function mergeConfig(config) {
    var merged = {};
    for (var key in DEFAULT_CONFIG) {
      merged[key] = DEFAULT_CONFIG[key];
    }
    if (config) {
      for (var k in config) {
        merged[k] = config[k];
      }
    }
    return merged;
  }

  function entryUnit(entry) {
    return entry && entry.unit === "kg" ? "kg" : "bag";
  }

  function entryQtyKg(entry, bagWeight) {
    var weight = Number(bagWeight) > 0 ? Number(bagWeight) : 15;
    if (entryUnit(entry) === "kg") {
      return Number(entry.qty_kg) || 0;
    }
    return (Number(entry.qty_bags) || 0) * weight;
  }

  function entryQtyBags(entry, bagWeight) {
    var weight = Number(bagWeight) > 0 ? Number(bagWeight) : 15;
    if (entryUnit(entry) === "kg") {
      return (Number(entry.qty_kg) || 0) / weight;
    }
    return Number(entry.qty_bags) || 0;
  }

  function entryQtyDisplay(entry, unit, bagWeight) {
    return unit === "kg" ? entryQtyKg(entry, bagWeight) : entryQtyBags(entry, bagWeight);
  }

  class SuiviStockPelletCard extends HTMLElement {
    static getConfigForm() {
      return {
        schema: TOGGLE_GROUPS.map(function (group) {
          return {
            name: "",
            type: "expandable",
            title: group.title,
            expanded: true,
            schema: group.fields.map(function (key) {
              return {
                name: key,
                selector: { boolean: {} },
              };
            }),
          };
        }),
        computeLabel: function (schema) {
          var field = TOGGLE_FIELDS.find(function (item) { return item.key === schema.name; });
          return field ? field.label : schema.name;
        }
      };
    }

    static getStubConfig() {
      return mergeConfig({});
    }

    static getConfigElement() {
      return document.createElement("suivi-stock-pellet-card-editor-v1750");
    }

    setConfig(config) {
      this._config = mergeConfig(config);
      this._entryUnit = "bag";
      this._entryId = null;
      this._built = false;
      if (this._hass) {
        this._ensureDom();
        this._render();
      }
    }

    set hass(hass) {
      this._hass = hass;
      // Read the configured season-start month synchronously from the
      // stock sensor's attributes (mois_debut_saison) before the DOM/
      // forms are built. Without this, the very first render used to
      // fall back to _startMonth's hardcoded default (9 = septembre)
      // until the async "journal" websocket call resolved and set the
      // real value - if the user's actual start month differs (e.g.
      // janvier) and they submit an Achat/Consommation form before that
      // round-trip completes (typical when backfilling several entries
      // right after adding the integration), the entry could be filed
      // under the wrong season key, corrupting the stock carry-over
      // between seasons.
      var stockId = findEntity(hass, KEYS.stock);
      if (stockId && hass.states[stockId] && hass.states[stockId].attributes) {
        var attrs = hass.states[stockId].attributes;
        var sm = attrs.mois_debut_saison;
        if (sm) this._startMonth = sm;
        var configuredUnit = attrs.unite_affichage;
        if (configuredUnit === "kg" || configuredUnit === "bag") {
          this._entryUnit = configuredUnit;
        }
        this._entryId = attrs.entry_id || null;
      }
      this._ensureDom();
      this._render();
    }

    getCardSize() {
      return 6;
    }

    _ensureDom() {
      if (this._built) return;
      this._built = true;
      this.innerHTML = "";
      this.style.cssText = ROOT_VARS;

      var cfg = this._config || DEFAULT_CONFIG;

      var style = document.createElement("style");
      style.textContent = STYLE;
      this.appendChild(style);

      var card = document.createElement("ha-card");
      this.appendChild(card);

      var self = this;
      if (!self._pelletSyncListenerAdded) {
        self._pelletSyncListenerAdded = true;
        window.addEventListener("suivi_stock_pellet_data_changed", function (ev) {
          if (ev && ev.detail && ev.detail.source === self) return;
          self._seasonDataFetchedAt = 0;
          self._seasonDataDirty = true;
          self._seasonsFetchedAt = 0;
          self._seasonsDirty = true;
          self._refreshSelectedSeason();
          self._refreshSeasonsSummary();
          self._comparisonFetchedAt = 0;
          self._refreshComparison();
          self._refreshNettoyageReminder(true);
        });
      }


      var header = document.createElement("div");
      header.className = "header";
      var titleWrap = document.createElement("div");
      titleWrap.className = "header-title";
      titleWrap.appendChild(icon("mdi:pine-tree"));
      var title = document.createElement("span");
      title.textContent = (cfg && cfg.poele) ? cfg.poele : "Granulés";
      titleWrap.appendChild(title);
      var season = document.createElement("select");
      season.className = "season";
      season.addEventListener("change", function (ev) {
        self._season = ev.target.value;
        self._seasonDataFetchedFor = null;
        self._refreshSelectedSeason();
        self._comparisonFetchedAt = 0;
        self._refreshComparison();
      });
      var seasonWrapHeader = document.createElement("div");
      seasonWrapHeader.className = "header-season-wrap";
      var seasonDeleteBtn = document.createElement("button");
      seasonDeleteBtn.type = "button";
      seasonDeleteBtn.className = "season-delete-btn";
      seasonDeleteBtn.title = "Supprimer la saison affichée";
      seasonDeleteBtn.appendChild(icon("mdi:trash-can-outline"));
      seasonDeleteBtn.addEventListener("click", function () {
        if (!self._season || !self._hass) return;
        var known = (self._knownSeasons || []).slice().sort();
        var idx = known.indexOf(self._season);
        var hasSuccessor = idx !== -1 && idx < known.length - 1;
        var msg = "Supprimer définitivement la saison " + self._season + " et toutes ses saisies ? Cette action est irréversible.";
        if (hasSuccessor) {
          msg += "\n\nAttention : une saison suivante existe déjà et a peut-être hérité du stock de report de celle-ci. Sa supprimer ne recalculera pas automatiquement ce report.";
        }
        if (!window.confirm(msg)) return;
        seasonDeleteBtn.disabled = true;
        self._hass.callService("suivi_stock_pellet", "delete_season", { season: self._season })
          .then(function () {
            self._season = self._currentSeason;
            self._seasonDataFetchedFor = null;
            self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
            self._seasonDataDirty = true;
            self._seasonsFetchedAt = 0;
            self._seasonsDirty = true;
            self._refreshSelectedSeason();
            if (self._refreshSeasonsSummary) self._refreshSeasonsSummary();
            self._comparisonFetchedAt = 0;
            self._refreshComparison();
          })
          .catch(function (err) {
            alert("Impossible de supprimer cette saison : " + ((err && err.message) || String(err)));
          })
          .finally(function () {
            seasonDeleteBtn.disabled = false;
          });
      });
      seasonWrapHeader.appendChild(season);
      seasonWrapHeader.appendChild(seasonDeleteBtn);
      var headerRight = document.createElement("div");
      headerRight.className = "header-right";
      headerRight.appendChild(seasonWrapHeader);
      header.appendChild(titleWrap);
      header.appendChild(headerRight);
      card.appendChild(header);

      // Rappel de nettoyage courant : cache tant que le rappel est
      // desactive (reglage 0 par defaut) ou qu'aucun seuil n'est atteint.
      var nettoyageReminder = document.createElement("div");
      nettoyageReminder.className = "nettoyage-reminder";
      card.appendChild(nettoyageReminder);

      var seasonNote = document.createElement("div");
      seasonNote.className = "season-note";
      card.appendChild(seasonNote);

      var hero = document.createElement("div");
      hero.className = "hero";
      hero.appendChild(badge("mdi:package-variant-closed", COLORS.amber, "hero"));
      var heroText = document.createElement("div");
      heroText.className = "hero-text";
      var stock = document.createElement("div");
      stock.className = "stock";
      var stockSub = document.createElement("div");
      stockSub.className = "stock-sub";
      var stockScope = document.createElement("div");
      stockScope.className = "stock-sub";
      var stockAlert = document.createElement("div");
      stockAlert.className = "stock-alert";
      stockAlert.style.display = "none";
      heroText.appendChild(stock);
      heroText.appendChild(stockSub);
      heroText.appendChild(stockScope);
      heroText.appendChild(stockAlert);
      hero.appendChild(heroText);
      card.appendChild(hero);

      var els = {
        nettoyageReminder: nettoyageReminder,
        season: season,
        seasonNote: seasonNote,
        stock: stock,
        stockSub: stockSub,
        stockScope: stockScope,
        stockAlert: stockAlert
      };

      if (cfg.show_comparison) {
        var comparison = document.createElement("div");
        comparison.className = "comparison";
        var comparisonIconWrap = document.createElement("div");
        comparisonIconWrap.className = "comparison-icon";
        comparisonIconWrap.appendChild(icon("mdi:swap-vertical-bold"));
        var comparisonText = document.createElement("div");
        comparisonText.className = "comparison-text";
        var comparisonMain = document.createElement("div");
        comparisonMain.className = "comparison-main";
        var comparisonSub = document.createElement("div");
        comparisonSub.className = "comparison-sub";
        var comparisonScope = document.createElement("div");
        comparisonScope.className = "comparison-sub";
        comparisonText.appendChild(comparisonMain);
        comparisonText.appendChild(comparisonSub);
        comparisonText.appendChild(comparisonScope);
        var comparisonEuro = document.createElement("div");
        comparisonEuro.className = "comparison-euro";
        comparisonText.appendChild(comparisonEuro);
        var comparisonBadge = document.createElement("div");
        comparisonBadge.className = "comparison-badge";
        comparison.appendChild(comparisonIconWrap);
        comparison.appendChild(comparisonText);
        comparison.appendChild(comparisonBadge);
        card.appendChild(comparison);
        els.comparison = comparison;
        els.comparisonMain = comparisonMain;
        els.comparisonSub = comparisonSub;
        els.comparisonScope = comparisonScope;
        els.comparisonEuro = comparisonEuro;
        els.comparisonBadge = comparisonBadge;
      }

      function addStat(container, label, iconName, color) {
        var stat = document.createElement("div");
        stat.className = "stat";
        stat.appendChild(badge(iconName, color));
        var text = document.createElement("div");
        text.className = "stat-text";
        var lab = document.createElement("div");
        lab.className = "stat-label";
        lab.textContent = label;
        var val = document.createElement("div");
        val.className = "stat-value";
        text.appendChild(lab);
        text.appendChild(val);
        stat.appendChild(text);
        container.appendChild(stat);
        return val;
      }

      if (cfg.show_stats) {
        var stats = document.createElement("div");
        stats.className = "stats";
        els.statConsomme = addStat(stats, "Consommé", "mdi:fire", COLORS.red);
        els.statEnergie = addStat(stats, "Énergie", "mdi:lightning-bolt", COLORS.purple);
        els.statDepense = addStat(stats, "Dépense pellet", "mdi:currency-eur", COLORS.green);
        els.statJours = addStat(stats, "Jours de saison", "mdi:calendar-range", COLORS.blue);
        card.appendChild(stats);
      }

      if (cfg.show_cost_stats) {
        var costStats = document.createElement("div");
        costStats.className = "stats";
        els.statCoutJour = addStat(costStats, "Coût / jour CONSO", "mdi:cash-clock", COLORS.green);
        els.statCoutMois = addStat(costStats, "Coût / mois CONSO", "mdi:calendar-month", COLORS.blue);
        els.statCoutSac = addStat(costStats, self._entryUnit === "kg" ? "Coût moyen / kg" : "Coût moyen / sac", self._entryUnit === "kg" ? "mdi:weight-kilogram" : "mdi:sack", COLORS.amber);
        els.statCoutAnnee = addStat(costStats, "Coût consommé", "mdi:cash-multiple", COLORS.purple);
        els.statCoutMaintenance = addStat(costStats, "Coût maintenance", "mdi:wrench", COLORS.maintenance);
        els.statCoutEntretien = addStat(costStats, "Coût entretien", "mdi:broom", COLORS.entretien);
        els.statCoutTotal = addStat(costStats, "Coût total saison", "mdi:cash-check", COLORS.green);
        els.statCoutMoisTotal = addStat(costStats, "Coût/mois total saison", "mdi:calendar-sync", COLORS.blue);
        card.appendChild(costStats);
      }

      if (cfg.show_actions) {
        var actionsWrap = document.createElement("div");
        els.actionsWrap = actionsWrap;
        card.appendChild(actionsWrap);

        var btnConso = document.createElement("button");
        btnConso.type = "button";
        btnConso.className = "type-conso";
        btnConso.appendChild(icon("mdi:fire"));
        btnConso.appendChild(document.createTextNode("Consommation"));
        var btnNettoyage = document.createElement("button");
        btnNettoyage.type = "button";
        btnNettoyage.className = "secondary type-nettoyage";
        btnNettoyage.appendChild(icon("mdi:spray-bottle"));
        btnNettoyage.appendChild(document.createTextNode("Nettoyage"));
        var btnAchat = document.createElement("button");
        btnAchat.type = "button";
        btnAchat.className = "secondary type-achat";
        btnAchat.appendChild(icon("mdi:cart-plus"));
        btnAchat.appendChild(document.createTextNode("Achat"));
        var btnQuick = null;
        if (self._entryUnit !== "kg") {
          btnQuick = document.createElement("button");
          btnQuick.type = "button";
          btnQuick.className = "type-conso";
                  var qty = self._defaultBagQty || 1;
        var qtyS = qty > 1 ? "s" : "";
        btnQuick.title = "Enregistrer " + qty + " sac" + qtyS + " consommé" + qtyS + " aujourd'hui";
        btnQuick.appendChild(icon("mdi:fire-alert"));
        var btnQuickLabel = document.createTextNode("+" + qty + " sac" + qtyS + " aujourd'hui");
        btnQuick.appendChild(btnQuickLabel);
        btnQuick._qtyLabelNode = btnQuickLabel;
          btnQuick.addEventListener("click", function () {
            if (!self._hass) return;
            var qty = self._defaultBagQty || 1;
            var qtyS = qty > 1 ? "s" : "";
            btnQuick.classList.remove("flash");
            void btnQuick.offsetWidth;
            btnQuick.classList.add("flash");
            setTimeout(function () { btnQuick.classList.remove("flash"); }, 450);
            btnQuick.disabled = true;
            var todayIsoStr = todayIso();
            var season = self._seasonForDate(todayIsoStr);
            self._applyOptimisticConsumption(qty, season, "bag", false, cfg.poele);
            self._hass
              .callService("suivi_stock_pellet", "log_consumption", { poele: cfg.poele || undefined,
                qty_bags: qty,
                unit: "bag",
                season: season,
              })
              .then(function () {
                self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
                self._seasonDataDirty = true;
                self._seasonsFetchedAt = 0;
                self._seasonsDirty = true;
                self._refreshSelectedSeason();
              })
              .catch(function (err) {
                alert("Impossible d'enregistrer : " + (err && err.message ? err.message : err));
                self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
                self._seasonDataDirty = true;
                self._refreshSelectedSeason();
              })
              .then(function () {
                btnQuick.disabled = false;
              });
          });
        }
        var btnMaintenance = document.createElement("button");
        btnMaintenance.type = "button";
        btnMaintenance.className = "secondary type-maintenance";
        btnMaintenance.appendChild(icon("mdi:wrench"));
        btnMaintenance.appendChild(document.createTextNode("Maintenance"));
        var btnEntretien = document.createElement("button");
        btnEntretien.type = "button";
        btnEntretien.className = "secondary type-entretien";
        btnEntretien.appendChild(icon("mdi:broom"));
        btnEntretien.appendChild(document.createTextNode("Entretien"));

        // Ligne 1 : Consommation, Nettoyage, +1 sac - toujours visible,
        // quel que soit show_secondary_actions.
        // Ligne 2 : Maintenance, Achat, Entretien - masquee entierement
        // quand show_secondary_actions est false (sans rien desactiver
        // ni perdre de donnees, juste cachee du DOM).
        var actionsRow1 = document.createElement("div");
        actionsRow1.className = "actions-row";
        var actionsRow2 = document.createElement("div");
        actionsRow2.className = "actions-row";

        actionsRow1.appendChild(btnConso);
        els.btnConso = btnConso;
        actionsRow1.appendChild(btnNettoyage);
        els.btnNettoyage = btnNettoyage;
        if (btnQuick) actionsRow1.appendChild(btnQuick);
        els.btnQuick = btnQuick;
        if (cfg.show_secondary_actions) {
          actionsRow2.appendChild(btnMaintenance);
          els.btnMaintenance = btnMaintenance;
          actionsRow2.appendChild(btnAchat);
          els.btnAchat = btnAchat;
          actionsRow2.appendChild(btnEntretien);
          els.btnEntretien = btnEntretien;
        }
        // Rappel de nettoyage : juste au-dessus des boutons. Sans la zone
        // d'actions (show_actions: false), il reste en haut de la carte.
        actionsWrap.appendChild(nettoyageReminder);
        actionsWrap.appendChild(actionsRow1);
        if (actionsRow2.children.length) {
          actionsWrap.appendChild(actionsRow2);
          els.actionsRow2 = actionsRow2;
        }

        var formConso = this._buildForm("consumption");
        var formNettoyage = this._buildCostForm("nettoyage");
        var formAchat = this._buildForm("purchase");
        var formMaintenance = this._buildCostForm("maintenance");
        var formEntretien = this._buildCostForm("entretien");
        actionsWrap.appendChild(formConso.el);
        els.consoSeasonSelect = formConso.seasonSelect;
        actionsWrap.appendChild(formNettoyage.el);
        els.nettoyageSeasonSelect = formNettoyage.seasonSelect;
        if (cfg.show_secondary_actions) {
          actionsWrap.appendChild(formAchat.el);
          actionsWrap.appendChild(formMaintenance.el);
          actionsWrap.appendChild(formEntretien.el);
          els.achatSeasonSelect = formAchat.seasonSelect;
          els.maintenanceSeasonSelect = formMaintenance.seasonSelect;
          els.entretienSeasonSelect = formEntretien.seasonSelect;
        }

        var csvRow = document.createElement("div");
csvRow.className = "actions-row";
actionsWrap.appendChild(csvRow);
if (cfg.show_csv_import) {
        // Historical CSV import: visible only to admins, with backend admin enforcement.
        var importBtn = document.createElement("button");
        importBtn.type = "button";
        importBtn.className = "secondary";
        importBtn.title = "Importe un historique d'achats et de consommations depuis un fichier CSV";
        importBtn.appendChild(icon("mdi:file-import"));
        importBtn.appendChild(document.createTextNode("Importer CSV"));
        var importInput = document.createElement("input");
        importInput.type = "file";
        importInput.accept = ".csv,text/csv";
        importInput.style.display = "none";
        actionsWrap.appendChild(importInput);
        csvRow.appendChild(importBtn);
        els.importBtn = importBtn;
        els.importInput = importInput;

        importBtn.addEventListener("click", function () {
          if (!self._hass || !self._hass.user || !self._hass.user.is_admin) {
            alert("L'import CSV est réservé aux administrateurs Home Assistant.");
            return;
          }
          importInput.value = "";
          importInput.click();
        });

        importInput.addEventListener("change", function () {
          var file = importInput.files && importInput.files[0];
          if (!file) return;
          var reader = new FileReader();
          reader.onload = function () {
            var bytes = reader.result;
            var utf8 = new TextDecoder("utf-8").decode(bytes);
            var content = (utf8.match(/\uFFFD/g) || []).length
              ? new TextDecoder("windows-1252").decode(bytes)
              : utf8;
            function pelletCsvCommit(skipDuplicates) {
              return self._hass.connection.sendMessagePromise({
                type: "suivi_stock_pellet/csv_import_commit",
                content: content,
                skip_duplicates: !!skipDuplicates
              }).then(function (result) {
                self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
                self._seasonDataDirty = true;
                self._seasonsFetchedAt = 0;
                self._seasonsDirty = true;
                self._refreshSelectedSeason();
                if (self._refreshSeasonsSummary) self._refreshSeasonsSummary();
                var doneMsg = "Import terminé : " + result.imported + " saisie(s).";
                if (result.skipped_duplicates) {
                  doneMsg += " (" + result.skipped_duplicates + " doublon(s) ignoré(s))";
                }
                alert(doneMsg);
              }).catch(function (err) {
                var msgText = String((err && err.message) || err || "");
                // HA peut livrer ce refus soit avec err.code === "duplicates"
                // (forme attendue), soit sans ce champ selon la version du
                // frontend - dans les deux cas le texte du backend contient
                // toujours "identique(s)", donc on se base dessus en
                // complement pour ne jamais rater ce cas precis.
                var isDuplicates = (err && err.code === "duplicates") || /identique/i.test(msgText);
                var isBlocked = (err && err.code === "duplicates_blocked") || /import refus/i.test(msgText);
                if (!isBlocked && !skipDuplicates && isDuplicates) {
                  var retry = window.confirm(
                    (msgText || "Des doublons ont été détectés.") +
                    "\n\nImporter quand même le reste, en ignorant ces doublons ?"
                  );
                if (retry) return pelletCsvCommit(true);
                }
                alert("Import CSV refusé : " + (msgText || String(err)));
              });
            }
            self._hass.connection.sendMessagePromise({
              type: "suivi_stock_pellet/csv_import_preview",
              content: content
            }).then(function (preview) {
            var summaryParts = [
                            "Saison : " + preview.season,
                            "Consommation : " + preview.consumption_bags + " sac(s)" + (preview.consumption_kg ? " + " + preview.consumption_kg + " kg" : ""),
                            "Achats : " + preview.purchase_bags + " sac(s)" + (preview.purchase_kg ? " + " + preview.purchase_kg + " kg" : "")
                          ];
                          if (preview.maintenance_count) summaryParts.push("Maintenance : " + preview.maintenance_count + " entrée(s)");
                          if (preview.entretien_count) summaryParts.push("Entretien : " + preview.entretien_count + " entrée(s)");
                          if (preview.nettoyage_count) summaryParts.push("Nettoyage : " + preview.nettoyage_count + " entrée(s)");
                          var ok = window.confirm(
                                          summaryParts.join("\n") + "\n\nImporter ces données ?"
                            
                          );
              if (!ok) return null;
              return pelletCsvCommit(false);
            }).catch(function (err) {
              alert("Import CSV refusé : " + ((err && err.message) || String(err)));
            });
          };
          reader.readAsArrayBuffer(file);
        });

        }

        if (cfg.show_csv_export) {
        var exportBtn = document.createElement("button");
        exportBtn.type = "button";
        exportBtn.className = "secondary";
        exportBtn.title = "Exporte le journal de la saison affichee en CSV";
        exportBtn.appendChild(icon("mdi:file-export"));
        exportBtn.appendChild(document.createTextNode("Exporter CSV"));
        csvRow.appendChild(exportBtn);
        els.exportBtn = exportBtn;
        exportBtn.addEventListener("click", function () {
          self._openExportDialog();
        });
        }

        var actionPairs = [
          { btn: btnConso, form: formConso },
          { btn: btnNettoyage, form: formNettoyage },
        ];
        if (cfg.show_secondary_actions) {
          actionPairs.push({ btn: btnMaintenance, form: formMaintenance });
          actionPairs.push({ btn: btnAchat, form: formAchat });
          actionPairs.push({ btn: btnEntretien, form: formEntretien });
        }
        function updateActionButtons() {
          actionPairs.forEach(function (pair) {
            if (pair.form.el.classList.contains("visible")) {
              pair.btn.classList.remove("secondary");
            } else {
              pair.btn.classList.add("secondary");
            }
          });
        }
        actionPairs.forEach(function (pair) {
          pair.btn.addEventListener("click", function () {
            var wasVisible = pair.form.el.classList.contains("visible");
            actionPairs.forEach(function (p) {
              if (p !== pair) p.form.el.classList.remove("visible");
            });
            pair.form.el.classList.toggle("visible", !wasVisible);
            updateActionButtons();
          });
        });

      }

      if (cfg.show_obligation) {
        var obligationSection = document.createElement("div");
        obligationSection.className = "obligation-section";
        card.appendChild(obligationSection);
        els.obligation = obligationSection;
      }

      var bottomWrap = document.createElement("div");
      bottomWrap.className = "card-bottom-collapsible";
      var BOTTOM_COLLAPSE_KEY = "suivi_stock_pellet_bottom_collapsed";
      var bottomInitiallyCollapsed = false;
      try {
        bottomInitiallyCollapsed = localStorage.getItem(BOTTOM_COLLAPSE_KEY) === "1";
      } catch (e) {}
      if (bottomInitiallyCollapsed) bottomWrap.classList.add("collapsed");

      if (cfg.show_monthly_chart) {
        var chartSection = document.createElement("div");
        chartSection.className = "chart-section";
        var chartTitle = document.createElement("div");
        chartTitle.className = "chart-title";
        chartTitle.appendChild(icon("mdi:chart-line"));
        chartTitle.appendChild(document.createTextNode("Évolution de la consommation"));
        var chart = document.createElement("div");
        chart.className = "chart-svg-wrap";
        var chartLegend = document.createElement("div");
        chartLegend.className = "chart-legend";

        var qtyBtn = document.createElement("button");
        qtyBtn.type = "button";
        qtyBtn.className = "chart-legend-item";
        var qtyDot = document.createElement("span");
        qtyDot.className = "chart-legend-dot";
        qtyBtn.appendChild(qtyDot);
        qtyBtn.appendChild(document.createTextNode(self._entryUnit === "kg" ? "Kg consommés" : "Sacs consommés"));

        var costBtn = document.createElement("button");
        costBtn.type = "button";
        costBtn.className = "chart-legend-item";
        var costDot = document.createElement("span");
        costDot.className = "chart-legend-dot amber";
        costBtn.appendChild(costDot);
        costBtn.appendChild(document.createTextNode(self._entryUnit === "kg" ? "Coût (€ / kg)" : "Coût (€)"));

        chartLegend.appendChild(qtyBtn);
        chartLegend.appendChild(costBtn);

        chartTitle.classList.add("collapsible");
        var bottomToggleIcon = icon(bottomInitiallyCollapsed ? "mdi:chevron-down" : "mdi:chevron-up");
        bottomToggleIcon.classList.add("chart-title-toggle");
        chartTitle.appendChild(bottomToggleIcon);
        chartTitle.addEventListener("click", function () {
          var collapsed = bottomWrap.classList.toggle("collapsed");
          bottomToggleIcon.setAttribute("icon", collapsed ? "mdi:chevron-down" : "mdi:chevron-up");
          try {
            localStorage.setItem(BOTTOM_COLLAPSE_KEY, collapsed ? "1" : "0");
          } catch (e) {}
        });

        chartSection.appendChild(chartTitle);
        card.appendChild(chartSection);
        bottomWrap.appendChild(chart);
        bottomWrap.appendChild(chartLegend);
        els.chart = chart;

      self._watchResize(chart, function () {
        if (self._lastChartData) {
          self._renderChart(self._lastChartData.entries, self._lastChartData.startMonth, self._lastChartData.avgPricePerBag);
        }
      });

        this._chartVisible = { qty: true, cost: true };

        var toggleSeries = function (key, btn) {
          self._chartVisible[key] = !self._chartVisible[key];
          btn.classList.toggle("inactive", !self._chartVisible[key]);
          if (self._lastChartData) {
            self._renderChart(
              self._lastChartData.entries,
              self._lastChartData.startMonth,
              self._lastChartData.avgPricePerBag
            );
          }
        };
        qtyBtn.addEventListener("click", function () {
          toggleSeries("qty", qtyBtn);
        });
        costBtn.addEventListener("click", function () {
          toggleSeries("cost", costBtn);
        });
      }

      card.appendChild(bottomWrap);

      var costTabDefs = [];
      if (cfg.show_price_chart) costTabDefs.push({ key: "price", label: "Prix moyen", icon: "mdi:cash-multiple" });
      if (cfg.show_maintenance_chart) costTabDefs.push({ key: "maintenance", label: "Maintenance", icon: "mdi:wrench" });
      if (cfg.show_entretien_chart) costTabDefs.push({ key: "entretien", label: "Entretien", icon: "mdi:broom" });
      if (cfg.show_achat_chart) costTabDefs.push({ key: "achat", label: "Achat", icon: "mdi:cart-plus" });
      if (cfg.show_cost_total_chart) costTabDefs.push({ key: "total", label: "Total", icon: "mdi:cash-check" });

      if (costTabDefs.length) {
        var costSection = document.createElement("div");
        costSection.className = "chart-section";

        var costTitle = document.createElement("div");
        costTitle.className = "chart-title";
        var costTitleIcon = icon(costTabDefs[0].icon);
        var costTitleText = document.createTextNode("");
        costTitle.appendChild(costTitleIcon);
        costTitle.appendChild(costTitleText);

        var costTabsBar = document.createElement("div");
        costTabsBar.className = "chart-tabs";
        var costTabButtons = {};
        costTabDefs.forEach(function (def) {
          var tabBtn = document.createElement("button");
          tabBtn.type = "button";
          tabBtn.className = "chart-tab";
          tabBtn.textContent = def.label;
          tabBtn.addEventListener("click", function () {
            self._activeCostTab = def.key;
            self._renderActiveCostChart();
          });
          costTabsBar.appendChild(tabBtn);
          costTabButtons[def.key] = tabBtn;
        });

        var costChart = document.createElement("div");
        costChart.className = "price-chart";

        costSection.appendChild(costTitle);
        costSection.appendChild(costTabsBar);
        costSection.appendChild(costChart);
        bottomWrap.appendChild(costSection);

        els.costTabDefs = costTabDefs;
        els.costTabButtons = costTabButtons;
        els.costTitleIcon = costTitleIcon;
        els.costTitleText = costTitleText;
        els.costChart = costChart;
        els.priceChart = costChart;
        els.priceTitle = costTitleText;

      self._watchResize(costChart, function () {
        self._renderActiveCostChart();
      });

        if (!this._activeCostTab || !costTabButtons[this._activeCostTab]) {
          this._activeCostTab = costTabDefs[0].key;
        }
      }

      if (cfg.show_history) {
        var history = document.createElement("div");
        history.className = "history";
        var historyTitle = document.createElement("div");
        historyTitle.className = "history-title";
        historyTitle.textContent = "Dernières saisies";
        var historyList = document.createElement("div");
        historyList.className = "history-list";
        history.appendChild(historyTitle);
        history.appendChild(historyList);
        bottomWrap.appendChild(history);
        els.historyList = historyList;
      }

      if (cfg.show_calendar) {
        var calSection = document.createElement("div");
        calSection.className = "chart-section";
        var calTitle = document.createElement("div");
        calTitle.className = "chart-title";
        calTitle.appendChild(icon("mdi:calendar-month-outline"));
        calTitle.appendChild(document.createTextNode("Calendrier des ajouts"));
        calSection.appendChild(calTitle);

        var calNav = document.createElement("div");
        calNav.className = "calendar-nav";
        var calPrevBtn = document.createElement("button");
        calPrevBtn.type = "button";
        calPrevBtn.className = "calendar-nav-btn";
        calPrevBtn.textContent = "\u2039";
        var calLabel = document.createElement("div");
        calLabel.className = "calendar-label";
        var calNextBtn = document.createElement("button");
        calNextBtn.type = "button";
        calNextBtn.className = "calendar-nav-btn";
        calNextBtn.textContent = "\u203a";
        calNav.appendChild(calPrevBtn);
        calNav.appendChild(calLabel);
        calNav.appendChild(calNextBtn);
        calSection.appendChild(calNav);

        var calGrid = document.createElement("div");
        calGrid.className = "calendar-grid";
        calSection.appendChild(calGrid);

        var calLegend = document.createElement("div");
        calLegend.className = "calendar-legend";
        var calLegendPurchase = document.createElement("span");
        calLegendPurchase.className = "calendar-legend-item";
        var calDotPurchase = document.createElement("span");
        calDotPurchase.className = "calendar-dot purchase";
        calLegendPurchase.appendChild(calDotPurchase);
        var calCountPurchase = document.createElement("span");
        calCountPurchase.className = "calendar-legend-count";
        calLegendPurchase.appendChild(calCountPurchase);
        calLegendPurchase.appendChild(document.createTextNode("Achat"));
        var calLegendConso = document.createElement("span");
        calLegendConso.className = "calendar-legend-item";
        var calDotConso = document.createElement("span");
        calDotConso.className = "calendar-dot consumption";
        calLegendConso.appendChild(calDotConso);
        var calCountConso = document.createElement("span");
        calCountConso.className = "calendar-legend-count";
        calLegendConso.appendChild(calCountConso);
        calLegendConso.appendChild(document.createTextNode("Consommation"));
        var calLegendMaintenance = document.createElement("span");
        calLegendMaintenance.className = "calendar-legend-item";
        var calDotMaintenance = document.createElement("span");
        calDotMaintenance.className = "calendar-dot maintenance";
        calLegendMaintenance.appendChild(calDotMaintenance);
        var calCountMaintenance = document.createElement("span");
        calCountMaintenance.className = "calendar-legend-count";
        calLegendMaintenance.appendChild(calCountMaintenance);
        calLegendMaintenance.appendChild(document.createTextNode("Maintenance"));
        var calLegendEntretien = document.createElement("span");
        calLegendEntretien.className = "calendar-legend-item";
        var calDotEntretien = document.createElement("span");
        calDotEntretien.className = "calendar-dot entretien";
        calLegendEntretien.appendChild(calDotEntretien);
        var calCountEntretien = document.createElement("span");
        calCountEntretien.className = "calendar-legend-count";
        calLegendEntretien.appendChild(calCountEntretien);
        calLegendEntretien.appendChild(document.createTextNode("Entretien"));
        var calLegendNettoyage = document.createElement("span");
        calLegendNettoyage.className = "calendar-legend-item";
        var calDotNettoyage = document.createElement("span");
        calDotNettoyage.className = "calendar-dot nettoyage";
        calLegendNettoyage.appendChild(calDotNettoyage);
        var calCountNettoyage = document.createElement("span");
        calCountNettoyage.className = "calendar-legend-count";
        calLegendNettoyage.appendChild(calCountNettoyage);
        calLegendNettoyage.appendChild(document.createTextNode("Nettoyage"));

        calLegend.appendChild(calLegendPurchase);
        calLegend.appendChild(calLegendConso);
        calLegend.appendChild(calLegendMaintenance);
        calLegend.appendChild(calLegendEntretien);
        calLegend.appendChild(calLegendNettoyage);
        calSection.appendChild(calLegend);

        bottomWrap.appendChild(calSection);
        els.calLabel = calLabel;
        els.calGrid = calGrid;
        els.calCountPurchase = calCountPurchase;
        els.calCountConso = calCountConso;
        els.calCountMaintenance = calCountMaintenance;
        els.calCountEntretien = calCountEntretien;
        els.calCountNettoyage = calCountNettoyage;

        calPrevBtn.addEventListener("click", function () {
          self._calendarMonth--;
          if (self._calendarMonth < 1) {
            self._calendarMonth = 12;
            self._calendarYear--;
          }
          self._renderCalendar();
        });
        calNextBtn.addEventListener("click", function () {
          self._calendarMonth++;
          if (self._calendarMonth > 12) {
            self._calendarMonth = 1;
            self._calendarYear++;
          }
          self._renderCalendar();
        });
      }

      this._els = els;
    }

    _watchResize(container, onResize) {
      if (!container || container.__pelletResizeObserved) return;
      container.__pelletResizeObserved = true;
      if (typeof ResizeObserver === "undefined") return;
      var lastW = 0;
      var debounceTimer = null;
      var ro = new ResizeObserver(function (entries) {
        var w = Math.round(entries[0].contentRect.width);
        if (w <= 0 || Math.abs(w - lastW) < 2) return;
        lastW = w;
        if (debounceTimer) clearTimeout(debounceTimer);
        debounceTimer = setTimeout(function () {
          debounceTimer = null;
          onResize();
        }, 250);
      });
      ro.observe(container);
    }

    _buildForm(kind) {
      var self = this;
      var el = document.createElement("div");
      el.className = "form";

      var row1 = document.createElement("div");
      row1.className = "form-row";

      var unitConfigNote = document.createElement("div");
      unitConfigNote.className = "unit-config-note";
      unitConfigNote.textContent = "Choix kg ou sacs à configurer dans l'éditeur de carte";
      el.appendChild(unitConfigNote);

      var qtyWrap = document.createElement("div");
      var qtyLabel = document.createElement("label");
      qtyLabel.textContent = self._entryUnit === "kg" ? "Quantité (kg)" : "Nombre de sacs";
      var qtyInput = document.createElement("input");
      qtyInput.type = "number";
      qtyInput.step = "0.1";
      qtyInput.min = "0.1";
      qtyInput.value = "1";
      qtyWrap.appendChild(qtyLabel);
      qtyWrap.appendChild(qtyInput);
      row1.appendChild(qtyWrap);

      var dateWrap = document.createElement("div");
      var dateLabel = document.createElement("label");
      dateLabel.textContent = "Date";
      var dateInput = document.createElement("input");
      dateInput.type = "date";
      dateInput.value = todayIso();
      dateWrap.appendChild(dateLabel);
      dateWrap.appendChild(dateInput);
      row1.appendChild(dateWrap);

      el.appendChild(row1);

      var priceInput = null;
      var totalPriceInput = null;
      if (kind === "purchase") {
        var priceWrap = document.createElement("div");
        var priceLabel = document.createElement("label");
        priceLabel.textContent = self._entryUnit === "kg" ? "Prix par kg (€, vide = prix moyen actuel)" : "Prix par sac (€, vide = prix moyen actuel)";
        priceInput = document.createElement("input");
        priceInput.type = "number";
        priceInput.step = "0.01";
        priceInput.min = "0";
        priceWrap.appendChild(priceLabel);
        priceWrap.appendChild(priceInput);
        el.appendChild(priceWrap);

        var totalPriceWrap = document.createElement("div");
        var totalPriceLabel = document.createElement("label");
        totalPriceLabel.textContent = "OU prix total du bon de livraison (€, remplace le prix par sac)";
        totalPriceInput = document.createElement("input");
        totalPriceInput.type = "number";
        totalPriceInput.step = "0.01";
        totalPriceInput.min = "0";
        totalPriceWrap.appendChild(totalPriceLabel);
        totalPriceWrap.appendChild(totalPriceInput);
        el.appendChild(totalPriceWrap);
      }

      var seasonWrap = document.createElement("div");
      var seasonLabel = document.createElement("label");
      seasonLabel.textContent =
        kind === "purchase"
          ? "Saison à incrémenter (achat compté sur cette saison)"
          : "Saison à décrémenter (consommation comptée sur cette saison)";
      var seasonInput = document.createElement("select");
      seasonWrap.appendChild(seasonLabel);
      seasonWrap.appendChild(seasonInput);
      el.appendChild(seasonWrap);

      // Le selecteur de poele n'existe que pour la consommation (jamais
      // l'achat : le stock reste unique et partage entre tous les
      // poeles) et reste masque tant que moins de 2 poeles ne sont
      // configures.
      var poeleWrap = null;
      var poeleInput = null;
      if (kind === "consumption") {
        poeleWrap = document.createElement("div");
        poeleWrap.style.display = "none";
        var poeleLabel = document.createElement("label");
        poeleLabel.textContent = "Poêle (facultatif)";
        poeleInput = document.createElement("select");
        poeleWrap.appendChild(poeleLabel);
        poeleWrap.appendChild(poeleInput);
        el.appendChild(poeleWrap);
        self._poeleFormFields = self._poeleFormFields || [];
        self._poeleFormFields.push({ wrap: poeleWrap, select: poeleInput });
      }

      self._populateFormSeasonSelect(seasonInput, dateInput.value);
      dateInput.addEventListener("change", function () {
        self._populateFormSeasonSelect(seasonInput, dateInput.value);
      });
      var refreshSeasonOptions = function () {
        self._populateFormSeasonSelect(seasonInput, dateInput.value);
      };
      seasonInput.addEventListener("focus", refreshSeasonOptions);
      seasonInput.addEventListener("mousedown", refreshSeasonOptions);

      var formActions = document.createElement("div");
      formActions.className = "form-actions";
      var submitBtn = document.createElement("button");
      submitBtn.type = "button";
      submitBtn.textContent =
        kind === "purchase" ? "Enregistrer l'achat" : "Enregistrer la consommation";
      formActions.appendChild(submitBtn);
      el.appendChild(formActions);

      submitBtn.addEventListener("click", function () {
        var qty = parseFloat(qtyInput.value);
        if (!qty || qty < 0) return;
        var formSeason = seasonInput.value;
        if (!formSeason) {
          alert("Choisis d'abord la saison a laquelle cet achat/cette consommation doit etre rattache(e).");
          return;
        }
        var seasonMatchesDisplayed = formSeason === self._season;
        if (
          kind !== "purchase" &&
          seasonMatchesDisplayed &&
          self._currentStockBags !== undefined &&
          self._currentStockBags <= 0
        ) {
          alert("Stock à 0 : impossible d'enregistrer une consommation.");
          return;
        }
        var data = { date: dateInput.value, season: formSeason || self._seasonForDate(dateInput.value), unit: self._entryUnit };
        if (self._entryUnit === "kg") data.qty_kg = qty; else data.qty_bags = qty;
        if (kind === "consumption" && poeleInput && poeleInput.value) data.poele = poeleInput.value;
        if (kind === "purchase") {
          if (totalPriceInput && totalPriceInput.value) {
            data.price_eur = parseFloat(totalPriceInput.value);
          } else if (priceInput.value) {
            data.price_eur = parseFloat(priceInput.value) * qty;
          } else if (seasonMatchesDisplayed && self._currentAvgPricePerBag) {
            data.price_eur = self._entryUnit === "kg"
              ? (self._currentAvgPricePerBag / (self._bagWeight || 15)) * qty
              : self._currentAvgPricePerBag * qty;
          }
        }
        var service = kind === "purchase" ? "log_purchase" : "log_consumption";
        // The service call is async and can be rejected by the backend
        // (stock insuffisant, saison invalide, etc.) - it used to be
        // fired without waiting for the result, so the form closed and
        // reset itself unconditionally a moment later regardless of
        // whether the write actually succeeded. A failed submission
        // then looked exactly like a successful one from the user's
        // side, with no indication anything went wrong.
        submitBtn.disabled = true;
        self._hass
          .callService("suivi_stock_pellet", service, data)
          .then(function () {
            self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
            self._seasonDataDirty = true;
            self._seasonsFetchedAt = 0;
            self._seasonsDirty = true;
            el.classList.remove("visible");
            qtyInput.value = "1";
            dateInput.value = todayIso();
            if (priceInput) priceInput.value = "";
            if (totalPriceInput) totalPriceInput.value = "";
            self._populateFormSeasonSelect(seasonInput, dateInput.value);
          })
          .catch(function (err) {
            alert(
              "Échec de l'enregistrement : " +
                ((err && err.message) || String(err))
            );
          })
          .finally(function () {
            submitBtn.disabled = false;
          });
      });

      return { el: el, seasonSelect: seasonInput, poeleSelect: poeleInput };
    }

    _buildCostForm(kind) {
      // kind: "maintenance", "entretien" ou "nettoyage". Formulaire jumeau
      // de _buildForm mais sans quantite/unite : ces saisies n interviennent
      // jamais dans le calcul du stock de granules. maintenance/entretien
      // portent un cout obligatoire ; nettoyage est un evenement pur (date +
      // note facultative), sans aucun champ cout - voir ENTRY_TYPE_NETTOYAGE
      // cote backend : il ne doit jamais affecter stock/consommation/cout.
      var self = this;
      var hasCost = kind !== "nettoyage";
      var el = document.createElement("div");
      el.className = "form";

      var row1 = document.createElement("div");
      row1.className = "form-row";

      var priceInput = null;
      if (hasCost) {
        var priceWrap = document.createElement("div");
        var priceLabel = document.createElement("label");
        priceLabel.textContent = "Coût (€)";
        priceInput = document.createElement("input");
        priceInput.type = "number";
        priceInput.step = "0.01";
        priceInput.min = "0";
        priceWrap.appendChild(priceLabel);
        priceWrap.appendChild(priceInput);
        row1.appendChild(priceWrap);
      }

      var dateWrap = document.createElement("div");
      var dateLabel = document.createElement("label");
      dateLabel.textContent = "Date";
      var dateInput = document.createElement("input");
      dateInput.type = "date";
      dateInput.value = todayIso();
      dateWrap.appendChild(dateLabel);
      dateWrap.appendChild(dateInput);
      row1.appendChild(dateWrap);

      el.appendChild(row1);

      var noteWrap = document.createElement("div");
      var noteLabel = document.createElement("label");
      noteLabel.textContent = kind === "nettoyage"
        ? "Note (facultatif, ex. : dépoussiérage, vidage cendrier, ramonage conduit...)"
        : "Note (facultatif, ex. : ramonage, remplacement joint...)";
      var noteInput = document.createElement("input");
      noteInput.type = "text";
      noteWrap.appendChild(noteLabel);
      noteWrap.appendChild(noteInput);
      el.appendChild(noteWrap);

      var seasonWrap = document.createElement("div");
      var seasonLabel = document.createElement("label");
      seasonLabel.textContent = "Saison à incrémenter";
      var seasonInput = document.createElement("select");
      seasonWrap.appendChild(seasonLabel);
      seasonWrap.appendChild(seasonInput);
      el.appendChild(seasonWrap);

      // Poele facultatif pour maintenance/entretien/nettoyage (jamais
      // achat : le stock reste unique et partage entre tous les poeles) ;
      // masque tant que moins de 2 poeles ne sont configures.
      var poeleWrap = null;
      var poeleInput = null;
      {
        poeleWrap = document.createElement("div");
        poeleWrap.style.display = "none";
        var poeleLabel = document.createElement("label");
        poeleLabel.textContent = "Poêle (facultatif)";
        poeleInput = document.createElement("select");
        poeleWrap.appendChild(poeleLabel);
        poeleWrap.appendChild(poeleInput);
        el.appendChild(poeleWrap);
        self._poeleFormFields = self._poeleFormFields || [];
        self._poeleFormFields.push({ wrap: poeleWrap, select: poeleInput });
      }

      self._populateFormSeasonSelect(seasonInput, dateInput.value);
      dateInput.addEventListener("change", function () {
        self._populateFormSeasonSelect(seasonInput, dateInput.value);
      });
      var refreshSeasonOptions = function () {
        self._populateFormSeasonSelect(seasonInput, dateInput.value);
      };
      seasonInput.addEventListener("focus", refreshSeasonOptions);
      seasonInput.addEventListener("mousedown", refreshSeasonOptions);

      var formActions = document.createElement("div");
      formActions.className = "form-actions";
      var submitBtn = document.createElement("button");
      submitBtn.type = "button";
      submitBtn.textContent = kind === "maintenance"
        ? "Enregistrer la maintenance"
        : kind === "entretien"
          ? "Enregistrer l entretien"
          : "Enregistrer le nettoyage";
      formActions.appendChild(submitBtn);
      el.appendChild(formActions);

      submitBtn.addEventListener("click", function () {
        var price = null;
        if (hasCost) {
          price = parseFloat(priceInput.value);
          if (isNaN(price) || price < 0) {
            alert("Indique un coût valide (0 ou plus).");
            return;
          }
        }
        var formSeason = seasonInput.value;
        if (!formSeason) {
          alert("Choisis d abord la saison a laquelle cette saisie doit etre rattachee.");
          return;
        }
        var data = { date: dateInput.value, season: formSeason };
        if (hasCost) data.price_eur = price;
        if (noteInput.value) data.note = noteInput.value;
        if (poeleInput && poeleInput.value) data.poele = poeleInput.value;
        var service = kind === "maintenance"
          ? "log_maintenance"
          : kind === "entretien"
            ? "log_entretien"
            : "log_nettoyage";
        submitBtn.disabled = true;
        self._hass
          .callService("suivi_stock_pellet", service, data)
          .then(function () {
            self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
            self._seasonDataDirty = true;
            self._seasonsFetchedAt = 0;
            self._seasonsDirty = true;
            el.classList.remove("visible");
            if (priceInput) priceInput.value = "";
            noteInput.value = "";
            dateInput.value = todayIso();
            self._populateFormSeasonSelect(seasonInput, dateInput.value);
            self._refreshSelectedSeason();
            if (self._refreshSeasonsSummary) self._refreshSeasonsSummary();
          })
          .catch(function (err) {
            alert("Échec de l enregistrement : " + ((err && err.message) || String(err)));
          })
          .finally(function () {
            submitBtn.disabled = false;
          });
      });

      return { el: el, seasonSelect: seasonInput, poeleSelect: poeleInput };
      }

      _openExportDialog() {
        var self = this;
        if (!this._exportDialogEl || !this.contains(this._exportDialogEl)) {
          var backdrop = document.createElement("div");
          backdrop.className = "pellet-dialog-backdrop hidden";
          var dialog = document.createElement("div");
          dialog.className = "pellet-dialog";
          backdrop.appendChild(dialog);
          backdrop.addEventListener("click", function (ev) {
            if (ev.target === backdrop) backdrop.classList.add("hidden");
          });

          var title = document.createElement("h3");
          title.textContent = "Exporter en CSV";
          dialog.appendChild(title);

          var seasonsTitle = document.createElement("div");
          seasonsTitle.className = "pellet-dialog-group-title";
          seasonsTitle.textContent = "Saisons";
          dialog.appendChild(seasonsTitle);
          var seasonsWrap = document.createElement("div");
          dialog.appendChild(seasonsWrap);

          var typesTitle = document.createElement("div");
          typesTitle.className = "pellet-dialog-group-title";
          typesTitle.textContent = "Categories";
          dialog.appendChild(typesTitle);
          var typesWrap = document.createElement("div");
          var TYPE_DEFS = [
            { value: "purchase", label: "Achat" },
            { value: "consumption", label: "Consommation" },
            { value: "maintenance", label: "Maintenance" },
            { value: "entretien", label: "Entretien" },
            { value: "nettoyage", label: "Nettoyage" }
          ];
          var typeChecks = {};
          TYPE_DEFS.forEach(function (def) {
            var row = document.createElement("label");
            row.className = "pellet-dialog-check-row";
            var cb = document.createElement("input");
            cb.type = "checkbox";
            cb.checked = true;
            cb.value = def.value;
            row.appendChild(cb);
            row.appendChild(document.createTextNode(def.label));
            typesWrap.appendChild(row);
            typeChecks[def.value] = cb;
          });
          dialog.appendChild(typesWrap);

          var poelesTitle = document.createElement("div");
          poelesTitle.className = "pellet-dialog-group-title";
          poelesTitle.textContent = "Po\u00eales";
          poelesTitle.style.display = "none";
          dialog.appendChild(poelesTitle);
          var poelesWrap = document.createElement("div");
          poelesWrap.style.display = "none";
          dialog.appendChild(poelesWrap);
          this._exportDialogPoelesTitle = poelesTitle;
          this._exportDialogPoelesWrap = poelesWrap;

          var actions = document.createElement("div");
          actions.className = "pellet-dialog-actions";
          var cancelBtn = document.createElement("button");
          cancelBtn.type = "button";
          cancelBtn.className = "secondary";
          cancelBtn.textContent = "Annuler";
          cancelBtn.addEventListener("click", function () { backdrop.classList.add("hidden"); });
          var confirmBtn = document.createElement("button");
          confirmBtn.type = "button";
          confirmBtn.className = "primary";
          confirmBtn.textContent = "Exporter";
          actions.appendChild(cancelBtn);
          actions.appendChild(confirmBtn);
          dialog.appendChild(actions);

          this.appendChild(backdrop);
          this._exportDialogEl = backdrop;
          this._exportDialogSeasonsWrap = seasonsWrap;
          this._exportDialogTypeChecks = typeChecks;
          this._exportDialogConfirmBtn = confirmBtn;
        }

        var seasonsWrap = this._exportDialogSeasonsWrap;
        seasonsWrap.innerHTML = "";
        var seasonChecks = {};
        var known = (this._knownSeasons || []).slice();
        if (this._season && known.indexOf(this._season) === -1) known.push(this._season);
        known.sort();
        if (!known.length) known = [this._season || this._currentSeason].filter(Boolean);
        known.forEach(function (s) {
          var row = document.createElement("label");
          row.className = "pellet-dialog-check-row";
          var cb = document.createElement("input");
          cb.type = "checkbox";
          cb.checked = true;
          cb.value = s;
          row.appendChild(cb);
          row.appendChild(document.createTextNode(s));
          seasonsWrap.appendChild(row);
          seasonChecks[s] = cb;
        });
        this._exportDialogSeasonChecks = seasonChecks;

        var poelesWrap = this._exportDialogPoelesWrap;
        var poelesTitle = this._exportDialogPoelesTitle;
        var poeleChecks = {};
        if (poelesWrap && poelesTitle) {
          poelesWrap.innerHTML = "";
          var knownPoeles = (this._poeles || []).filter(Boolean);
          if (knownPoeles.length >= 2) {
            poelesTitle.style.display = "";
            poelesWrap.style.display = "";
            knownPoeles.forEach(function (p) {
              var row = document.createElement("label");
              row.className = "pellet-dialog-check-row";
              var cb = document.createElement("input");
              cb.type = "checkbox";
              cb.checked = true;
              cb.value = p;
              row.appendChild(cb);
              row.appendChild(document.createTextNode(p));
              poelesWrap.appendChild(row);
              poeleChecks[p] = cb;
            });
          } else {
            poelesTitle.style.display = "none";
            poelesWrap.style.display = "none";
          }
        }
        this._exportDialogPoeleChecks = poeleChecks;

        this._exportDialogConfirmBtn.onclick = function () {
          var seasons = Object.keys(seasonChecks).filter(function (s) { return seasonChecks[s].checked; });
          var types = Object.keys(self._exportDialogTypeChecks).filter(function (t) { return self._exportDialogTypeChecks[t].checked; });
          if (!seasons.length) { alert("Selectionne au moins une saison."); return; }
          if (!types.length) { alert("Selectionne au moins une categorie."); return; }
          var poeleChecksNow = self._exportDialogPoeleChecks || {};
          var allPoelesNow = Object.keys(poeleChecksNow);
          var selectedPoeles = allPoelesNow.filter(function (p) { return poeleChecksNow[p].checked; });
          if (allPoelesNow.length >= 2 && !selectedPoeles.length) { alert("Selectionne au moins un poele."); return; }
          if (seasons.length > 1) {
                      var ok = window.confirm(
                                  "Vous avez coche " + seasons.length + " saisons : le fichier genere ne pourra pas etre reimporte tel quel (l'import ne traite qu'une seule saison a la fois).\n\nExporter quand meme ?"
                                  );
                      if (!ok) return;
          }
          self._exportDialogConfirmBtn.disabled = true;
          var calls = seasons.map(function (season) {
            return self._hass.connection.sendMessagePromise({
              type: "call_service", domain: "suivi_stock_pellet", service: "export_csv",
              service_data: { season: season, types: types }, return_response: true
            }).then(function (result) {
              var csv = result && result.response && result.response.csv;
              return csv || "";
            }).catch(function () { return ""; });
          });
          Promise.all(calls).then(function (csvParts) {
            self._exportDialogConfirmBtn.disabled = false;
            var header = null;
            var lines = [];
            csvParts.forEach(function (csv) {
              if (!csv) return;
              var rows = csv.split(/\r?\n/).filter(function (l) { return l.length; });
              if (!rows.length) return;
              if (header === null) { header = rows[0]; }
              lines = lines.concat(rows.slice(1));
            });
                        if (allPoelesNow.length >= 2 && selectedPoeles.length < allPoelesNow.length) {
              var splitCsvLine = function (line) {
                var fields = [];
                var cur = "";
                var inQuotes = false;
                for (var i = 0; i < line.length; i++) {
                  var c = line[i];
                  if (inQuotes) {
                    if (c === '"') {
                      if (line[i + 1] === '"') { cur += '"'; i++; }
                      else { inQuotes = false; }
                    } else { cur += c; }
                  } else {
                    if (c === '"') { inQuotes = true; }
                    else if (c === ";") { fields.push(cur); cur = ""; }
                    else { cur += c; }
                  }
                }
                fields.push(cur);
                return fields;
              };
              lines = lines.filter(function (line) {
                var fields = splitCsvLine(line);
                var typeLabel = fields[2] || "";
                var poeleField = fields[fields.length - 1] || "";
                if (typeLabel === "Achat") return true;
                return poeleField && selectedPoeles.indexOf(poeleField) !== -1;
              });
            }
if (header === null || !lines.length) {
              alert("Aucune donnee a exporter.");
              return;
            }
            var csv = [header].concat(lines).join("\r\n");
            var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
            var url = URL.createObjectURL(blob);
            var a = document.createElement("a");
            a.href = url;
                        var poeleSuffix = "";
            if (allPoelesNow.length >= 2 && selectedPoeles.length < allPoelesNow.length) {
              poeleSuffix = "_" + selectedPoeles.join("-").replace(/[^a-zA-Z0-9_\-]/g, "_");
            }
            a.download = "suivi_stock_pellet_" + (seasons.length === 1 ? seasons[0] : "export") + poeleSuffix + ".csv";
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
            self._exportDialogEl.classList.add("hidden");
          });
        };

        this._exportDialogEl.classList.remove("hidden");
      }

      _render() {
      if (!this._els) return;
      var hass = this._hass;
      var els = this._els;
      var cfg = this._config || DEFAULT_CONFIG;

      var stockId = findEntity(hass, KEYS.stock);
      var energieId = findEntity(hass, KEYS.consomme_kwh);

      if (!stockId) {
        els.stock.textContent = "Intégration non configurée";
        return;
      }

      var stockAttrs = hass.states[stockId].attributes || {};
      this._currentSeason = stockAttrs.saison || "";
      this._refreshObligations();
      this._refreshNettoyageReminder();
      this._bagWeight = stockAttrs.poids_sac_kg || 15;
      this._defaultBagQty = stockAttrs.default_bag_qty || 1;
      if (els.btnQuick && els.btnQuick._qtyLabelNode) {
        var qtyNow = this._defaultBagQty;
        var qtyNowS = qtyNow > 1 ? "s" : "";
        els.btnQuick._qtyLabelNode.textContent = "+" + qtyNow + " sac" + qtyNowS + " aujourd'hui";
        els.btnQuick.title = "Enregistrer " + qtyNow + " sac" + qtyNowS + " consommé" + qtyNowS + " aujourd'hui";
      }
      this._calorificValue =
        (energieId &&
          hass.states[energieId].attributes &&
          hass.states[energieId].attributes.pouvoir_calorifique_kwh_par_kg) ||
        4.8;

      if (!this._season) {
        this._season = this._currentSeason;
      }

      this._refreshSelectedSeason();
      if (cfg.show_price_chart || cfg.show_maintenance_chart || cfg.show_entretien_chart) {
        this._refreshSeasonsSummary();
      }
      if (cfg.show_comparison) {
        this._refreshComparison();
      }
    }

    _seasonForDate(dateStr) {
      // Mirrors journal.py's season_for_date(): the season a given
      // calendar date belongs to, independent of whichever season is
      // currently displayed in the selector. Used so achat/consommation
      // defaults (price fallback, stock guard) are only applied when the
      // form's own date actually falls in the displayed season - never
      // borrowed from a different, currently-viewed season.
      var parts = String(dateStr || "").split("-");
      var year = parseInt(parts[0], 10);
      var month = parseInt(parts[1], 10);
      var startMonth = this._startMonth || 9;
      if (!year || !month) return this._season;
      return month >= startMonth ? year + "-" + (year + 1) : (year - 1) + "-" + year;
    }

    _applyOptimisticConsumption(qty, season, unit, fromBroadcast, poele) { if (!this.__pelletOptimisticBound) { this.__pelletOptimisticBound = true; var self2 = this; window.addEventListener("suivi-stock-pellet-optimistic", function (e) { if (!e.detail || e.detail.source === self2) return; if (e.detail.season !== self2._season) return; var cfg2 = self2._config || DEFAULT_CONFIG; if (cfg2.poele && e.detail.poele !== cfg2.poele) return; self2._applyOptimisticConsumption(e.detail.qty, e.detail.season, e.detail.unit, true, e.detail.poele); }); } if (!fromBroadcast) { window.dispatchEvent(new CustomEvent("suivi-stock-pellet-optimistic", { detail: { source: this, season: season, qty: qty, unit: unit, poele: poele } })); }
      // Fait avancer immediatement l'affichage local (tuiles + stock)
      // pendant que le callService est en vol, pour que le bouton
      // "+1 sac aujourd'hui" paraisse instantane. _applySeasonData (issue
      // de la vraie reponse websocket) ecrase de toute facon ces valeurs
      // juste apres avec les chiffres definitifs, donc la seule
      // consequence d'un echec du service est un bref retour en arriere
      // visuel une fois l'erreur remontee (voir le .catch ci-dessus qui
      // force un refresh).
      var els = this._els;
      var cfg = this._config || DEFAULT_CONFIG;
      if (!els || season !== this._season) return;
      var bagWeight = this._bagWeight || 15;
      var calorificValue = this._calorificValue || 4.8;
      var qtyBags = unit === "kg" ? qty / bagWeight : qty;

      if (typeof this._currentStockBags === "number") {
        this._currentStockBags = Math.max(0, this._currentStockBags - qtyBags);
        if (els.stock) els.stock.textContent = this._entryUnit === "kg" ? fmt(this._currentStockBags * bagWeight, 1) + " kg" : fmt(this._currentStockBags, 1) + " sac(s)";
        if (els.stockSub) els.stockSub.textContent = this._entryUnit === "kg" ? "" : fmt(this._currentStockBags * bagWeight, 0) + " kg restant(s)";
        if (els.btnConso) els.btnConso.disabled = this._currentStockBags <= 0;
      }

            if (typeof this._currentConsumedBags === "number") { this._currentConsumedBags += qtyBags; } var newConsumed = this._currentConsumedBags; if (cfg.show_stats && els.statConsomme && typeof newConsumed === "number") { els.statConsomme.textContent = this._entryUnit === "kg" ? fmt(newConsumed * bagWeight, 1) + " kg" : fmt(newConsumed, 1) + " sac(s)"; if (els.statEnergie) { els.statEnergie.textContent = fmt(newConsumed * bagWeight * calorificValue, 1) + " kWh"; } }  
    }

    _populateFormSeasonSelect(select, dateStr) {
      var startMonth = this._startMonth || 9;
      var inferred = this._seasonForDate(dateStr);
      var known = this._knownSeasons || [];
      var years = [];
      var now = new Date();
      var currentYear = now.getFullYear();
      var currentMonth = now.getMonth() + 1;
      var currentSeasonStartYear =
        currentMonth >= startMonth ? currentYear : currentYear - 1;
      [-1, 0, 1].forEach(function (offset) {
        var y = currentSeasonStartYear + offset;
        years.push(y + "-" + (y + 1));
      });
      if (inferred && years.indexOf(inferred) === -1) {
        years.push(inferred);
      }
      known.forEach(function (s) {
        if (years.indexOf(s) === -1) years.push(s);
      });
      years.sort();
      var previousValue = select.value;
      select.innerHTML = "";
      var placeholderOpt = document.createElement("option");
      placeholderOpt.value = "";
      placeholderOpt.textContent = "Choisir saison";
      placeholderOpt.disabled = true;
      select.appendChild(placeholderOpt);
      years.forEach(function (s) {
        var opt = document.createElement("option");
        opt.value = s;
        opt.textContent = s;
        select.appendChild(opt);
      });
      // "Choisir saison" est un placeholder desactive une fois
      // quitte : impossible de revenir dessus par erreur. Contrairement
      // a l'ancienne option "Auto", il ne selectionne jamais une saison
      // implicitement - la saisie reste bloquee (voir le controle au
      // clic sur le bouton "Enregistrer") tant que l'utilisateur n'a
      // pas choisi une vraie saison lui-meme (cas reel : achat le
      // 16/07 laisse sur "Auto", classe silencieusement dans
      // l'ancienne saison au lieu de la suivante).
      select.value =
        previousValue && years.indexOf(previousValue) !== -1 ? previousValue : "";
    }

    _refreshSelectedSeason() {
      var self = this;
      if (!this._hass || !this._hass.connection || !this._season) return;
      var season = this._season;
      var now = Date.now();
      if (this._seasonDataPending) {
        this._seasonDataDirty = true;
        return;
      }
      if (
        !this._seasonDataDirty &&
        this._seasonDataFetchedFor === season &&
        this._seasonDataFetchedAt &&
        now - this._seasonDataFetchedAt < 15000
      ) {
        return;
      }
      this._seasonDataDirty = false;
      this._seasonDataPending = true;
      this._hass.connection
        .sendMessagePromise({ type: "suivi_stock_pellet/journal", season: season })
        .then(function (result) {
          self._seasonDataPending = false;
          self._seasonDataFetchedFor = season;
          self._seasonDataFetchedAt = Date.now();
          self._applySeasonData(result);
          self._refreshPoeleData();
          if (self._seasonDataDirty) {
            self._seasonDataDirty = false;
            self._refreshSelectedSeason();
          }
        })
        .catch(function () {
          self._seasonDataPending = false;
        });
    }

    _refreshNettoyageReminder(force) {
      // Badge "nettoyage a prevoir" : lecture seule via une commande
      // WebSocket dediee. Reponse vide tant que le rappel est desactive.
      var self = this;
      if (!this._els || !this._els.nettoyageReminder) return;
      if (!this._hass || !this._hass.connection) return;
      if (this._nettoyagePending && !force) return;
      var now = Date.now();
      if (!force && this._nettoyageFetchedAt && now - this._nettoyageFetchedAt < 30000) return;
      this._nettoyagePending = true;
      var msg = { type: "suivi_stock_pellet/nettoyage_reminder" };
      if (this._entryId) msg.entry_id = this._entryId;
      this._hass.connection
        .sendMessagePromise(msg)
        .then(function (result) {
          self._nettoyagePending = false;
          self._nettoyageFetchedAt = Date.now();
          self._renderNettoyageReminder((result && result.statuses) || []);
        })
        .catch(function () {
          self._nettoyagePending = false;
        });
    }

    _renderNettoyageReminder(list) {
      var host = this._els && this._els.nettoyageReminder;
      if (!host) return;
      while (host.firstChild) host.removeChild(host.firstChild);
      var due = (list || []).filter(function (st) { return st && st.due; });
      host.classList.toggle("visible", due.length > 0);
      due.forEach(function (st) {
        var badge = document.createElement("div");
        badge.className = "nettoyage-reminder-badge";
        var icon = document.createElement("ha-icon");
        icon.setAttribute("icon", "mdi:broom");
        var text = document.createElement("span");
        var who = st.poele ? " (" + st.poele + ")" : "";
        var since = st.reason === "bags"
          ? Number(st.bags_since) + " sac(s) brûlé(s) depuis le dernier nettoyage"
          : Number(st.days_since) + " jour(s) depuis le dernier nettoyage";
        text.textContent = "Nettoyage du poêle" + who + " à prévoir : " + since;
        badge.appendChild(icon);
        badge.appendChild(text);
        host.appendChild(badge);
      });
    }

    _refreshObligations(force) {
      // Section "Obligation annuelle" : dates saisies a la main (hors
      // journal) lues via une commande WebSocket dediee. Aucune donnee du
      // journal n'est lue ni modifiee ici.
      var self = this;
      if (!this._els || !this._els.obligation) return;
      if (!this._hass || !this._hass.connection) return;
      var now = Date.now();
      if (this._obligationPending) return;
      if (!force && this._obligationFetchedAt && now - this._obligationFetchedAt < 60000) return;
      this._obligationPending = true;
      var msg = { type: "suivi_stock_pellet/obligations" };
      if (this._entryId) msg.entry_id = this._entryId;
      this._hass.connection
        .sendMessagePromise(msg)
        .then(function (result) {
          self._obligationPending = false;
          self._obligationFetchedAt = Date.now();
          // Un rafraichissement automatique ne doit pas fermer un
          // formulaire en cours de saisie.
          if (!force && self._els.obligation.querySelector(".obligation-edit.visible")) return;
          self._renderObligations(result || {});
        })
        .catch(function () {
          self._obligationPending = false;
        });
    }

    _renderObligations(result) {
      var self = this;
      var cfg = this._config || DEFAULT_CONFIG;
      var host = this._els.obligation;
      var poeles = result.poeles || [];
      var rows = result.rows || [];
      this._obligationRows = rows;
      if (cfg.poele && poeles.length >= 2) {
        rows = rows.filter(function (r) { return r.poele === cfg.poele; });
      }
      var stateColors = { ok: COLORS.green, soon: COLORS.amber, overdue: COLORS.red };
      var NEUTRAL = "158, 158, 158";
      function fmt(iso) {
        if (!iso) return "";
        var p = iso.split("-");
        return p[2] + "/" + p[1] + "/" + p[0];
      }
      function legend(row) {
        if (!row.date) return "Non renseigné";
        var d = row.days_left;
        if (d > 1) return "dans " + d + " jours";
        if (d === 1) return "demain";
        if (d === 0) return "échéance aujourd'hui";
        return "dépassée de " + (-d) + (d === -1 ? " jour" : " jours");
      }
      host.innerHTML = "";
      var title = document.createElement("div");
      title.className = "obligation-title";
      title.appendChild(icon("mdi:calendar-check"));
      var titleText = document.createElement("span");
      titleText.textContent = "Obligation annuelle";
      title.appendChild(titleText);
      var chevron = icon("mdi:chevron-up");
      chevron.className = "obligation-chevron";
      title.appendChild(chevron);
      host.appendChild(title);

      // Clic sur le titre : masque / affiche la partie "Obligation annuelle".
      // Le choix est memorise par navigateur (comme le bas de la carte).
      var OBLIGATION_COLLAPSE_KEY = "suivi_stock_pellet_obligation_collapsed";
      if (this._obligationCollapsed === undefined) {
        try {
          this._obligationCollapsed = localStorage.getItem(OBLIGATION_COLLAPSE_KEY) === "1";
        } catch (e) {
          this._obligationCollapsed = false;
        }
      }
      var body = document.createElement("div");
      body.className = "obligation-body";
      function applyCollapse() {
        body.classList.toggle("collapsed", !!self._obligationCollapsed);
        chevron.setAttribute("icon", self._obligationCollapsed ? "mdi:chevron-down" : "mdi:chevron-up");
        title.setAttribute("aria-expanded", self._obligationCollapsed ? "false" : "true");
      }
      function toggleSection() {
        self._obligationCollapsed = !self._obligationCollapsed;
        applyCollapse();
        try {
          localStorage.setItem(OBLIGATION_COLLAPSE_KEY, self._obligationCollapsed ? "1" : "0");
        } catch (e) { /* stockage indisponible : l'etat reste en memoire */ }
      }
      title.setAttribute("role", "button");
      title.tabIndex = 0;
      title.addEventListener("click", toggleSection);
      title.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); toggleSection(); }
      });
      applyCollapse();
      host.appendChild(body);

      var lastPoele = null;
      rows.forEach(function (row) {
        if (poeles.length >= 2 && !cfg.poele && row.poele !== lastPoele) {
          var head = document.createElement("div");
          head.className = "obligation-poele";
          head.textContent = row.poele;
          body.appendChild(head);
        }
        lastPoele = row.poele;

        var color = (row.state && stateColors[row.state]) || NEUTRAL;
        var line = document.createElement("div");
        line.className = "stats obligation-row";

        var left = document.createElement("div");
        left.className = "stat obligation-cell obligation-last";
        left.setAttribute("role", "button");
        left.tabIndex = 0;
        left.title = "Cliquer pour saisir la date de dernière intervention";
        left.appendChild(badge(row.kind === "ramonage" ? "mdi:broom" : "mdi:wrench", NEUTRAL));
        var leftText = document.createElement("div");
        leftText.className = "stat-text";
        var leftLabel = document.createElement("div");
        leftLabel.className = "stat-label";
        leftLabel.textContent = row.label;
        var leftValue = document.createElement("div");
        leftValue.className = "stat-value";
        leftValue.textContent = row.date ? fmt(row.date) : "À renseigner";
        var leftLegend = document.createElement("div");
        leftLegend.className = "obligation-legend";
        leftLegend.textContent = "Dernière intervention";
        var info = [];
        if (row.company) info.push(row.company);
        if (row.cost_included) {
          info.push("prix inclus");
        } else if (row.cost !== null && row.cost !== undefined) {
          info.push(Number(row.cost).toFixed(2).replace(".", ",") + " €");
        }
        var leftInfo = null;
        if (info.length) {
          leftInfo = document.createElement("div");
          leftInfo.className = "obligation-legend";
          leftInfo.textContent = info.join(" · ");
        }
        if (row.note) left.title = row.note;
        leftText.appendChild(leftLabel);
        leftText.appendChild(leftValue);
        leftText.appendChild(leftLegend);
        if (leftInfo) leftText.appendChild(leftInfo);
        left.appendChild(leftText);

        var right = document.createElement("div");
        right.className = "stat obligation-cell obligation-next";
        right.style.background = "rgba(" + color + ", 0.12)";
        right.style.border = "1px solid rgba(" + color + ", 0.45)";
        right.appendChild(badge(OBLIGATION_STATE_ICONS[row.state] || "mdi:calendar-clock", color));
        var rightText = document.createElement("div");
        rightText.className = "stat-text";
        var rightLabel = document.createElement("div");
        rightLabel.className = "stat-label";
        rightLabel.textContent = "Prochaine échéance";
        var rightValue = document.createElement("div");
        rightValue.className = "stat-value";
        rightValue.textContent = row.next_due ? fmt(row.next_due) : "—";
        if (row.state) rightValue.style.color = "rgb(" + color + ")";
        var rightLegend = document.createElement("div");
        rightLegend.className = "obligation-legend";
        rightLegend.textContent = legend(row);
        rightText.appendChild(rightLabel);
        rightText.appendChild(rightValue);
        rightText.appendChild(rightLegend);
        right.appendChild(rightText);

        line.appendChild(left);
        line.appendChild(right);
        body.appendChild(line);

        var edit = self._buildObligationEditor(row);
        body.appendChild(edit);
        function toggle() { edit.classList.toggle("visible"); }
        left.addEventListener("click", toggle);
        left.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); toggle(); }
        });
      });
    }

    _buildObligationEditor(row) {
      var self = this;
      var el = document.createElement("div");
      el.className = "form obligation-edit";
      var wrap = document.createElement("div");
      var label = document.createElement("label");
      label.textContent = row.label + " : date de dernière intervention";
      var input = document.createElement("input");
      input.type = "date";
      input.value = row.date || todayIso();
      wrap.appendChild(label);
      wrap.appendChild(input);
      el.appendChild(wrap);

      // Informations indicatives : aucune incidence sur l'echeance, les
      // couleurs, les depenses ni les totaux de la carte.
      function extraField(text, type, value, placeholder) {
        var box = document.createElement("div");
        var lab = document.createElement("label");
        lab.textContent = text;
        var inp = document.createElement("input");
        inp.type = type;
        inp.value = value;
        if (placeholder) inp.placeholder = placeholder;
        if (type === "number") { inp.min = "0"; inp.step = "0.01"; }
        box.appendChild(lab);
        box.appendChild(inp);
        el.appendChild(box);
        return inp;
      }
      var companyInput = extraField("Entreprise (facultatif)", "text", row.company || "", "");
      var noteInput = extraField("Note (facultatif)", "text", row.note || "", "");
      var costInput = extraField(
        "Coût en € (facultatif)", "number",
        row.cost !== null && row.cost !== undefined ? String(row.cost) : "", ""
      );
      // Meme entreprise pour l'entretien et le ramonage, un seul prix global.
      // Ligne qui porte le prix : case « meme prix pour l'autre intervention »
      // -> a l'enregistrement, l'autre ligne recoit l'entreprise et affiche
      // « prix inclus ». Ligne « prix inclus » : la case permet de la liberer.
      // Indicatif seulement, aucun calcul.
      var otherRow = (self._obligationRows || []).filter(function (r) {
        return r.kind !== row.kind && (r.poele || "") === (row.poele || "");
      })[0] || null;
      var isIncludedRow = !!row.cost_included;
      var includedBox = document.createElement("div");
      var includedLabel = document.createElement("label");
      includedLabel.className = "obligation-check";
      var includedInput = document.createElement("input");
      includedInput.type = "checkbox";
      includedInput.checked = isIncludedRow ? true : !!(otherRow && otherRow.cost_included);
      includedLabel.appendChild(includedInput);
      var includedText = document.createElement("span");
      includedText.appendChild(document.createTextNode(isIncludedRow
        ? "Prix inclus dans l'autre intervention"
        : "Même entreprise et même prix pour l'autre intervention"));
      var includedHint = document.createElement("span");
      includedHint.className = "obligation-check-hint";
      includedHint.textContent = isIncludedRow
        ? "Décoche pour saisir un prix ici."
        : "L'autre intervention affichera « prix inclus ».";
      includedText.appendChild(includedHint);
      includedLabel.appendChild(includedText);
      includedBox.appendChild(includedLabel);
      if (isIncludedRow || otherRow) el.appendChild(includedBox);
      // Autre intervention sans date : sa date est demandee explicitement
      // (jamais supposee identique, les deux peuvent avoir lieu un autre jour).
      var otherDateBox = null;
      var otherDateInput = null;
      if (!isIncludedRow && otherRow && !otherRow.date) {
        otherDateBox = document.createElement("div");
        var otherDateLabel = document.createElement("label");
        otherDateLabel.textContent = otherRow.label + " : date de dernière intervention";
        otherDateInput = document.createElement("input");
        otherDateInput.type = "date";
        otherDateInput.value = input.value;
        otherDateBox.appendChild(otherDateLabel);
        otherDateBox.appendChild(otherDateInput);
        el.appendChild(otherDateBox);
      }
      function syncIncluded() {
        var blocked = isIncludedRow && includedInput.checked;
        costInput.disabled = blocked;
        if (blocked) costInput.value = "";
        if (otherDateBox) otherDateBox.style.display = includedInput.checked ? "" : "none";
      }
      includedInput.addEventListener("change", syncIncluded);
      syncIncluded();
      var annotation = document.createElement("div");
      annotation.className = "obligation-legend";
      annotation.textContent =
        "Information seulement : l'entreprise, la note et le coût n'entrent dans aucun calcul " +
        "(échéance, couleurs, dépenses et totaux de la carte).";
      el.appendChild(annotation);

      var actions = document.createElement("div");
      actions.className = "form-actions";
      var save = document.createElement("button");
      save.type = "button";
      save.textContent = "Enregistrer";
      var clear = document.createElement("button");
      clear.type = "button";
      clear.className = "obligation-secondary";
      clear.textContent = "Effacer";
      clear.style.display = row.date ? "" : "none";
      var cancel = document.createElement("button");
      cancel.type = "button";
      cancel.className = "obligation-secondary";
      cancel.textContent = "Annuler";
      actions.appendChild(save);
      actions.appendChild(clear);
      actions.appendChild(cancel);
      el.appendChild(actions);

      function call(data, buttons, followups) {
        buttons.forEach(function (b) { b.disabled = true; });
        var chain = self._hass.callService("suivi_stock_pellet", "set_obligation", data);
        (followups || []).forEach(function (extra) {
          chain = chain.then(function () {
            return self._hass.callService("suivi_stock_pellet", "set_obligation", extra);
          });
        });
        chain
          .then(function () {
            self._refreshObligations(true);
          })
          .catch(function (err) {
            alert("Échec de l'enregistrement : " + ((err && err.message) || String(err)));
          })
          .finally(function () {
            buttons.forEach(function (b) { b.disabled = false; });
          });
      }
      save.addEventListener("click", function () {
        if (!input.value) return;
        var followups = [];
        if (!isIncludedRow && otherRow && includedInput.checked && !otherRow.date &&
            !(otherDateInput && otherDateInput.value)) {
          alert("Indique la date de l'autre intervention, ou décoche la case.");
          return;
        }
        if (!isIncludedRow && otherRow) {
          var shared = includedInput.checked;
          if (shared) {
            // L'autre ligne : meme entreprise, « prix inclus », sans prix propre.
            followups.push({
              kind: otherRow.kind,
              poele: otherRow.poele || undefined,
              date: otherRow.date || (otherDateInput && otherDateInput.value),
              company: companyInput.value,
              cost_included: true
            });
          } else if (otherRow.cost_included) {
            // Case decochee : l'autre ligne n'est plus « prix inclus ».
            followups.push({
              kind: otherRow.kind,
              poele: otherRow.poele || undefined,
              date: otherRow.date,
              cost_included: false
            });
          }
        }
        call({
          kind: row.kind,
          poele: row.poele || undefined,
          date: input.value,
          company: companyInput.value,
          note: noteInput.value,
          cost: isIncludedRow && includedInput.checked || costInput.value === "" ? null : Number(costInput.value),
          cost_included: isIncludedRow && includedInput.checked
        }, [save, clear], followups);
      });
      clear.addEventListener("click", function () {
        call({ kind: row.kind, poele: row.poele || undefined, clear: true }, [save, clear]);
      });
      cancel.addEventListener("click", function () { el.classList.remove("visible"); });
      return el;
    }

    _applySeasonData(result) {
      var els = this._els;
      var cfg = this._config || DEFAULT_CONFIG;
      var entryUnit = this._entryUnit === "kg" ? "kg" : "bag";
      var totals = result.totals || {};
      var entries = result.entries || []; entries.forEach(function (e, i) { e.__journalIndex = i; }); if (cfg.poele) { entries = entries.filter(function (e) { return e.type === "purchase" || e.poele === cfg.poele; }); }
      var startMonth = result.start_month || 9;
      this._startMonth = startMonth;
      var isCurrentSeason = this._season === this._currentSeason;
      var bagWeight = this._bagWeight || 15;
      var calorificValue = this._calorificValue || 4.8;

      var seasons = (result.seasons || []).slice();
      if (this._currentSeason && seasons.indexOf(this._currentSeason) === -1) {
        seasons.push(this._currentSeason);
      }
      this._populateSeasonSelect(seasons);
      this._knownSeasons = seasons;
      if (els.consoSeasonSelect) {
        this._populateFormSeasonSelect(els.consoSeasonSelect, todayIso());
      }
      if (els.nettoyageSeasonSelect) {
        this._populateFormSeasonSelect(els.nettoyageSeasonSelect, todayIso());
      }
      if (els.achatSeasonSelect) {
        this._populateFormSeasonSelect(els.achatSeasonSelect, todayIso());
      }
      if (els.maintenanceSeasonSelect) {
        this._populateFormSeasonSelect(els.maintenanceSeasonSelect, todayIso());
      }
      if (els.entretienSeasonSelect) {
        this._populateFormSeasonSelect(els.entretienSeasonSelect, todayIso());
      }

      var stockBags = Number(totals.stock_bags) || 0;
      this._currentStockBags = stockBags;
      var stockBagsRaw = totals.stock_bags_raw;
      if (els.stockAlert) {
        if (typeof stockBagsRaw === "number" && stockBagsRaw < 0) {
          els.stockAlert.textContent = entryUnit === "kg" ? "⚠ Stock incohérent : " + fmt(stockKg, 1) + " kg réel(s) pour cette saison (négatif). Vérifiez vos saisies (achats/consommations)." : "⚠ Stock incohérent : " + fmt(stockBagsRaw, 1) + " sac(s) réel(s) pour cette saison (négatif). Vérifiez vos saisies (achats/consommations).";
          els.stockAlert.style.display = "block";
        } else {
          els.stockAlert.style.display = "none";
        }
      }
      if (els.btnConso) {
        els.btnConso.disabled = isCurrentSeason && stockBags <= 0;
      }
      var consumedBags = totals.consumed_bags || 0;
      this._currentConsumedBags = consumedBags;
      var purchasedBags = Number(totals.purchased_bags) || 0;
      var purchasedKg = Number(totals.purchased_kg);
      if (!Number.isFinite(purchasedKg)) purchasedKg = purchasedBags * bagWeight;
      var spentEur = Number(totals.spent_eur) || 0;
      var daysLogged = Number(totals.days_logged) || 0;
      var realDaysLogged = Number(totals.real_days_logged) || 0;

      var stockKg = Number(totals.stock_kg);
      if (!Number.isFinite(stockKg)) stockKg = stockBags * bagWeight;
      var consumedKg = Number(totals.consumed_kg);
      if (!Number.isFinite(consumedKg)) consumedKg = consumedBags * bagWeight;
      var consommeKwh = Number(totals.consumed_kwh);
      if (!Number.isFinite(consommeKwh)) consommeKwh = consumedKg * calorificValue;

      els.stock.textContent = entryUnit === "kg" ? fmt(stockKg, 0) + " kg" : fmt(stockBags, 1) + " sac(s)";
      els.stockSub.textContent = entryUnit === "kg" ? "" : fmt(stockKg, 0) + " kg restant(s)";
      if (els.stockScope) els.stockScope.textContent = (this._poeles || []).length >= 2 ? "Stock global (saison)" : "";

      // Prix moyen ponderé par kg : vient du backend (totals.avg_price_per_kg),
            // pas recalculé ici à partir des seuls achats de la saison. Le backend
            // le pondère avec le stock reporté de la saison précédente (méthode
            // PEPS) ; spentEur / purchasedKg ignorait ce stock reporté et donnait
            // un prix erroné dès qu'un achat de cette saison a un prix différent
            // du stock déjà en réserve.
            var avgPricePerKg = Number(totals.avg_price_per_kg) || 0;
      var avgPricePerBag = avgPricePerKg > 0 ? avgPricePerKg * bagWeight : 0;
      this._currentAvgPricePerBag = avgPricePerBag;
      this._currentAvgPricePerKg = avgPricePerKg;
      this._currentDaysLogged = daysLogged;
      this._currentSpentEur = spentEur;

      if (cfg.show_stats) {
        els.statConsomme.textContent = entryUnit === "kg" ? fmt(consumedKg, 0) + " kg" : fmt(consumedBags, 1) + " sac(s)";
        els.statEnergie.textContent = fmt(consommeKwh, 1) + " kWh";
        els.statDepense.textContent = fmt(spentEur, 2) + " €";
        els.statJours.textContent = String(daysLogged);
      }

      if (cfg.show_cost_stats) {
        var pricePerKg = Number(totals.avg_price_per_kg) || 0;
        var pricePerUnit = entryUnit === "kg"
          ? pricePerKg
          : (pricePerKg ? pricePerKg * bagWeight : 0);
        var costToDate = pricePerKg ? consumedKg * pricePerKg : 0;
        var costPerDay = daysLogged > 0 ? costToDate / daysLogged : 0;
        var costPerMonth = costPerDay * 30.44;

        els.statCoutJour.textContent = fmt(costPerDay, 2) + " €";
        els.statCoutMois.textContent = fmt(costPerMonth, 2) + " €";
        els.statCoutSac.textContent = pricePerUnit ? fmt(pricePerUnit, 2) + " €" : "--";
        els.statCoutAnnee.textContent = fmt(costToDate, 2) + " €";
        if (els.statCoutMaintenance) els.statCoutMaintenance.textContent = fmt(Number(totals.maintenance_eur) || 0, 2) + " €";
        if (els.statCoutEntretien) els.statCoutEntretien.textContent = fmt(Number(totals.entretien_eur) || 0, 2) + " €";
        if (els.statCoutTotal) {
          var coutTotalSaison = spentEur + (Number(totals.maintenance_eur) || 0) + (Number(totals.entretien_eur) || 0);
          els.statCoutTotal.textContent = fmt(coutTotalSaison, 2) + " €";
          if (els.statCoutMoisTotal) {
            var coutMoisTotalSaison = daysLogged > 0 ? (coutTotalSaison / daysLogged) * 30.44 : 0;
            els.statCoutMoisTotal.textContent = fmt(coutMoisTotalSaison, 2) + " €";
          }
        }
      }

      // Signature partagée : évite de reconstruire l'historique, le
      // graphique mensuel et le calendrier à CHAQUE mise à jour de hass
      // (donc à chaque changement d'état de n'importe quelle entité
      // utilisée par la carte, même sans rapport avec ces sections) si
      // les saisies n'ont pas réellement changé. Avant ce garde-fou, ces
      // trois sections vidaient/reconstruisaient leur DOM en continu, ce
      // qui déclenchait le scroll anchoring de Safari/iOS et faisait
      // "sauter" la carte pendant le scroll.
      var entriesSignature = JSON.stringify(entries);

      if (els.historyList && !this._openEditRow) {
        if (entriesSignature !== this._historyRenderSignature) {
          this._historyRenderSignature = entriesSignature;
          this._renderHistory(entries);
        }
      }
      if (els.chart) {
        var chartSignature = entriesSignature + "|" + startMonth + "|" + avgPricePerBag;
        if (chartSignature !== this._chartRenderSignature) {
          this._chartRenderSignature = chartSignature;
          this._renderChart(entries, startMonth, avgPricePerBag);
        }
      }
      if (els.calGrid) {
        this._calendarEntries = entries;

        // Repositionne automatiquement le calendrier sur un mois qui
        // contient des données lorsque l'utilisateur change de saison.
        // Cela évite d'afficher par défaut septembre 2026 pour une saison
        // historique (ex. 2024-2025), ce qui donnait un calendrier vide
        // alors que les saisies existaient bien dans la saison consultée.
        if (this._calendarSeason !== this._season) {
          this._calendarSeason = this._season;

          if (entries.length) {
            var latestDate = entries.reduce(function (latest, entry) {
              return !latest || entry.date > latest ? entry.date : latest;
            }, null);
            var latestParts = String(latestDate).split("-");
            this._calendarYear = parseInt(latestParts[0], 10);
            this._calendarMonth = parseInt(latestParts[1], 10);
          } else {
            var today = new Date();
            this._calendarYear = today.getFullYear();
            this._calendarMonth = today.getMonth() + 1;
          }
        } else if (this._calendarYear === undefined || this._calendarMonth === undefined) {
          var today2 = new Date();
          this._calendarYear = today2.getFullYear();
          this._calendarMonth = today2.getMonth() + 1;
        }

        var calendarSignature = this._season + "|" + this._calendarYear + "|" + this._calendarMonth + "|" + entriesSignature;
        if (calendarSignature !== this._calendarRenderSignature) {
          this._calendarRenderSignature = calendarSignature;
          this._renderCalendar();
        }
      }

      var isCurrent = this._season === this._currentSeason;
    if (els.btnQuick) {
      els.btnQuick.classList.toggle("hidden", !isCurrent);
    }
      if (els.actionsWrap) {
        els.actionsWrap.classList.remove("hidden");
      }
      if (els.seasonNote) {
        els.seasonNote.textContent = isCurrent
          ? ""
          : "Vous consultez une saison passée : la date choisie dans le formulaire détermine la saison de la saisie.";

      }
    }

    _refreshPoeleData() {
      // Recupere la liste des poeles configures et, si cette instance de
      // carte est scopee a un poele precis (cfg.poele), les totaux
      // consommation/maintenance/entretien filtres pour ce poele. Purement
      // additif : sans aucun poele configure (cas de l'immense majorite des
      // utilisateurs), cfg.poele est absent et seule la liste (vide) est
      // recuperee, sans aucun effet visuel.
      var self = this;
      if (!this._hass || !this._hass.connection || !this._season) return;
      var cfg = this._config || DEFAULT_CONFIG;
      var msg = { type: "suivi_stock_pellet/poele_totals", season: this._season };
      if (cfg.poele) msg.poele = cfg.poele;
      this._hass.connection
        .sendMessagePromise(msg)
        .then(function (result) {
          self._poeles = result.poeles || [];
          self._renderPoeleFormFields();
          if (cfg.poele && result.totals) {
            self._applyPoeleOverride(result.totals);
          }
        })
        .catch(function () {});
    }

    _applyPoeleOverride(totals) {
      // N'ecrase que les tuiles Consomme/Energie/Maintenance/Entretien
      // avec les valeurs filtrees pour le poele selectionne - jamais
      // Stock/Achete/Depense, qui restent toujours globaux et partages
      // entre tous les poeles (voir journal.totals_by_device).
      var els = this._els;
      var cfg = this._config || DEFAULT_CONFIG;
      var entryUnit = this._entryUnit === "kg" ? "kg" : "bag";
      if (cfg.show_stats) {
        if (els.statConsomme) {
          var consumedKg = Number(totals.consumed_kg) || 0;
          var consumedBags = Number(totals.consumed_bags) || 0;
          els.statConsomme.textContent = entryUnit === "kg" ? fmt(consumedKg, 0) + " kg" : fmt(consumedBags, 1) + " sac(s)";
        }
        if (els.statEnergie) {
          els.statEnergie.textContent = fmt(Number(totals.consumed_kwh) || 0, 1) + " kWh";
        }
      }
      if (cfg.show_cost_stats) {
        if (els.statCoutMaintenance) els.statCoutMaintenance.textContent = fmt(Number(totals.maintenance_eur) || 0, 2) + " €";
        if (els.statCoutEntretien) els.statCoutEntretien.textContent = fmt(Number(totals.entretien_eur) || 0, 2) + " €";
        var poeleConsumedKg = Number(totals.consumed_kg) || 0;
        var poelePricePerKg = this._currentAvgPricePerKg || 0;
        var poeleDaysLogged = this._currentDaysLogged || 0;
        var poeleCostToDate = poelePricePerKg ? poeleConsumedKg * poelePricePerKg : 0;
        var poeleCostPerDay = poeleDaysLogged > 0 ? poeleCostToDate / poeleDaysLogged : 0;
        var poeleCostPerMonth = poeleCostPerDay * 30.44;
        if (els.statCoutJour) els.statCoutJour.textContent = fmt(poeleCostPerDay, 2) + " €";
        if (els.statCoutMois) els.statCoutMois.textContent = fmt(poeleCostPerMonth, 2) + " €";
        if (els.statCoutAnnee) els.statCoutAnnee.textContent = fmt(poeleCostToDate, 2) + " €";
        if (els.statCoutTotal) {
          var poeleMaintenanceEur = Number(totals.maintenance_eur) || 0;
          var poeleEntretienEur = Number(totals.entretien_eur) || 0;
          var poeleSpentEur = this._currentSpentEur || 0;
          var poeleCoutTotalSaison = poeleSpentEur + poeleMaintenanceEur + poeleEntretienEur;
          els.statCoutTotal.textContent = fmt(poeleCoutTotalSaison, 2) + " €";
          if (els.statCoutMoisTotal) {
            var poeleCoutMoisTotalSaison = poeleDaysLogged > 0 ? (poeleCoutTotalSaison / poeleDaysLogged) * 30.44 : 0;
            els.statCoutMoisTotal.textContent = fmt(poeleCoutMoisTotalSaison, 2) + " €";
          }
        }
      }
    }

    _renderPoeleFormFields() {
      // Si la carte est scopee a un poele (cfg.poele, derive du nom de la
      // carte), chaque saisie consommation/maintenance/entretien/nettoyage
      // est automatiquement attribuee a ce poele : champ pre-rempli et
      // masque, l'utilisateur n'a plus rien a choisir. Sinon (carte non
      // scopee), le champ reste visible et modifiable, et n'apparait que
      // si >= 2 poeles sont configures.
      var cfg = this._config || DEFAULT_CONFIG;
      var poeles = this._poeles || [];
      var scoped = cfg.poele || "";
      (this._poeleFormFields || []).forEach(function (field) {
        if (!field.wrap || !field.select) return;
        if (scoped) {
          field.select.innerHTML = "";
          var scopedOpt = document.createElement("option");
          scopedOpt.value = scoped;
          scopedOpt.textContent = scoped;
          field.select.appendChild(scopedOpt);
          field.select.value = scoped;
          field.wrap.style.display = "none";
          return;
        }
        if (poeles.length < 2) {
          field.wrap.style.display = "none";
          return;
        }
        var current = field.select.value;
        field.wrap.style.display = "";
        field.select.innerHTML = "";
        var emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.textContent = "(non précisé)";
        field.select.appendChild(emptyOpt);
        poeles.forEach(function (name) {
          var opt = document.createElement("option");
          opt.value = name;
          opt.textContent = name;
          field.select.appendChild(opt);
        });
        field.select.value = current || "";
      });
    }

    _populateSeasonSelect(seasons) {
      var select = this._els.season;
      if (!select) return;
      var self = this;
      var ordered = seasons.slice().sort().reverse();
      if (this._season && ordered.indexOf(this._season) === -1) {
        // The season currently being browsed has no entries yet (e.g. a
        // past season with nothing logged, or a submission that just
        // failed) and is therefore absent from the backend's seasons
        // list. Without a matching <option>, "select.value = this._season"
        // below silently no-ops and the browser falls back to showing the
        // first option (the current season) - which looks like the
        // selector jumped away from the season the user is on, even
        // though _season itself never changed. Add a synthetic option so
        // the visible selector always matches what is actually browsed.
        ordered.push(this._season);
        ordered.sort().reverse();
      }
      select.innerHTML = "";
      ordered.forEach(function (s) {
        var opt = document.createElement("option");
        opt.value = s;
        opt.textContent = s === self._currentSeason ? s + " (actuelle)" : s;
        select.appendChild(opt);
      });
      select.value = this._season;
    }

    _refreshSeasonsSummary() {
      var self = this;
      if (this._seasonsPending) {
        this._seasonsDirty = true;
        return;
      }
      var now = Date.now();
      if (!this._seasonsDirty && this._seasonsFetchedAt && now - this._seasonsFetchedAt < 15000) return;
      if (!this._hass || !this._hass.connection || !this._els.costChart) return;
      this._seasonsDirty = false;
      this._seasonsPending = true;
      this._hass.connection
        .sendMessagePromise({ type: "suivi_stock_pellet/seasons_summary", entry_id: self._entryId })
        .then(function (result) {
          self._seasonsPending = false;
          self._seasonsFetchedAt = Date.now();
          if (result.display_unit === "kg" || result.display_unit === "bag") {
            self._entryUnit = result.display_unit;
            self._seasonsDisplayUnit = result.display_unit;
          }
          self._lastSeasonsResult = result.seasons || [];
          self._renderActiveCostChart();
          if (self._seasonsDirty) {
            self._seasonsDirty = false;
            self._refreshSeasonsSummary();
          }
        })
        .catch(function () {
          self._seasonsPending = false;
        });
    }

    _refreshComparison() {
      var self = this;
      if (this._comparisonPending) {
        this._comparisonDirty = true;
        return;
      }
      var now = Date.now();
      if (!this._comparisonDirty && this._comparisonFetchedAt && now - this._comparisonFetchedAt < 15000) return;
      if (!this._hass || !this._hass.connection || !this._els.comparison || !this._season) return;
      this._comparisonDirty = false;
      this._comparisonPending = true;
      this._hass.connection
        .sendMessagePromise({ type: "suivi_stock_pellet/season_comparison", season: this._season })
        .then(function (result) {
          self._comparisonPending = false;
          self._comparisonFetchedAt = Date.now();
          self._renderComparison(result);
          if (self._comparisonDirty) {
            self._comparisonDirty = false;
            self._refreshComparison();
          }
        })
        .catch(function () {
          self._comparisonPending = false;
        });
    }

    _renderComparison(result) {
      var self = this;
      var entryUnit = this._entryUnit === "kg" ? "kg" : "bag";
      var els = this._els;
      if (!els.comparison) return;
      if (els.comparisonScope) els.comparisonScope.textContent = (self._poeles || []).length >= 2 ? "Comparaison globale (tous poêles)" : "";
      var current = result.current_consumed_bags;
      var previous = result.previous_consumed_bags;
      var currentQty = entryUnit === "kg" ? result.current_consumed_kg : current;
      var previousQty = entryUnit === "kg" ? result.previous_consumed_kg : previous;
      var unitLabel = entryUnit === "kg" ? " kg" : " sac(s)";
      var pct = result.pct_diff;

      if (previous === null || previous === undefined) {
        els.comparisonMain.textContent = fmt(currentQty, entryUnit === "kg" ? 0 : 1) + unitLabel + " consommé" + (entryUnit === "kg" ? "" : "(s)");
        els.comparisonSub.textContent = "Pas de saison précédente pour comparer à date égale.";
        els.comparisonBadge.textContent = "";
        els.comparisonBadge.className = "comparison-badge";
        els.comparisonEuro.textContent = "";
        return;
      }

      els.comparisonMain.textContent = fmt(currentQty, 1) + unitLabel + " vs " + fmt(previousQty, 1) + unitLabel + " l'an dernier";
      els.comparisonSub.textContent = "à la même date (saison " + result.previous_season + ")";

      var currentEur = result.current_spent_eur;
      var previousEur = result.previous_spent_eur;
      if (previousEur === null || previousEur === undefined) {
        els.comparisonEuro.textContent = "";
      } else {
        var eurDiff = result.eur_diff;
        var eurSign = eurDiff > 0 ? "+" : "";
        els.comparisonEuro.textContent =
          fmt(currentEur, 2) + " € vs " + fmt(previousEur, 2) + " € l'an dernier (" + eurSign + fmt(eurDiff, 2) + " €)";
        els.comparisonEuro.className =
          "comparison-euro " + (eurDiff > 0 ? "up" : eurDiff < 0 ? "down" : "");
      }

      if (pct === null || pct === undefined) {
        els.comparisonBadge.textContent = "";
        els.comparisonBadge.className = "comparison-badge";
      } else {
        var sign = pct > 0 ? "+" : "";
        els.comparisonBadge.textContent = sign + fmt(pct, 1) + " %";
        els.comparisonBadge.className = "comparison-badge " + (pct > 0 ? "up" : pct < 0 ? "down" : "");
      }
    }

    _renderHistory(entries) {
      var self = this;
      var list = this._els.historyList;
      list.innerHTML = "";
      if (!entries.length) {
        var empty = document.createElement("div");
        empty.className = "history-empty";
        empty.textContent = "Aucune saisie pour cette saison.";
        list.appendChild(empty);
        return;
      }
      var indexed = entries.map(function (entry, idx) {
        return { entry: entry, index: (entry.__journalIndex !== undefined ? entry.__journalIndex : idx) };
      });
      // Tri par date d'affichage uniquement (le journal garde son ordre de
      // saisie). A date egale, l'ordre de saisie est conserve ; l'index
      // d'origine (item.index) reste celui envoye pour modifier/supprimer.
      var recent = indexed.slice().sort(function (a, b) {
        var da = String(a.entry.date || ""), db = String(b.entry.date || "");
        if (da !== db) return da < db ? -1 : 1;
        return a.index - b.index;
      }).reverse();
      recent.forEach(function (item) {
        var entry = item.entry;
        var entryIndex = item.index;
        var row = document.createElement("div");
        row.className = "history-row";
        var isConso = entry.type === "consumption";
        var isMaintenance = entry.type === "maintenance";
        var isEntretien = entry.type === "entretien";
        var isNettoyage = entry.type === "nettoyage";
        var isCostEntry = isMaintenance || isEntretien;
        // Nettoyage : meme traitement "pas de quantite" que maintenance/
        // entretien pour l'affichage, mais sans aucun cout (voir plus bas).
        var isDateOnlyEntry = isCostEntry || isNettoyage;

        var dot = document.createElement("div");
        dot.className = "history-dot";
        var dotColor = isNettoyage
          ? COLORS.nettoyage
          : isCostEntry
            ? (isMaintenance ? COLORS.maintenance : COLORS.entretien)
            : (isConso ? COLORS.consommation : COLORS.achat);
        dot.style.background = "rgba(" + dotColor + ", 0.2)";
        var dotIconName = isMaintenance ? "mdi:wrench" : isEntretien ? "mdi:broom" : isNettoyage ? "mdi:spray-bottle" : isConso ? "mdi:fire" : "mdi:cart";
        var dotIcon = icon(dotIconName);
        dotIcon.style.color = "rgb(" + dotColor + ")";
        dot.appendChild(dotIcon);

        var label = document.createElement("span");
        label.className = "history-label";
        var typeLabel = isMaintenance ? "Maintenance" : isEntretien ? "Entretien" : isNettoyage ? "Nettoyage" : isConso ? "Consommation" : "Achat";
        label.textContent = typeLabel + " · " + entry.date + (entry.poele ? " · " + entry.poele : "") + (isDateOnlyEntry && entry.note ? " · " + entry.note : "");

        var value = document.createElement("span");
        value.className = "history-value";
        if (isNettoyage) {
          value.textContent = "";
        } else if (isCostEntry) {
          value.textContent = fmt(entry.price_eur, 2) + " €";
        } else {
          var histUnit = entryUnit(entry);
          var histQty = entryQtyDisplay(entry, histUnit, self._bagWeight || 15);
          value.textContent =
            fmt(histQty, histUnit === "kg" ? 1 : 1) + (histUnit === "kg" ? " kg" : " sac(s)") +
            (entry.price_eur ? " · " + fmt(entry.price_eur, 2) + " €" : "");
        }

        var editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "history-edit-btn";
        editBtn.appendChild(icon("mdi:pencil"));

        row.appendChild(dot);
        row.appendChild(label);
        row.appendChild(value);
        row.appendChild(editBtn);
        list.appendChild(row);

        editBtn.addEventListener("click", function () {
          self._toggleEditEntry(row, entry, entryIndex);
        });
      });
    }

    _toggleEditEntry(row, entry, index) {
      var self = this;
      if (row.dataset.editing === "1") {
        if (row._restoreRow) row._restoreRow();
        row.dataset.editing = "";
        row.classList.remove("editing");
        this._openEditRow = null;
        return;
      }
      if (this._openEditRow && this._openEditRow._restoreRow) {
        this._openEditRow._restoreRow();
        this._openEditRow.dataset.editing = "";
        this._openEditRow.classList.remove("editing");
      }
      row.dataset.editing = "1";
      row.classList.add("editing");
      this._openEditRow = row;

      var isPurchase = entry.type === "purchase";
      var isCostEntry = entry.type === "maintenance" || entry.type === "entretien";
      var isNettoyage = entry.type === "nettoyage";
      var editUnit = entryUnit(entry);
      var qtyNow = entryQtyDisplay(entry, editUnit, self._bagWeight || 15);
      var pricePerUnitNow = isPurchase && entry.price_eur && qtyNow ? entry.price_eur / qtyNow : "";

      var toHide = [].slice.call(row.children);
      toHide.forEach(function (el) {
        el.style.display = "none";
      });

      var form = document.createElement("div");
      form.className = "history-edit-form";

      var row1 = document.createElement("div");
      row1.className = "history-edit-form-row";

      var qtyInput = null;
      var costPriceInput = null;
      var noteInput = null;
      if (isCostEntry) {
        costPriceInput = document.createElement("input");
        costPriceInput.type = "number";
        costPriceInput.step = "0.01";
        costPriceInput.min = "0";
        costPriceInput.placeholder = "Coût (€)";
        costPriceInput.value = entry.price_eur != null ? entry.price_eur : "";
        row1.appendChild(costPriceInput);
      } else if (!isNettoyage) {
        qtyInput = document.createElement("input");
        qtyInput.type = "number";
        qtyInput.step = "0.1";
        qtyInput.min = "0.1";
        qtyInput.value = qtyNow;
        row1.appendChild(qtyInput);
      }
      // Nettoyage : ni quantite ni cout - seulement date + note (ajoutee
      // plus bas via la condition isCostEntry || isNettoyage).

      var dateInput = document.createElement("input");
      dateInput.type = "date";
      dateInput.value = entry.date;
      row1.appendChild(dateInput);

      var priceInput = null;
      if (isPurchase) {
        priceInput = document.createElement("input");
        priceInput.type = "number";
        priceInput.step = "0.01";
        priceInput.min = "0";
        priceInput.placeholder = editUnit === "kg" ? "Prix/kg" : "Prix/sac";
        priceInput.value = pricePerUnitNow ? Number(pricePerUnitNow).toFixed(2) : "";
        row1.appendChild(priceInput);
      }
      if (isCostEntry || isNettoyage) {
        noteInput = document.createElement("input");
        noteInput.type = "text";
        noteInput.placeholder = "Note";
        noteInput.value = entry.note || "";
        row1.appendChild(noteInput);
      }

      var seasonSelect = document.createElement("select");
      seasonSelect.title = "Saison de cette saisie";
      row1.appendChild(seasonSelect);
      self._populateFormSeasonSelect(seasonSelect, entry.date);
      if ([].slice.call(seasonSelect.options).every(function (o) { return o.value !== self._season; })) {
        var currentOpt = document.createElement("option");
        currentOpt.value = self._season;
        currentOpt.textContent = self._season;
        seasonSelect.appendChild(currentOpt);
      }
      seasonSelect.value = self._season;

      // Reassignation retroactive du poele, uniquement si >= 2 poeles sont
      // configures et que l'entree n'est pas un achat (stock toujours
      // partage, jamais scinde par poele).
      var poeleSelect = null;
      if (!isPurchase && self._poeles && self._poeles.length >= 2) {
        poeleSelect = document.createElement("select");
        poeleSelect.title = "Poêle";
        var poeleNoneOpt = document.createElement("option");
        poeleNoneOpt.value = "";
        poeleNoneOpt.textContent = "(non précisé)";
        poeleSelect.appendChild(poeleNoneOpt);
        self._poeles.forEach(function (name) {
          var opt = document.createElement("option");
          opt.value = name;
          opt.textContent = name;
          poeleSelect.appendChild(opt);
        });
        poeleSelect.value = entry.poele || "";
        row1.appendChild(poeleSelect);
      }

      form.appendChild(row1);

      var row2 = document.createElement("div");
      row2.className = "history-edit-form-actions";
      var saveBtn = document.createElement("button");
      saveBtn.type = "button";
      saveBtn.appendChild(icon("mdi:check"));
      var cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.appendChild(icon("mdi:close"));
      var deleteBtn = document.createElement("button");
      deleteBtn.type = "button";
      deleteBtn.className = "history-delete-btn";
      deleteBtn.appendChild(icon("mdi:trash-can-outline"));
      row2.appendChild(saveBtn);
      row2.appendChild(deleteBtn);
      row2.appendChild(cancelBtn);
      form.appendChild(row2);

      row.appendChild(form);

      row._restoreRow = function () {
        toHide.forEach(function (el) {
          el.style.display = "";
        });
        if (form.parentNode) form.parentNode.removeChild(form);
      };

      cancelBtn.addEventListener("click", function () {
        row._restoreRow();
        row.dataset.editing = "";
        row.classList.remove("editing");
        self._openEditRow = null;
      });

      saveBtn.addEventListener("click", function () {
        var data;
        if (isCostEntry) {
          var price = parseFloat(costPriceInput.value);
          if (isNaN(price) || price < 0) return;
          data = { season: self._season, index: index, date: dateInput.value, price_eur: price, note: noteInput.value || "" };
        } else if (isNettoyage) {
          data = { season: self._season, index: index, date: dateInput.value, note: noteInput.value || "" };
        } else {
          var qty = parseFloat(qtyInput.value);
          if (!qty || qty <= 0) return;
          data = { season: self._season, index: index, date: dateInput.value, unit: editUnit };
          if (editUnit === "kg") data.qty_kg = qty;
          else data.qty_bags = qty;
          if (isPurchase && priceInput.value) {
            data.price_eur = parseFloat(priceInput.value) * qty;
          }
        }
        if (seasonSelect.value && seasonSelect.value !== self._season) {
          data.new_season = seasonSelect.value;
        }
        if (poeleSelect) {
          data.poele = poeleSelect.value || "";
        }
        self._hass.callService("suivi_stock_pellet", "edit_entry", data)
          .then(function () {
            self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
            self._seasonDataDirty = true;
            self._seasonsFetchedAt = 0;
            self._seasonsDirty = true;
            row.dataset.editing = "";
            row.classList.remove("editing");
            self._openEditRow = null;
          })
          .catch(function (err) {
            window.alert(err && err.message ? err.message : "Impossible de modifier cette saisie.");
          });
      });

      deleteBtn.addEventListener("click", function () {
        if (!window.confirm("Supprimer cette saisie ?")) return;
          self._hass.callService("suivi_stock_pellet", "delete_entry", {
            season: self._season,
            index: index
          })
            .then(function () {
              self._seasonDataFetchedAt = 0; self._broadcastDataChanged();
              self._seasonDataDirty = true;
              self._seasonsFetchedAt = 0;
              self._seasonsDirty = true;
              row.dataset.editing = "";
              row.classList.remove("editing");
              self._openEditRow = null;
            })
            .catch(function (err) {
              window.alert(err && err.message ? err.message : "Impossible de supprimer cette saisie.");
            });
        });
    }

    _renderCalendar() {
      var self = this;
      var els = this._els;
      if (!els || !els.calGrid) return;
      var entries = this._calendarEntries || [];
      var year = this._calendarYear;
      var month = this._calendarMonth;

      els.calLabel.textContent = MONTHS_FULL_FR[month] + " " + year;

      var byDay = {};
      entries.forEach(function (entry) {
        var parts = entry.date.split("-");
        var y = parseInt(parts[0], 10);
        var m = parseInt(parts[1], 10);
        var d = parseInt(parts[2], 10);
        if (y !== year || m !== month) return;
        if (!byDay[d]) byDay[d] = {
          purchase: 0, consumption: 0, maintenance: 0, entretien: 0,
          maintenance_count: 0, entretien_count: 0, nettoyage_count: 0,
        };
        if (entry.type === "purchase") {
          byDay[d].purchase += entryQtyDisplay(entry, self._entryUnit, self._bagWeight || 15);
        } else if (entry.type === "consumption") {
          byDay[d].consumption += entryQtyDisplay(entry, self._entryUnit, self._bagWeight || 15);
        } else if (entry.type === "maintenance") {
          byDay[d].maintenance += Number(entry.price_eur) || 0;
          byDay[d].maintenance_count++;
        } else if (entry.type === "entretien") {
          byDay[d].entretien += Number(entry.price_eur) || 0;
          byDay[d].entretien_count++;
        } else if (entry.type === "nettoyage") {
          // Evenement pur : aucune quantite ni cout a accumuler, juste un
          // compteur pour savoir si le rond central doit s'afficher.
          byDay[d].nettoyage_count++;
        }
      });

      var monthCounts = { purchase: 0, consumption: 0, maintenance: 0, entretien: 0, nettoyage: 0 };
      entries.forEach(function (entry) {
        var p2 = entry.date.split("-");
        var y2 = parseInt(p2[0], 10);
        var m2 = parseInt(p2[1], 10);
        if (y2 !== year || m2 !== month) return;
        if (entry.type === "purchase") monthCounts.purchase++;
        else if (entry.type === "consumption") monthCounts.consumption++;
        else if (entry.type === "maintenance") monthCounts.maintenance++;
        else if (entry.type === "entretien") monthCounts.entretien++;
        else if (entry.type === "nettoyage") monthCounts.nettoyage++;
      });
      if (els.calCountPurchase) els.calCountPurchase.textContent = monthCounts.purchase ? String(monthCounts.purchase) : "";
      if (els.calCountConso) els.calCountConso.textContent = monthCounts.consumption ? String(monthCounts.consumption) : "";
      if (els.calCountMaintenance) els.calCountMaintenance.textContent = monthCounts.maintenance ? String(monthCounts.maintenance) : "";
      if (els.calCountEntretien) els.calCountEntretien.textContent = monthCounts.entretien ? String(monthCounts.entretien) : "";
      if (els.calCountNettoyage) els.calCountNettoyage.textContent = monthCounts.nettoyage ? String(monthCounts.nettoyage) : "";

      var grid = els.calGrid;
      grid.innerHTML = "";
      var DOW = ["L", "M", "M", "J", "V", "S", "D"];
      DOW.forEach(function (d) {
        var dowCell = document.createElement("div");
        dowCell.className = "calendar-dow";
        dowCell.textContent = d;
        grid.appendChild(dowCell);
      });

      var firstDow = new Date(year, month - 1, 1).getDay();
      firstDow = firstDow === 0 ? 6 : firstDow - 1;
      var daysInMonth = new Date(year, month, 0).getDate();

      for (var i = 0; i < firstDow; i++) {
        grid.appendChild(document.createElement("div"));
      }

      for (let day = 1; day <= daysInMonth; day++) {
        let cell = document.createElement("div");
        cell.className = "calendar-cell";
        var info = byDay[day];
        // Calendrier a 5 types. Nettoyage participe au decoupage
        // proportionnel comme les 4 autres types TANT QUE les 5 ne sont
        // pas presents en meme temps :
        //   1 type  (nettoyage seul inclus) -> case entiere (360deg)
        //   2 types -> 2 moities (180deg chacune)
        //   3 types -> 3 triangles (120deg chacun)
        //   4 types (n'importe lesquels parmi les 5) -> 4 quarts (90deg)
        // Cas particulier, quand les 5 sont presents le meme jour : la
        // case est divisee en 4 quarts (Achat/Consommation/Maintenance/
        // Entretien) et Nettoyage est represente par un rond central
        // violet superpose par-dessus (pas une 5e part, ce serait trop
        // petit pour rester lisible).
        // L'ordre relatif (achat, consommation, maintenance, entretien,
        // puis nettoyage en dernier s'il participe au decoupage) est
        // conserve ; un type absent ne reserve aucune part.
        var hasPurchase = !!(info && info.purchase > 0);
        var hasConsumption = !!(info && info.consumption > 0);
        var hasMaintenance = !!(info && info.maintenance_count > 0);
        var hasEntretien = !!(info && info.entretien_count > 0);
        var hasNettoyage = !!(info && info.nettoyage_count > 0);
        var triangleColors = [];
        if (hasPurchase) triangleColors.push("rgb(46, 173, 85)");
        if (hasConsumption) triangleColors.push("rgb(229, 57, 53)");
        if (hasMaintenance) triangleColors.push("rgb(21, 101, 192)");
        if (hasEntretien) triangleColors.push("rgb(255, 143, 0)");
        var allFivePresent = triangleColors.length === 4 && hasNettoyage;
        if (triangleColors.length > 0 || hasNettoyage) {
          var layers = [];
          if (allFivePresent) {
            // Rond central violet, sans contour blanc, rayon ~30% de la
            // largeur de cellule (cellule carree, aspect-ratio:1 en CSS) -
            // assez visible pour ne pas se perdre par-dessus les 4 quarts.
            // Dessine en premier (donc par-dessus) pour rester visible
            // meme quand la case est entierement coloree.
            layers.push(
              "radial-gradient(circle at center, rgb(106, 27, 154) 0%, rgb(106, 27, 154) 30%, transparent 30%)"
            );
            var sliceDeg4 = 90;
            var stops4 = triangleColors.map(function (color, i) {
              return color + " " + (i * sliceDeg4) + "deg " + ((i + 1) * sliceDeg4) + "deg";
            });
            layers.push("conic-gradient(from 45deg, " + stops4.join(", ") + ")");
          } else {
            var presentColors = triangleColors.slice();
            if (hasNettoyage) presentColors.push("rgb(106, 27, 154)");
            var sliceCount = presentColors.length;
            var sliceDeg = 360 / sliceCount;
            var stops = presentColors.map(function (color, i) {
              return color + " " + (i * sliceDeg) + "deg " + ((i + 1) * sliceDeg) + "deg";
            });
            layers.push("conic-gradient(from 45deg, " + stops.join(", ") + ")");
          }
          cell.style.backgroundImage = layers.join(", ");
          cell.style.color = "#fff";
          cell.style.fontWeight = "700";
          cell.classList.add("has-events");
        }
        cell.textContent = String(day);
        if (info) {
          var parts2 = [];
          if (info.purchase > 0) parts2.push("Achat : " + fmt(info.purchase, 1) + (self._entryUnit === "kg" ? " kg" : " sac(s)"));
          if (info.consumption > 0) parts2.push("Consommation : " + fmt(info.consumption, 1) + (self._entryUnit === "kg" ? " kg" : " sac(s)"));
          if (info.maintenance_count > 0) parts2.push("Maintenance : " + fmt(info.maintenance, 2) + " €");
          if (info.entretien_count > 0) parts2.push("Entretien : " + fmt(info.entretien, 2) + " €");
          if (info.nettoyage_count > 0) parts2.push("Nettoyage" + (info.nettoyage_count > 1 ? " (" + info.nettoyage_count + ")" : ""));
          cell.title = parts2.join(" \u00b7 ");
          cell.addEventListener("touchstart", function (e) {
                  cell.__tsX = e.touches[0].clientX;
                  cell.__tsY = e.touches[0].clientY;
                }, { passive: true });
                cell.addEventListener("touchend", function (e) {
                  var dx = Math.abs((e.changedTouches[0].clientX) - (cell.__tsX || 0));
                  var dy = Math.abs((e.changedTouches[0].clientY) - (cell.__tsY || 0));
                  if (dx < 10 && dy < 10) {
                    e.preventDefault();
                    cell.click();
                  }
                });
                cell.addEventListener("click", function () {
            var oldRoot = cell.getRootNode();
            var old = (oldRoot === document ? document : oldRoot).querySelector(".calendar-tip");
            if (old) old.remove();
            var r = cell.getBoundingClientRect();
            var tip = document.createElement("div");
            tip.className = "calendar-tip";
            tip.textContent = cell.title;
            tip.style.position = "fixed";
            tip.style.left = (r.left + r.width / 2) + "px";
            tip.style.top = (r.top - 10) + "px";
            tip.style.transform = "translate(-50%, -100%)";
            var tipRoot = cell.getRootNode();
            (tipRoot === document ? document.body : tipRoot).appendChild(tip);
            setTimeout(function () {
              if (tip.parentNode) tip.parentNode.removeChild(tip);
            }, 2000);
          });
        }
        grid.appendChild(cell);
      }
    }

    _renderChart(entries, startMonth, avgPricePerBag) {
      var self = this;
      var container = this._els.chart;
      if (!container) return;
      this._lastChartData = {
        entries: entries,
        startMonth: startMonth,
        avgPricePerBag: avgPricePerBag
      };
      container.innerHTML = "";

      container.style.position = "relative";
      var tapTip = document.createElement("div");
      tapTip.className = "chart-tap-tip";
      tapTip.style.cssText = "display:none;position:absolute;top:2px;transform:translateX(-50%);background:rgba(28,28,28,0.92);color:#fff;font-size:11px;padding:3px 6px;border-radius:4px;white-space:nowrap;pointer-events:none;z-index:2;";
      container.appendChild(tapTip);
      var showTapTip = function (evt, text) {
        var box = container.getBoundingClientRect();
        var px = (evt.touches && evt.touches[0] ? evt.touches[0].clientX : evt.clientX) - box.left;
        tapTip.textContent = text;
        tapTip.style.left = Math.max(20, Math.min(px, box.width - 20)) + "px";
        tapTip.style.display = "block";
        clearTimeout(tapTip._hideTimer);
        tapTip._hideTimer = setTimeout(function () { tapTip.style.display = "none"; }, 2200);
      };

      var visible = this._chartVisible || { qty: true, cost: true };
      // Quand une seule des deux courbes est affichee (l'autre a ete
      // desactivee via les boutons de legende), on ajoute les valeurs en
      // clair directement sur le graphique (au-dessus de chaque barre /
      // point), en plus du survol/tap qui reste inchange - cf demande de
      // Frederic : "afficher les sacs/mois et le cout/mois directement
      // sur la courbe quand une seule des deux est affichee, en gardant
      // le survol".
      var singleSeries = visible.qty !== visible.cost;

      var months = [];
      for (var i = 0; i < 12; i++) {
        months.push(((startMonth - 1 + i) % 12) + 1);
      }

      var qtyBuckets = months.map(function () {
        return 0;
      });
      entries.forEach(function (entry) {
        if (entry.type !== "consumption") return;
        var m = parseInt(entry.date.split("-")[1], 10);
        var idx = months.indexOf(m);
        if (idx !== -1) qtyBuckets[idx] += entryQtyDisplay(entry, self._entryUnit, self._bagWeight || 15);
      });
      var unitPricePerKg = Number(this._currentAvgPricePerKg || 0);
      if (!unitPricePerKg && avgPricePerBag) unitPricePerKg = Number(avgPricePerBag) / (self._bagWeight || 15);
      var unitPrice = self._entryUnit === "kg" ? unitPricePerKg : unitPricePerKg * (self._bagWeight || 15);
      var costBuckets = qtyBuckets.map(function (q) {
        return unitPrice ? q * unitPrice : 0;
      });

      if (!visible.qty && !visible.cost) {
        var note = document.createElement("div");
        note.className = "chart-empty-note";
        note.textContent = "Sélectionnez au moins une courbe.";
        container.appendChild(note);
        return;
      }

      var __measuredW = Math.round((container.getBoundingClientRect ? container.getBoundingClientRect().width : 0) || container.clientWidth || 0);
      var width = __measuredW > 60 ? __measuredW : 300;
      var height = 78;
      var padX = 12;
      var padTop = singleSeries ? 16 : 10;
      var padBottom = 20;
      var plotHeight = height - padTop;
      var n = months.length;
      var slotW = (width - padX * 2) / n;

      function xCenter(idx) {
        return padX + slotW * (idx + 0.5);
      }

      var qtyMax = Math.max.apply(null, qtyBuckets.concat([0.0001]));
      var costMax = Math.max.apply(null, costBuckets.concat([0.0001]));
      var minBarPx = 3;
      var currentMonth = new Date().getMonth() + 1;

      var svgNS = "http://www.w3.org/2000/svg";
      var svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("viewBox", "0 0 " + width + " " + (height + padBottom));
      svg.setAttribute("preserveAspectRatio", "none");

      if (visible.qty) {
        var barW = slotW * 0.5;
        months.forEach(function (m, idx) {
          var v = qtyBuckets[idx];
          var h = qtyMax > 0 ? Math.max(minBarPx, (v / qtyMax) * plotHeight) : minBarPx;
          var x = xCenter(idx) - barW / 2;
          var y = padTop + (plotHeight - h);
          var rect = document.createElementNS(svgNS, "rect");
          rect.setAttribute("x", x);
          rect.setAttribute("y", y);
          rect.setAttribute("width", barW);
          rect.setAttribute("height", h);
          rect.setAttribute("rx", 2);
          rect.setAttribute("fill", v === 0 ? "rgba(127,127,127,0.3)" : "rgb(229, 57, 53)");
          var t = document.createElementNS(svgNS, "title");
          t.textContent = MONTHS_FR[m] + " : " + fmt(v, 1) + (self._entryUnit === "kg" ? " kg" : " sac(s)");
          rect.appendChild(t);
          rect.addEventListener("pointerdown", function (evt) {
            showTapTip(evt, MONTHS_FR[m] + " : " + fmt(v, 1) + (self._entryUnit === "kg" ? " kg" : " sac(s)"));
          });
          svg.appendChild(rect);
          if (singleSeries) {
            var qtyLabel = document.createElementNS(svgNS, "text");
            qtyLabel.setAttribute("x", xCenter(idx));
            qtyLabel.setAttribute("y", Math.max(8, y - 4));
            qtyLabel.setAttribute("text-anchor", "middle");
            qtyLabel.setAttribute("font-size", "8");
            qtyLabel.setAttribute("font-weight", "700");
            qtyLabel.setAttribute("fill", "currentColor");
            qtyLabel.setAttribute("opacity", "0.85");
            qtyLabel.textContent = fmt(v, 1);
            svg.appendChild(qtyLabel);
          }
        });
      }

      if (visible.cost) {
        var yForCost = function (v) {
          return padTop + (costMax > 0 ? (1 - v / costMax) * plotHeight : plotHeight);
        };
        var pathD = months
          .map(function (m, idx) {
            return (idx === 0 ? "M" : "L") + xCenter(idx) + " " + yForCost(costBuckets[idx]);
          })
          .join(" ");
        var path = document.createElementNS(svgNS, "path");
        path.setAttribute("d", pathD);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", "rgb(102, 187, 106)");
        path.setAttribute("stroke-width", "2");
        path.setAttribute("stroke-linecap", "round");
        path.setAttribute("stroke-linejoin", "round");
        svg.appendChild(path);

        months.forEach(function (m, idx) {
          var cy = yForCost(costBuckets[idx]);
          var dot = document.createElementNS(svgNS, "circle");
          dot.setAttribute("cx", xCenter(idx));
          dot.setAttribute("cy", cy);
          dot.setAttribute("r", "2.6");
          dot.setAttribute("fill", "rgb(102, 187, 106)");
          var t = document.createElementNS(svgNS, "title");
          t.textContent = MONTHS_FR[m] + " : " + fmt(costBuckets[idx], 2) + " €";
          dot.appendChild(t);
          dot.addEventListener("pointerdown", function (evt) {
            showTapTip(evt, MONTHS_FR[m] + " : " + fmt(costBuckets[idx], 2) + " €");
          });
          svg.appendChild(dot);
          if (singleSeries) {
            var costLabel = document.createElementNS(svgNS, "text");
            costLabel.setAttribute("x", xCenter(idx));
            costLabel.setAttribute("y", Math.max(8, cy - 6));
            costLabel.setAttribute("text-anchor", "middle");
            costLabel.setAttribute("font-size", "8");
            costLabel.setAttribute("font-weight", "700");
            costLabel.setAttribute("fill", "rgb(102, 187, 106)");
            costLabel.textContent = fmt(costBuckets[idx], 2) + " €";
            svg.appendChild(costLabel);
          }
        });
      }

      months.forEach(function (m, idx) {
        var label = document.createElementNS(svgNS, "text");
        label.setAttribute("x", xCenter(idx));
        label.setAttribute("y", height + padBottom - 4);
        label.setAttribute("text-anchor", "middle");
        label.setAttribute("font-size", "8");
        label.setAttribute("fill", m === currentMonth ? "rgb(102, 187, 106)" : "currentColor");
        label.setAttribute("opacity", m === currentMonth ? "1" : "0.65");
        label.setAttribute("font-weight", m === currentMonth ? "700" : "400");
        label.textContent = MONTHS_FR[m];
        svg.appendChild(label);
      });

      container.appendChild(svg);
    }

    _renderPriceChart(seasons) {
      var self = this;
      var container = this._els.priceChart;
      if (!container) return;
      container.innerHTML = "";

      var displayUnit = self._entryUnit === "kg" ? "kg" : "bag";
      if (this._seasonsDisplayUnit === "kg" || this._seasonsDisplayUnit === "bag") displayUnit = this._seasonsDisplayUnit;
      if (this._els.priceTitle) this._els.priceTitle.textContent = displayUnit === "kg" ? "Prix moyen du kg par saison" : "Prix moyen du sac par saison";

      var points = seasons.filter(function (s) {
        return s.avg_price_display !== null && s.avg_price_display !== undefined;
      }).map(function (s) {
        var point = Object.assign({}, s);
        point.avg_price_eur = Number(s.avg_price_display);
        return point;
      });

      if (points.length === 0) {
        var empty = document.createElement("div");
        empty.className = "price-chart-empty";
        empty.textContent = "Pas encore assez de données (au moins un achat avec prix par saison).";
        container.appendChild(empty);
        return;
      }

      var __measuredW = Math.round((container.getBoundingClientRect ? container.getBoundingClientRect().width : 0) || container.clientWidth || 0);
      var width = __measuredW > 60 ? __measuredW : 300;
      var height = 90;
      var padX = 24;
      var padTop = 22;
      var padBottom = 20;
      var plotHeight = height - padTop - padBottom;
      var values = points.map(function (p) {
        return p.avg_price_eur;
      });
      var minV = Math.min.apply(null, values);
      var maxV = Math.max.apply(null, values);
      if (minV === maxV) {
        minV = minV - 1;
        maxV = maxV + 1;
      }

      var stepX = points.length > 1 ? (width - padX * 2) / (points.length - 1) : 0;

      function xFor(idx) {
        return padX + idx * stepX;
      }
      function yFor(v) {
        return padTop + (1 - (v - minV) / (maxV - minV)) * plotHeight;
      }

      var svgNS = "http://www.w3.org/2000/svg";
      var svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("viewBox", "0 0 " + width + " " + (height + padBottom));
      svg.setAttribute("preserveAspectRatio", "none");

      if (points.length > 1) {
        var pathD = points
          .map(function (p, idx) {
            return (idx === 0 ? "M" : "L") + xFor(idx) + " " + yFor(p.avg_price_eur);
          })
          .join(" ");
        var path = document.createElementNS(svgNS, "path");
        path.setAttribute("d", pathD);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", "rgb(102, 187, 106)");
        path.setAttribute("stroke-width", "2.5");
        path.setAttribute("stroke-linecap", "round");
        path.setAttribute("stroke-linejoin", "round");
        svg.appendChild(path);
      }

      points.forEach(function (p, idx) {
        var cx = points.length > 1 ? xFor(idx) : width / 2;
        var cy = yFor(p.avg_price_eur);

        var label = document.createElementNS(svgNS, "text");
        label.setAttribute("x", cx);
        label.setAttribute("y", cy - 10);
        label.setAttribute("text-anchor", "middle");
        label.setAttribute("font-size", "9");
        label.setAttribute("font-weight", "700");
        label.setAttribute("fill", "rgb(102, 187, 106)");
        label.textContent = fmt(p.avg_price_eur, 2) + (self._entryUnit === "kg" ? " €/kg" : " €/sac");
        svg.appendChild(label);

        var dot = document.createElementNS(svgNS, "circle");
        dot.setAttribute("cx", cx);
        dot.setAttribute("cy", cy);
        dot.setAttribute("r", p.current ? "4.5" : "3.5");
        dot.setAttribute("fill", "rgb(102, 187, 106)");
        if (p.current) {
          dot.setAttribute("stroke", "rgba(255,167,38,0.35)");
          dot.setAttribute("stroke-width", "5");
        }
        svg.appendChild(dot);

        var seasonLabel = document.createElementNS(svgNS, "text");
        seasonLabel.setAttribute("x", cx);
        seasonLabel.setAttribute("y", height + padBottom - 4);
        seasonLabel.setAttribute("text-anchor", "middle");
        seasonLabel.setAttribute("font-size", "8");
        seasonLabel.setAttribute("fill", p.current ? "rgb(102, 187, 106)" : "currentColor");
        seasonLabel.setAttribute("opacity", p.current ? "1" : "0.6");
        seasonLabel.setAttribute("font-weight", p.current ? "700" : "400");
        seasonLabel.textContent = p.season;
        svg.appendChild(seasonLabel);
      });

      container.appendChild(svg);
    }

    _renderActiveCostChart() {
      var self = this;
      var els = this._els;
      if (!els.costChart || !els.costTabDefs || !els.costTabDefs.length) return;
      var tab = this._activeCostTab || els.costTabDefs[0].key;
      var seasons = this._lastSeasonsResult || [];
      var defs = {
        maintenance: { field: "maintenance_eur", color: COLORS.maintenance, label: "Coût maintenance par saison", icon: "mdi:wrench", emptyUnit: "Coût maintenance (€)" },
        entretien: { field: "entretien_eur", color: COLORS.entretien, label: "Coût entretien par saison", icon: "mdi:broom", emptyUnit: "Coût entretien (€)" },
        achat: { field: "spent_eur", color: COLORS.amber, label: "Coût achat par saison", icon: "mdi:cart-plus", emptyUnit: "Coût achat (€)" },
        total: { field: "total_eur", color: COLORS.green, label: "Coût total par saison", icon: "mdi:cash-check", emptyUnit: "Coût total (€)" }
      };
      if (tab === "price") {
        if (els.costTitleIcon) els.costTitleIcon.setAttribute("icon", "mdi:cash-multiple");
        this._renderPriceChart(seasons);
      } else {
        var def = defs[tab];
        if (def) {
          if (els.costTitleIcon) els.costTitleIcon.setAttribute("icon", def.icon);
          if (els.costTitleText) els.costTitleText.textContent = def.label;
          var data = seasons;
          if (tab === "total") {
            data = seasons.map(function (s) {
              var copy = Object.assign({}, s);
              copy.total_eur = (Number(s.spent_eur) || 0) + (Number(s.maintenance_eur) || 0) + (Number(s.entretien_eur) || 0);
              return copy;
            });
          }
          this._renderCostChart(data, def.field, def.color, els.costChart, def.emptyUnit);
        }
      }
      this._updateCostTabsUI();
    }

    _updateCostTabsUI() {
      var els = this._els;
      if (!els.costTabButtons) return;
      var active = this._activeCostTab;
      Object.keys(els.costTabButtons).forEach(function (key) {
        els.costTabButtons[key].classList.toggle("active", key === active);
      });
    }

    _renderCostChart(seasons, field, color, container, emptyUnit) {
      // Courbe generique "cout par saison", calquee sur _renderPriceChart
      // mais pour une somme absolue (maintenance_eur / entretien_eur)
      // plutot qu un prix moyen pondere - toutes les saisons connues sont
      // affichees, y compris celles a 0 EUR, contrairement au graphique
      // de prix qui exclut les saisons sans aucun achat.
      var self = this;
      if (!container) return;
      container.innerHTML = "";

      var points = (seasons || []).slice().map(function (s) {
        return { season: s.season, current: s.current, value: Number(s[field]) || 0 };
      });

      if (points.length === 0) {
        var empty = document.createElement("div");
        empty.className = "price-chart-empty";
        empty.textContent = "Pas encore de données pour cette saison.";
        container.appendChild(empty);
        return;
      }

      var __measuredW = Math.round((container.getBoundingClientRect ? container.getBoundingClientRect().width : 0) || container.clientWidth || 0);
      var width = __measuredW > 60 ? __measuredW : 300;
      var height = 90;
      var padX = 24;
      var padTop = 22;
      var padBottom = 20;
      var plotHeight = height - padTop - padBottom;
      var values = points.map(function (p) { return p.value; });
      var minV = Math.min.apply(null, values.concat([0]));
      var maxV = Math.max.apply(null, values.concat([0.0001]));
      if (minV === maxV) {
        minV = minV - 1;
        maxV = maxV + 1;
      }

      var stepX = points.length > 1 ? (width - padX * 2) / (points.length - 1) : 0;
      function xFor(idx) { return padX + idx * stepX; }
      function yFor(v) { return padTop + (1 - (v - minV) / (maxV - minV)) * plotHeight; }

      var svgNS = "http://www.w3.org/2000/svg";
      var svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("viewBox", "0 0 " + width + " " + (height + padBottom));
      svg.setAttribute("preserveAspectRatio", "none");

      if (points.length > 1) {
        var pathD = points.map(function (p, idx) {
          return (idx === 0 ? "M" : "L") + xFor(idx) + " " + yFor(p.value);
        }).join(" ");
        var path = document.createElementNS(svgNS, "path");
        path.setAttribute("d", pathD);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", "rgb(" + color + ")");
        path.setAttribute("stroke-width", "2.5");
        path.setAttribute("stroke-linecap", "round");
        path.setAttribute("stroke-linejoin", "round");
        svg.appendChild(path);
      }

      points.forEach(function (p, idx) {
        var cx = points.length > 1 ? xFor(idx) : width / 2;
        var cy = yFor(p.value);

        var label = document.createElementNS(svgNS, "text");
        label.setAttribute("x", cx);
        label.setAttribute("y", cy - 10);
        label.setAttribute("text-anchor", "middle");
        label.setAttribute("font-size", "9");
        label.setAttribute("font-weight", "700");
        label.setAttribute("fill", "rgb(" + color + ")");
        label.textContent = fmt(p.value, 2) + " €";
        svg.appendChild(label);

        var dot = document.createElementNS(svgNS, "circle");
        dot.setAttribute("cx", cx);
        dot.setAttribute("cy", cy);
        dot.setAttribute("r", p.current ? "4.5" : "3.5");
        dot.setAttribute("fill", "rgb(" + color + ")");
        if (p.current) {
          dot.setAttribute("stroke", "rgba(255,167,38,0.35)");
          dot.setAttribute("stroke-width", "5");
        }
        svg.appendChild(dot);

        var seasonLabel2 = document.createElementNS(svgNS, "text");
        seasonLabel2.setAttribute("x", cx);
        seasonLabel2.setAttribute("y", height + padBottom - 4);
        seasonLabel2.setAttribute("text-anchor", "middle");
        seasonLabel2.setAttribute("font-size", "8");
        seasonLabel2.setAttribute("fill", p.current ? "rgb(" + color + ")" : "currentColor");
        seasonLabel2.setAttribute("opacity", p.current ? "1" : "0.6");
        seasonLabel2.setAttribute("font-weight", p.current ? "700" : "400");
        seasonLabel2.textContent = p.season;
        svg.appendChild(seasonLabel2);
      });

      container.appendChild(svg);
    }

  
  _broadcastDataChanged() {
    try {
      window.dispatchEvent(new CustomEvent("suivi_stock_pellet_data_changed", { detail: { source: this } }));
    } catch (e) {}
    this._refreshNettoyageReminder(true);
  }
}

  class SuiviStockPelletCardEditor extends HTMLElement {
    setConfig(config) {
      this._config = mergeConfig(config);
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      this._fetchPoelesOnce();
    }

    _fetchPoelesOnce() {
      var self = this;
      if (this._poelesFetched || !this._hass || !this._hass.connection) return;
      this._poelesFetched = true;
      this._hass.connection
        .sendMessagePromise({ type: "suivi_stock_pellet/poele_totals" })
        .then(function (result) {
          self._poeles = result.poeles || [];
          self._renderPoeleField();
        })
        .catch(function () {});
    }

    _render() {
      this._config = mergeConfig(this._config || {});
      this._switches = this._switches || {};
      this._unitButtons = this._unitButtons || {};
      if (this._built) {
        this._syncSwitches();
        this._syncUnitButtons();
        return;
      }
      this._built = true;
      this.innerHTML = "";
      this.style.cssText = ROOT_VARS;

      var style = document.createElement("style");
      style.textContent = EDITOR_STYLE;
      this.appendChild(style);

      var self = this;
      this._switches = {};
      this._unitButtons = {};

      var unitLabel = document.createElement("div");
      unitLabel.className = "unit-label";
      unitLabel.textContent = "Mode de saisie des quantités";
      this.appendChild(unitLabel);

      var unitRow = document.createElement("div");
      unitRow.className = "unit-row";
      [{ key: "bag", label: "🛍️ Sacs" }, { key: "kg", label: "⚖️ Vrac" }].forEach(function (opt) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = opt.label;
        btn.className = "unit-button";
        btn.setAttribute("aria-label", "Mode " + (opt.key === "kg" ? "vrac" : "sacs"));
        btn.setAttribute("aria-pressed", "false");
        btn.addEventListener("click", function () {
          self._config.entry_unit = opt.key;
          self._syncUnitButtons();
          self._emitConfigChanged();
        });
        unitRow.appendChild(btn);
        self._unitButtons[opt.key] = btn;
      });
      this.appendChild(unitRow);
      this._syncUnitButtons();

      TOGGLE_GROUPS.forEach(function (group) {
        var groupTitle = document.createElement("div");
        groupTitle.className = "group-title";
        groupTitle.textContent = group.title;
        self.appendChild(groupTitle);
        group.fields.forEach(function (key) {
          var field = TOGGLE_FIELDS.find(function (item) {
            return item.key === key;
          });
          if (!field) return;
          var row = document.createElement("div");
          row.className = "row";
          var labelWrap = document.createElement("div");
          var label = document.createElement("div");
          label.className = "row-label";
          label.textContent = field.label;
          labelWrap.appendChild(label);
          var toggle = document.createElement("ha-switch");
          toggle.checked = !!self._config[field.key];
          toggle.addEventListener("change", function (ev) {
            self._config[field.key] = ev.target.checked;
            self._emitConfigChanged();
          });
          row.appendChild(labelWrap);
          row.appendChild(toggle);
          self.appendChild(row);
          self._switches[field.key] = toggle;
        });
      });

      var poeleWrap = document.createElement("div");
      poeleWrap.className = "row";
      poeleWrap.style.display = "none";
      var poeleLabelWrap = document.createElement("div");
      var poeleLabel = document.createElement("div");
      poeleLabel.className = "row-label";
      poeleLabel.textContent = "Nom du poêle (laisser vide si la carte n'est pas dédiée à un seul poêle)";
      poeleLabelWrap.appendChild(poeleLabel);
      var poeleInputField = document.createElement("input");
      poeleInputField.type = "text";
      poeleInputField.setAttribute("list", "suivi-pellet-poeles-datalist");
      poeleInputField.placeholder = "ex. Poêle salon";
      var poeleDatalist = document.createElement("datalist");
      poeleDatalist.id = "suivi-pellet-poeles-datalist";
      poeleInputField.addEventListener("change", function () {
        self._config.poele = poeleInputField.value.trim() || undefined;
        self._emitConfigChanged();
      });
      poeleWrap.appendChild(poeleLabelWrap);
      poeleWrap.appendChild(poeleInputField);
      poeleWrap.appendChild(poeleDatalist);
      this.appendChild(poeleWrap);
      this._poeleWrap = poeleWrap;
      this._poeleSelect = poeleInputField;
      this._poeleDatalist = poeleDatalist;
      this._renderPoeleField();
      this._fetchPoelesOnce();
    }

    _renderPoeleField() {
      // Masque entierement ce champ tant que moins de 2 poeles ne sont
      // configures (CONF_POELES) : zero changement visuel pour l'immense
      // majorite des utilisateurs a un seul poele.
      if (!this._poeleWrap || !this._poeleSelect) return;
      var poeles = this._poeles || [];
      if (poeles.length < 2) {
        this._poeleWrap.style.display = "none";
        return;
      }
      this._poeleWrap.style.display = "";
      var current = this._config.poele || "";
      if (this._poeleDatalist) {
        this._poeleDatalist.innerHTML = "";
        poeles.forEach(function (name) {
          var opt = document.createElement("option");
          opt.value = name;
          this._poeleDatalist.appendChild(opt);
        }, this);
      }
      this._poeleSelect.value = current;
    }

    _syncUnitButtons() {
      var self = this;
      var unit = this._config.entry_unit === "kg" ? "kg" : "bag";
      Object.keys(this._unitButtons || {}).forEach(function (key) {
        var btn = self._unitButtons[key];
        if (!btn) return;
        btn.classList.toggle("selected", key === unit);
        btn.setAttribute("aria-pressed", key === unit ? "true" : "false");
      });
    }

    _syncSwitches() {
      var self = this;
      TOGGLE_FIELDS.forEach(function (field) {
        var sw = self._switches && self._switches[field.key];
        if (sw) sw.checked = !!self._config[field.key];
      });
    }

    _emitConfigChanged() {
      var event = new CustomEvent("config-changed", {
        detail: { config: Object.assign({}, this._config) },
        bubbles: true,
        composed: true
      });
      this.dispatchEvent(event);
    }
  }

  if (!customElements.get("suivi-stock-pellet-card")) {
    customElements.define("suivi-stock-pellet-card", SuiviStockPelletCard);
  }
  if (!customElements.get("suivi-stock-pellet-card-editor-v1750")) {
    customElements.define("suivi-stock-pellet-card-editor-v1750", SuiviStockPelletCardEditor);
  }

  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "suivi-stock-pellet-card",
    name: "Suivi Stock Pellet",
    description: "Suivi du stock, de la consommation et des achats de granulés de bois."
  });
})();
