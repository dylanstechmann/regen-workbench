'use strict';
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
let workspace, initialWorkspacePromise = null, selected = 'reprogramming', activeTab = 'progress', chemistryRun = null, selectedCampaignId = null;
let invalidateReview = () => {};
let runPage = 0, runPageSize = 50, historyRuns = [], historyTotal = 0;
const runCache = new Map();
let experimentRecords = [];
let progressRecords = null;
let progressRequestGeneration = 0;
let modelArtifactState = null;
let researchRecords = [], researchRecordTotal = 0, researchRecordPage = 0, researchRecordBlueprint = null;
let researchEditorType = 'question';
const frozenRecordTypes = new Set(['plan_freeze','holdout_access','evaluation_binding']);
const trajectoryCache = new Map();
const sweepMetricOptions = [
  ['median_prospective_forecast_rmse','Forward forecast RMSE'],
  ['median_prospective_forecast_baseline_rmse','Last-reading baseline RMSE'],
  ['median_prospective_forecast_coverage_95','Approx. 95% interval coverage'],
  ['median_prospective_forecast_interval_width_95','Approx. 95% interval width'],
  ['median_cross_replicate_holdout_fixture_scale_rmse','Leave-one-seed-out balance residual (not forecast)'],
  ['median_temporal_holdout_fixture_scale_rmse','Same-run balance residual (not forecast)'],
  ['median_design_condition_number','Balance-regression condition number'],
];
const sweepMetricMeta = {
  median_prospective_forecast_rmse: {estimableCount:'prospective_forecast_estimable_replicates', polarity:'lower_is_better'},
  median_prospective_forecast_baseline_rmse: {estimableCount:'prospective_forecast_estimable_replicates', polarity:'lower_is_better'},
  median_prospective_forecast_coverage_95: {estimableCount:'prospective_forecast_interval_available_replicates', polarity:'neutral'},
  median_prospective_forecast_interval_width_95: {estimableCount:'prospective_forecast_interval_available_replicates', polarity:'lower_is_better'},
  median_cross_replicate_holdout_fixture_scale_rmse: {estimableCount:'cross_replicate_holdout_estimable_replicates', polarity:'lower_is_better'},
  median_temporal_holdout_fixture_scale_rmse: {estimableCount:'temporal_holdout_estimable_replicates', polarity:'lower_is_better'},
  median_design_condition_number: {estimableCount:'replicates', polarity:'lower_is_better'},
};
const labels = {title:'Blueprint name',area:'Research area',query:'Default search',question:'Research question',who:'Who / population / species',what:'What / mechanism / intervention',where:'Where / tissue / cell state',when:'When / time horizon',why:'Why / causal hypothesis',how:'How / computational approach',falsifier:'What would disprove the hypothesis?',desired_changes:'Desired changes / competing objectives'};
const busy = new Set(['queued','running']);
let refreshing = false;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function safeLink(title, url) {
  if (url === undefined || url === null || !String(url).trim()) return el('span', title);
  const link = el('a', title);
  try {
    const parsed = new URL(url, location.origin);
    if (['http:', 'https:'].includes(parsed.protocol)) link.href = parsed.href;
    else return el('span', title);
  } catch {
    return el('span', title);
  }
  link.target = '_blank'; link.rel = 'noreferrer'; return link;
}
function badge(text, cls = '') { return el('span', text, `tag ${cls}`); }
function wrapTable(table, label) {
  const wrap = el('div', null, 'table-wrap');
  wrap.tabIndex = 0;
  wrap.setAttribute('role', 'region');
  if (label) wrap.setAttribute('aria-label', label);
  wrap.append(table);
  return wrap;
}
function thCol(label) { const cell = el('th', label); cell.scope = 'col'; return cell; }
function thRow(label) { const cell = el('th', label); cell.scope = 'row'; return cell; }

// @test-export:progress:start
function renderProgress() {
  const container = $('#progress-records');
  container.replaceChildren();
  if (progressRecords === null) {
    container.append(el('p','Refresh progress to load current results.','empty'));
    return;
  }
  const topic = $('#progress-topic').value;
  const rows = (progressRecords || []).filter(row => !topic || row.topic === topic);
  if (!rows.length) container.append(el('p','No progress entries match this research area.','empty'));
  for (const row of rows) {
    const card = el('article',null,'model-bench-card');
    card.append(badge(row.evidence_label),el('h3',row.title),el('p',`${row.topic} · ${row.updated_on}`,'boundary'));
    const integrity = row.artifact_integrity;
    const integrityText = integrity
      ? `${integrity.matched} of ${integrity.declared} artifact digests match.`
      : 'Artifact digest summary is unavailable.';
    const byteState = row.byte_verification?.state || (row.available ? 'bytes_verified' : 'not_bytes_verified');
    const availabilityState = row.availability?.state || (row.available ? 'available' : 'unavailable');
    const failureReasons = row.availability?.artifact_failures;
    const failureText = failureReasons
      ? Object.entries(failureReasons).map(([id, reason]) => `${id} (${reason})`).join(', ')
      : (row.unavailable_artifact_ids || []).join(', ');
    card.append(el('p', `Byte verification: ${integrityText} State: ${byteState}.`, 'boundary'));
    card.append(el('p', failureText ? `Availability: ${availabilityState} — ${failureText}.` : `Availability: ${availabilityState}.`, 'boundary'));
    card.append(el('p', 'Scientific review: unrecorded in this catalog (not_established_by_this_tool).', 'boundary'));
    if (!row.available) {
      card.append(el('p',row.message,'boundary'));
    } else {
      card.append(el('p',row.result),el('p',row.boundary,'boundary'));
      card.append(el('h4','Next useful step'),el('p',row.next_step));
      const links = el('div',null,'row experiment-artifacts');
      for (const artifact of row.artifacts) {
        const file = el('div',null,'progress-file');
        const details = el('details');
        details.append(el('summary','Verify download'),el('p',`UTF-8 with LF line endings · ${artifact.bytes_utf8_lf} bytes`),
          el('code',`SHA-256 ${artifact.sha256_lf_text}`));
        file.append(safeLink(artifact.label,artifact.url),details);
        links.append(file);
      }
      card.append(links);
    }
    container.append(card);
  }
}

async function refreshProgress() {
  const generation = ++progressRequestGeneration;
  const select = $('#progress-topic'), previous = select.value;
  progressRecords = null;
  $('#progress-count').textContent = '';
  select.disabled = true;
  $('#progress-records').replaceChildren(el('p','Loading current progress…','empty'));
  try {
    const result = await api('/api/research-progress');
    if (generation !== progressRequestGeneration) return;
    progressRecords = result.updates;
    $('#progress-count').textContent = result.count || '';
    select.replaceChildren(new Option('All research areas',''));
    for (const topic of [...new Set(progressRecords.map(row=>row.topic))].sort()) select.append(new Option(topic,topic));
    select.value = [...select.options].some(option=>option.value===previous) ? previous : '';
    select.disabled = false;
    renderProgress();
  } catch (error) {
    if (generation !== progressRequestGeneration) return;
    progressRecords = null;
    $('#progress-records').replaceChildren(el('p','Progress could not be refreshed. Try again.','empty'));
    throw error;
  }
}
// @test-export:progress:end
function clearNotice() {
  const box = $('#notice');
  if (!box) return;
  box.textContent = '';
  box.className = '';
  box.setAttribute('role', 'status');
  box.setAttribute('aria-live', 'polite');
}
function notice(message, error = false) {
  const box = $('#notice');
  if (!box) return;
  box.setAttribute('role', error ? 'alert' : 'status');
  box.setAttribute('aria-live', error ? 'assertive' : 'polite');
  box.className = error ? 'error' : '';
  box.textContent = message;
  const rect = box.getBoundingClientRect ? box.getBoundingClientRect() : null;
  if (error || (rect && (rect.top < 0 || rect.bottom > window.innerHeight))) {
    box.scrollIntoView?.({ block: 'nearest' });
  }
}
function task(fn) {
  return async (event) => {
    const busyTarget = event?.submitter || (event?.currentTarget?.tagName === 'BUTTON' ? event.currentTarget : event?.currentTarget?.querySelector?.('button[type="submit"]'));
    if (busyTarget?.setAttribute) busyTarget.setAttribute('aria-busy', 'true');
    try { await fn(event); }
    catch (error) { notice(error.message, true); }
    finally { if (busyTarget?.removeAttribute) busyTarget.removeAttribute('aria-busy'); }
  };
}
async function api(path, data, options = {}) {
  const init = data === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)};
  if (options && options.signal) init.signal = options.signal;
  const response = await fetch(path, init);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Request failed (${response.status})`);
  return result;
}
function current() { return workspace.blueprints.find(b => b.id === selected); }
let foundationModelState = null;
let virtualCellAdapterState = null;
let talkfoldRunState = null;
let talkfoldRunsError = null;
let talkfoldRunsLoading = false;
let modelsRequestGeneration = 0;
let talkfoldRequestGeneration = 0;
let modelsAbortController = null;
let talkfoldAbortController = null;
let modelsLoading = false;
let modelsError = null;
let modelsProviderStatusDirty = true;
let lastTalkfoldLiveText = '';
// @test-export:models:start
function renderModelsProviderStatus() {
  const providerStrip = $('#models-provider-status');
  if (!providerStrip) return;
  providerStrip.replaceChildren();
  const state = foundationModelState;
  const adapterState = virtualCellAdapterState;
  if (!state) return;
  const seenEnvVars = new Set();
  for (const info of Object.values(state.provider_readiness || {})) {
    seenEnvVars.add(info.env_var);
    const label = info.configured ? `${info.env_var}: configured (not verified)` : `${info.env_var}: not set`;
    providerStrip.append(badge(label, info.configured ? 'partial' : ''));
  }
  for (const [envVar, info] of Object.entries(adapterState?.env_readiness || {})) {
    if (seenEnvVars.has(envVar)) continue;
    seenEnvVars.add(envVar);
    const label = info.configured ? `${envVar}: configured (not verified)` : `${envVar}: not set`;
    providerStrip.append(badge(label, info.configured ? 'partial' : ''));
  }
}
function renderFoundationModels() {
  const container = $('#models-records');
  if (!container) return;
  container.replaceChildren();
  const filterStatus = $('#models-filter-status');
  if (modelsLoading) {
    if (modelsProviderStatusDirty) { renderModelsProviderStatus(); modelsProviderStatusDirty = false; }
    if (filterStatus) filterStatus.textContent = '';
    container.append(el('p', 'Loading cataloged models…', 'empty'));
    renderTalkFoldRuns();
    return;
  }
  if (modelsError) {
    renderModelsProviderStatus();
    modelsProviderStatusDirty = false;
    if (filterStatus) filterStatus.textContent = '';
    if ($('#models-count')) $('#models-count').textContent = '';
    container.append(el('p', `Foundation model catalog could not be loaded: ${modelsError}`, 'empty'));
    renderTalkFoldRuns();
    return;
  }
  const state = foundationModelState;
  const adapterState = virtualCellAdapterState;
  if (!state) {
    if (modelsProviderStatusDirty) { renderModelsProviderStatus(); modelsProviderStatusDirty = false; }
    if (filterStatus) filterStatus.textContent = '';
    container.append(el('p', 'Open Models & tools or click Refresh models to load the read-only catalog.', 'empty'));
    renderTalkFoldRuns();
    return;
  }
  if ($('#models-boundary') && state.epistemic_boundary) {
    $('#models-boundary').textContent = `${state.epistemic_boundary} (confirmatory_claim_allowed=false; clinical_or_cosmetic_intervention_authorized=false; scientific_review=${state.scientific_review}).`;
  }
  if (modelsProviderStatusDirty) {
    renderModelsProviderStatus();
    modelsProviderStatusDirty = false;
  }
  const area = $('#models-area')?.value || '';
  const repo = $('#models-repo')?.value || '';
  const category = $('#models-category')?.value || '';
  const allModels = state.models || [];
  const totalCount = state.total_count ?? allModels.length;
  const models = allModels.filter(model =>
    (!area || (model.research_desk_areas || []).includes(area))
    && (!repo || (model.target_portfolio_repos || []).includes(repo))
    && (!category || model.category === category)
  );
  if ($('#models-count')) $('#models-count').textContent = totalCount ? String(totalCount) : '';
  if (filterStatus) filterStatus.textContent = `${models.length} of ${totalCount} models`;
  if (!models.length) {
    container.append(el('p', 'No cataloged models match the current area, repo, or category filters.', 'empty'));
    renderTalkFoldRuns();
    return;
  }
  const adapterByModel = adapterState?.by_model_id || {};
  for (const model of models) {
    const card = el('article', null, 'model-bench-card');
    const heading = el('div', null, 'model-bench-card-heading');
    const adapter = adapterByModel[model.id];
    const isLiveCli = model.integration_status === 'live_cli_adapter';
    const statusCls = isLiveCli ? 'complete' : 'partial';
    const statusLabel = isLiveCli
      ? 'live cli adapter'
      : (adapter && model.integration_status === 'cataloged_link_and_route_only')
        ? 'opt-in adapter schema'
        : model.integration_status.replaceAll('_', ' ');
    heading.append(el('h3', model.name), badge(statusLabel, statusCls));
    const tags = el('div', null, 'status-strip');
    tags.append(badge(model.evidence_tier_ceiling, 'unreviewed'), badge(model.category.replaceAll('_', ' ')));
    if (model.license_review_required) tags.append(badge('License review required', 'web'));
    if (adapter) tags.append(badge(`adapter: ${adapter.adapter_id}`, isLiveCli ? 'complete' : 'partial'));
    card.append(heading, tags);
    card.append(el('p', `${model.organization} · ${model.upstream_id} · ${model.modality.replaceAll('_', ' ')}`, 'model-bench-id'));
    card.append(el('p', model.architecture));
    card.append(el('p', model.domain_notes, 'boundary'));
    card.append(el('p', `License: ${model.license}`, 'boundary'));
    card.append(el('p', `16 GB VRAM fit: ${model.local_16gb_vram_fit} · Routes: ${(model.provider_routes || []).join(', ')} · CLI: ${model.cli_entrypoint || 'catalog/route only'}`, 'model-bench-metric'));
    if (adapter) {
      card.append(el('p', `Adapter schema: ${adapter.request_schema} · Output dir: ${adapter.output_dir}`, 'model-bench-metric'));
      if (Array.isArray(adapter.dry_run_fixtures) && adapter.dry_run_fixtures.length) {
        card.append(el('p', `Dry-run fixture(s): ${adapter.dry_run_fixtures.join(', ')}`, 'boundary'));
      }
      if (Array.isArray(adapter.cli_commands) && adapter.cli_commands.length) {
        const cliWrap = el('div', null, 'model-cli-list');
        cliWrap.append(el('span', 'Opt-in CLI:', 'boundary'));
        const list = el('ul', null, 'model-cli-commands');
        for (const cmd of adapter.cli_commands) {
          const item = el('li');
          item.append(el('code', cmd));
          list.append(item);
        }
        cliWrap.append(list);
        card.append(cliWrap);
      }
    }
    card.append(el('p', `Research areas: ${(model.research_desk_areas || []).join(', ')} · Repos: ${(model.target_portfolio_repos || []).join(', ')}`, 'boundary'));
    if (Array.isArray(model.required_negative_controls) && model.required_negative_controls.length) {
      card.append(el('h4', 'Required negative controls'));
      const list = el('ul');
      for (const control of model.required_negative_controls) list.append(el('li', control));
      card.append(list);
    }
    if (Array.isArray(model.urls) && model.urls.length) {
      const links = el('div', null, 'row model-bench-links');
      for (const url of model.urls) links.append(safeLink(url, url));
      card.append(links);
    }
    container.append(card);
  }
  renderTalkFoldRuns();
}
function _tfFormatNumber(value, digits = 3) {
  return (typeof value === 'number' && Number.isFinite(value)) ? value.toFixed(digits) : '—';
}
function _tfMakeCell(tag, text, scope) {
  const cell = el(tag, text);
  if (scope && typeof cell.setAttribute === 'function') cell.setAttribute('scope', scope);
  else if (scope) cell.scope = scope;
  return cell;
}
function _syncModelsFilterOptions() {
  const areaSelect = $('#models-area');
  const repoSelect = $('#models-repo');
  const stillLoading = Boolean(modelsLoading || talkfoldRunsLoading);
  const areas = new Set(foundationModelState?.available_areas || []);
  const repos = new Set(foundationModelState?.available_repos || []);
  for (const b of (talkfoldRunState?.bundles || [])) {
    if (b?.verified === true) {
      if (b.research_area) areas.add(b.research_area);
      if (b.portfolio_repo) repos.add(b.portfolio_repo);
    }
  }
  if (areaSelect) {
    const prev = areaSelect.value;
    if (stillLoading && prev) areas.add(prev);
    areaSelect.replaceChildren(new Option('All research areas', ''));
    for (const area of [...areas].sort()) areaSelect.append(new Option(area, area));
    areaSelect.value = [...areaSelect.options].some(o => o.value === prev) ? prev : '';
  }
  if (repoSelect) {
    const prev = repoSelect.value;
    if (stillLoading && prev) repos.add(prev);
    repoSelect.replaceChildren(new Option('All portfolio repos', ''));
    for (const repo of [...repos].sort()) repoSelect.append(new Option(repo, repo));
    repoSelect.value = [...repoSelect.options].some(o => o.value === prev) ? prev : '';
  }
}
function _setTalkfoldLiveStatus(text) {
  const liveEl = $('#talkfold-runs-live-status');
  if (!liveEl) return;
  const next = String(text || '');
  if (typeof lastTalkfoldLiveText === 'undefined' || lastTalkfoldLiveText !== next) {
    lastTalkfoldLiveText = next;
    liveEl.textContent = next;
  }
}
function renderTalkFoldRuns() {
  const container = $('#talkfold-runs-records');
  const statusStrip = $('#talkfold-runs-status');
  if (!container) return;
  container.replaceChildren();
  if (statusStrip) statusStrip.replaceChildren();
  const tfError = typeof talkfoldRunsError !== 'undefined' ? talkfoldRunsError : null;
  const tfState = typeof talkfoldRunState !== 'undefined' ? talkfoldRunState : null;
  const tfLoading = typeof talkfoldRunsLoading !== 'undefined' ? talkfoldRunsLoading : modelsLoading;
  if (tfLoading) {
    _setTalkfoldLiveStatus('Loading verified TalkFold bundles…');
    container.append(el('p', 'Loading verified TalkFold bundles…', 'empty'));
    return;
  }
  if (tfError) {
    if (statusStrip) statusStrip.append(badge('TalkFold runs unavailable', 'error'));
    _setTalkfoldLiveStatus(`TalkFold runs unavailable: ${tfError}`);
    container.append(el('p', `TalkFold runs could not be loaded: ${tfError}`, 'empty'));
    return;
  }
  if (!tfState) {
    _setTalkfoldLiveStatus('');
    container.append(el('p', 'Open Models & tools or click Refresh runs to inspect verified TalkFold bundles.', 'empty'));
    return;
  }
  const area = $('#models-area')?.value || '';
  const repo = $('#models-repo')?.value || '';
  const filterActive = Boolean(area || repo);
  const allBundles = Array.isArray(tfState.bundles) ? tfState.bundles : [];
  const totalUnverified = allBundles.filter(b => b.verified !== true).length;
  const bundles = allBundles.filter(bundle => {
    if (!filterActive) return true;
    if (bundle.verified !== true) return false;
    if (area && bundle.research_area !== area) return false;
    if (repo && bundle.portfolio_repo !== repo) return false;
    return true;
  });
  const verifiedCount = bundles.filter(b => b.verified === true).length;
  const allVerified = bundles.length > 0 && verifiedCount === bundles.length;
  const statusCls = allVerified ? 'complete' : (verifiedCount > 0 ? 'partial' : 'unreviewed');
  const filterNote = filterActive
    ? ` (filtered by ${[area ? `area=${area}` : '', repo ? `repo=${repo}` : ''].filter(Boolean).join(', ')}; ${allBundles.length} total${totalUnverified ? `, ${totalUnverified} unverified hidden while filtering` : ''})`
    : '';
  const countLabel = allBundles.length
    ? `${verifiedCount} verified of ${bundles.length} shown bundle(s)${filterNote}`
    : (tfState.available ? '0 local TalkFold bundles' : 'No local TalkFold bundles yet');
  if (statusStrip) {
    statusStrip.append(
      badge(countLabel, statusCls),
      el('span', 'Receipt SHA-256 hashes verify file integrity; they do not establish biological validity.'),
    );
  }
  _setTalkfoldLiveStatus(countLabel);
  if (!allBundles.length) {
    container.append(el(
      'p',
      tfState.available
        ? 'No packaged TalkFold runs found under data/structures/talkfold/ yet.'
        : (tfState.message || 'No packaged TalkFold runs found under data/structures/talkfold/ yet.'),
      'empty',
    ));
    return;
  }
  if (!bundles.length) {
    container.append(el(
      'p',
      `No verified TalkFold bundles match the selected filters (${[area ? `area=${area}` : '', repo ? `repo=${repo}` : ''].filter(Boolean).join(', ')}).`,
      'empty',
    ));
    return;
  }
  let cardIdx = 0;
  for (const bundle of bundles) {
    cardIdx += 1;
    const card = el('article', null, 'model-bench-card talkfold-run-card');
    const heading = el('div', null, 'model-bench-card-heading');
    const title = bundle.verified ? `${bundle.target_id || bundle.bundle_id}` : `Unverified bundle (${bundle.bundle_id})`;
    heading.append(
      el('h4', title),
      badge(bundle.verified ? 'Receipt hashes match files' : 'Needs review', bundle.verified ? 'complete' : 'unreviewed'),
    );
    card.append(heading, el('p', `Bundle: ${bundle.bundle_id}`, 'model-bench-id'));
    if (!bundle.verified) {
      card.append(el('p', bundle.error || 'Receipt verification failed. Bundle files and metrics are withheld.', 'boundary'));
      container.append(card);
      continue;
    }
    const tags = el('div', null, 'status-strip');
    tags.append(
      badge(bundle.evidence_tier || 'in_silico_or_synthetic_only', 'unreviewed'),
      badge(bundle.license || 'LicenseRef-MITNC-1.0', 'web'),
      badge(`backbone: ${bundle.backbone}`, 'complete'),
      badge(`mode: ${String(bundle.execution_mode || '').replaceAll('_', ' ')}`),
      badge(`area: ${bundle.research_area}`),
    );
    if (bundle.portfolio_repo) tags.append(badge(`repo: ${bundle.portfolio_repo}`));
    if (bundle.is_noop) tags.append(badge('no-op control run', 'partial'));
    card.append(tags);
    card.append(el('p', `Seed ${bundle.seed_idx ?? 0} · Backend: ${bundle.backend}${bundle.api_provider ? ` (${bundle.api_provider})` : ''} · Created: ${bundle.created_utc || 'unknown'} · Compare: ${bundle.structure_compare_status || 'unknown'}`, 'model-bench-metric'));
    if (bundle.instruction) {
      card.append(el('p', `Prompt: ${bundle.instruction}`, 'talkfold-instruction'));
    }
    if (bundle.colab_cu_audit && typeof bundle.colab_cu_audit === 'object') {
      const cu = bundle.colab_cu_audit;
      const clearText = cu.sessions_clear_after === true
        ? 'yes'
        : (cu.sessions_clear_after === false ? 'no' : 'not recorded');
      const cuText = `Colab audit: ${cu.session_name || 'session'} (${cu.gpu || 'GPU'}) · delta ${_tfFormatNumber(cu.cu_delta, 4)} CU · sessions clear: ${clearText}`;
      card.append(el('p', cuText, 'boundary'));
    }
    const samples = Array.isArray(bundle.samples) ? bundle.samples : [];
    if (samples.length) {
      const capId = `tf-cap-${cardIdx}-${String(bundle.bundle_id).replace(/[^A-Za-z0-9_-]/g, '_')}`;
      const table = el('table', null, 'talkfold-samples-table');
      const caption = el('caption', `Unsteered baseline vs steered samples for ${bundle.target_id} (${bundle.bundle_id})`);
      caption.id = capId;
      const thead = el('thead');
      const headRow = el('tr');
      for (const label of ['Sample', 'Ranking score', 'CA RMSD vs baseline (Å)', 'CA RMSD vs PDB ref (Å)', 'Contact delta']) {
        headRow.append(_tfMakeCell('th', label, 'col'));
      }
      thead.append(headRow);
      const tbody = el('tbody');
      for (const sample of samples) {
        const row = el('tr');
        row.append(
          _tfMakeCell('th', `sample_${sample.sample_idx}`, 'row'),
          el('td', _tfFormatNumber(sample.ranking_score, 4)),
          el('td', _tfFormatNumber(sample.rmsd_vs_baseline_ca, 3)),
          el('td', _tfFormatNumber(sample.rmsd_vs_reference_ca, 3)),
          el('td', sample.contact_delta_vs_baseline === null || sample.contact_delta_vs_baseline === undefined ? '—' : String(sample.contact_delta_vs_baseline)),
        );
        tbody.append(row);
      }
      table.append(caption, thead, tbody);
      const wrap = el('div', null, 'table-wrap talkfold-table-wrap');
      wrap.tabIndex = 0;
      if (typeof wrap.setAttribute === 'function') {
        wrap.setAttribute('role', 'region');
        wrap.setAttribute('aria-labelledby', capId);
      }
      wrap.append(table);
      card.append(wrap);
    }
    const controls = Array.isArray(bundle.negative_controls) ? bundle.negative_controls : [];
    if (controls.length) {
      card.append(el('h5', 'Negative controls'));
      const list = el('ul', null, 'talkfold-controls-list');
      for (const ctrl of controls) {
        const li = el('li');
        const ctrlCls = ctrl.status === 'recorded' ? 'complete' : (ctrl.status === 'pending' ? 'partial' : '');
        li.append(badge(`${ctrl.kind}: ${ctrl.status}`, ctrlCls), el('span', ` ${ctrl.description}`));
        list.append(li);
      }
      card.append(list);
    }
    const outputs = Array.isArray(bundle.outputs) ? bundle.outputs : [];
    if (outputs.length) {
      const links = el('div', null, 'row model-bench-links');
      for (const fname of outputs) {
        const href = `/api/talkfold/artifact/${encodeURIComponent(bundle.bundle_id)}/${encodeURIComponent(fname)}`;
        const link = safeLink(fname, href);
        if (typeof link.setAttribute === 'function') {
          link.setAttribute('aria-label', `${fname} (${bundle.bundle_id})`);
        }
        links.append(link);
      }
      card.append(links);
    }
    container.append(card);
  }
}
let adapterModelsError = null;
async function refreshTalkFoldRuns() {
  const tfGen = ++talkfoldRequestGeneration;
  if (typeof AbortController !== 'undefined') {
    talkfoldAbortController?.abort?.();
    talkfoldAbortController = new AbortController();
  }
  const signal = talkfoldAbortController?.signal;
  const tfBtn = $('#refresh-talkfold-runs');
  if (tfBtn) tfBtn.disabled = true;
  talkfoldRunsLoading = true;
  talkfoldRunState = null;
  talkfoldRunsError = null;
  renderTalkFoldRuns();
  try {
    const tfResult = await api('/api/talkfold/runs', undefined, signal ? { signal } : undefined);
    if (tfGen !== talkfoldRequestGeneration) return { ok: false, stale: true };
    talkfoldRunsLoading = false;
    talkfoldRunState = tfResult;
    talkfoldRunsError = null;
    _syncModelsFilterOptions();
    renderTalkFoldRuns();
    return { ok: true, error: null };
  } catch (error) {
    if (tfGen !== talkfoldRequestGeneration || error?.name === 'AbortError') return { ok: false, stale: true };
    talkfoldRunsLoading = false;
    talkfoldRunState = null;
    talkfoldRunsError = error?.message || 'Request failed';
    _syncModelsFilterOptions();
    renderTalkFoldRuns();
    return { ok: false, error: talkfoldRunsError };
  } finally {
    if (tfBtn && tfGen === talkfoldRequestGeneration) tfBtn.disabled = false;
  }
}
function _updateModelsPartialNotice() {
  const warnings = [];
  if (modelsError) warnings.push(modelsError);
  if (adapterModelsError) warnings.push(`Virtual-cell adapter metadata could not be loaded: ${adapterModelsError}`);
  if (talkfoldRunsError) warnings.push(`TalkFold run bundles could not be loaded: ${talkfoldRunsError}`);
  if (warnings.length) {
    notice(warnings.join(' · '), true);
  } else if (!modelsLoading && !talkfoldRunsLoading && typeof clearNotice === 'function') {
    clearNotice();
  }
}
async function refreshFoundationModels() {
  const generation = ++modelsRequestGeneration;
  if (typeof AbortController !== 'undefined') {
    modelsAbortController?.abort?.();
    modelsAbortController = new AbortController();
  }
  const signal = modelsAbortController?.signal;
  const button = $('#refresh-models');
  if (button) button.disabled = true;
  modelsLoading = true;
  modelsError = null;
  adapterModelsError = null;
  foundationModelState = null;
  virtualCellAdapterState = null;
  modelsProviderStatusDirty = true;
  renderFoundationModels();

  // Start TalkFold runs fetch independently so it never head-of-line blocks the static catalog or #refresh-models
  const tfPromise = refreshTalkFoldRuns().then((tfOutcome) => {
    if (generation !== modelsRequestGeneration) return tfOutcome;
    if (tfOutcome && !tfOutcome.stale && !modelsLoading) {
      _updateModelsPartialNotice();
    }
    return tfOutcome;
  });

  let catalogError = null;
  let adapterError = null;
  try {
    const reqOpts = signal ? { signal } : undefined;
    const [result, adaptersResult] = await Promise.all([
      api('/api/foundation-models', undefined, reqOpts).catch(error => { catalogError = error; return null; }),
      api('/api/virtual-cell-adapters', undefined, reqOpts).catch(error => { adapterError = error; return null; }),
    ]);
    if (generation !== modelsRequestGeneration) return;
    modelsLoading = false;
    foundationModelState = result;
    virtualCellAdapterState = adaptersResult;
    modelsError = catalogError ? (catalogError.message || 'Request failed') : null;
    adapterModelsError = (adapterError && adapterError?.name !== 'AbortError')
      ? (adapterError.message || 'request failed')
      : null;
    modelsProviderStatusDirty = true;
    _syncModelsFilterOptions();
    renderFoundationModels();

    const warnings = [];
    if (adapterModelsError) {
      warnings.push(`Virtual-cell adapter metadata could not be loaded: ${adapterModelsError}`);
    }
    if (talkfoldRunsError) {
      warnings.push(`TalkFold run bundles could not be loaded: ${talkfoldRunsError}`);
    }
    if (catalogError) {
      if (warnings.length) {
        throw new Error([catalogError.message || 'Request failed', ...warnings].join(' · '));
      }
      throw catalogError;
    }
    if (warnings.length) {
      notice(warnings.join(' · '), true);
    } else if (!talkfoldRunsLoading && typeof clearNotice === 'function') {
      clearNotice();
    }
    void tfPromise;
  } finally {
    if (button && generation === modelsRequestGeneration) button.disabled = false;
  }
}
// @test-export:models:end
const researchTemplates = {
  question: {question:'',scope:'Species or model, exact source groups, and observed interval.',claim_boundary:'What this question could and could not establish.',hypotheses:[{id:'h1',prediction:'Prediction that would favor the first explanation.',falsifier:'Observation that would count against it.'},{id:'h2',prediction:'A different measurable prediction for a competing explanation.',falsifier:'Observation that would count against it.'}],source_refs:[]},
  dataset_card: {citation:'',source_url:'',access_status:'public_open',license:'',scope:'Data provenance and intended comparison.',species_or_model:'',stage_or_interval:'',data_granularity:'unknown',files:[{path:'replace-with-exact-relative-filename.csv',format:'csv',sha256:null,rows:null}],unit_hierarchy:[{level:'replace-with-source-unit-level',kind:'donor, embryo, culture, or source-defined group',source_field:'exact source column or not reported',identity_status:'not_reported'}],independent_unit_level:'not_reported',observed_quantities:[],groups:[],missingness:'Describe source-reported missingness or state not reported.',exclusions:'Describe recorded exclusions or state not reported.'},
  plan_freeze: {plan_revision_id:'paste-current-analysis-plan-revision-id',method:{owner_repository:'sibling repository that owns the method',revision:'40-character git commit, or empty if not pinned',version:'',entry_point:'Describe the exact command. The Desk never runs it.',preprocessing:'State fixed preprocessing, or none.',parameters:'Fixed settings and random seeds.'},split:{grouping_unit:'the independent unit, e.g. donor or source well',development_group_ids:[],final_test_group_ids:[]},primary_metric:{name:'',direction:'lower_is_better',baseline:''},results_inspected_before_freeze:false,inspection_statement:''},
  holdout_access: {freeze_revision_id:'paste-freeze-revision-id',scope:'development',action:'evaluate',actor:'who or what accessed the groups (self-reported)',reference:'run id, receipt hash or command',note:''},
  evaluation_binding: {freeze_revision_id:'paste-freeze-revision-id',adapter:'regenbench-metrics/1',stage:'development',receipt_path:'a .json receipt under data/, studies/ or projects/'},
  analysis_plan: {question_revision_id:'paste-saved-question-revision-id',dataset_revision_ids:['paste-saved-dataset-card-revision-id'],estimand:'Define the quantity or comparison the analysis targets.',primary_outcome:{endpoint:'',unit:'',timepoint:'',comparator:'',independent_unit:''},alternatives:[{hypothesis_id:'h1',prediction:'Expected measurable outcome under explanation h1.'},{hypothesis_id:'h2',prediction:'Different expected measurable outcome under explanation h2.'}],baseline:'Name a simple comparator and its exact inputs.',split:'State the independent-unit split or why no split is possible.',uncertainty:'State the uncertainty summary and its unit of replication.',missingness_rule:'State how missing records and unavailable endpoints will be handled.',confounding:'Name source-specific confounders and the planned sensitivity checks.',falsification_rule:'State what result would count against the favored explanation.',ambiguity_rule:'State what remains unresolved if alternatives make similar predictions.',analysis_status:'exploratory'},
  rerun_spec: {schema_version:1,entry_point:'regenbench-regress/1',producer:{repository:'regen-benchmark-kit',commit:'0000000000000000000000000000000000000000'},input:{path:'examples/nist_ipsc/data/features.csv',sha256:'e055bf31bc6d08594b9010625a779d027821c2333cb369e7247c011c81158645'},receipt:{path:'studies/frozen-evaluation-example/inputs/nist_ipsc_regression_metrics.json',sha256:'7cd440e0ff4c66975966712015c974a6d866e574fba0859506a404f158391f7c'},arguments:{group_by:'source_well',target:'reference_nuclear_fraction',seed:0}}
};
function researchRecordTemplate() {
  const type = $('#research-record-type').value;
  $('#research-record-content').value = JSON.stringify(researchTemplates[type],null,2);
  $('#research-record-content').placeholder = '';
}
function switchTab(tab) {
  activeTab = tab;
  $$('.view').forEach(view => { view.hidden = view.id !== tab; });
  $$('[data-tab]').forEach(button => { button.classList.toggle('active', button.dataset.tab === tab); button.setAttribute('aria-current',button.dataset.tab === tab ? 'page' : 'false'); });
}
function updateResearchRevisionBanner(labelText = '') {
  const banner = $('#research-revision-banner');
  const label = $('#research-revision-label');
  const form = $('#research-record-form');
  if (!banner || !form) return;
  const familyId = form.elements.family_id?.value || '';
  if (!familyId) {
    banner.hidden = true;
    if (label) label.textContent = '';
    return;
  }
  const target = labelText || form.elements.title?.value || form.elements.supersedes_revision_id?.value || familyId;
  if (label) label.textContent = `Drafting next revision of ${target}`;
  banner.hidden = false;
}
function clearResearchRevision(resetType = false) {
  const form = $('#research-record-form');
  if (!form) return;
  form.elements.family_id.value = '';
  form.elements.supersedes_revision_id.value = '';
  if (resetType) {
    form.reset();
    form.elements.family_id.value = '';
    form.elements.supersedes_revision_id.value = '';
    researchEditorType = 'question';
    researchRecordTemplate();
  }
  updateResearchRevisionBanner();
}
function startFrozenRecord(type, content, title) {
  const form=$('#research-record-form');form.reset();form.elements.family_id.value='';form.elements.supersedes_revision_id.value='';
  updateResearchRevisionBanner();
  form.elements.record_type.value=type;researchEditorType=type;form.elements.title.value=title;
  $('#research-record-content').value=JSON.stringify({...researchTemplates[type],...content},null,2);$('#research-record-content').placeholder='';
  switchTab('study-design');form.elements.title.focus();
}
const claimLabels={holdout_sealed:'Final-test groups sealed',single_final_evaluation_recorded:'Single final evaluation recorded',holdout_reused_not_independent:'Final-test groups reused',holdout_compromised:'Holdout compromised',ledger_integrity_failed:'Ledger integrity failed',exploratory_only:'Exploratory only',retrospective_not_confirmatory:'Retrospective, not confirmatory',assessment_failed:'Assessment failed'};
function claimClass(status){return ['holdout_compromised','ledger_integrity_failed','assessment_failed'].includes(status)?'error':status==='single_final_evaluation_recorded'?'complete':'partial';}
function renderFrozenDetails(record,card){
  const body=record.content;
  if(record.record_type==='plan_freeze'){
    const assessment=record.freeze_assessment||{},ledger=assessment.ledger||{},pins=record.pins_resolve||{};
    const status=badge(`freeze ${body.freeze_status}`,body.freeze_status==='confirmatory'?'complete':'partial');
    card.querySelector('.section-heading').append(status,badge(claimLabels[assessment.claim_status]||assessment.claim_status||'unassessed',claimClass(assessment.claim_status)));
    card.append(el('p',`Frozen ${new Date(body.frozen_utc).toLocaleString()} · ${body.split.development_group_ids.length} development and ${body.split.final_test_group_ids.length} sealed final-test ${body.split.grouping_unit} groups · split SHA-256 ${body.split.split_sha256}`,'method-note'));
    card.append(el('p',`Method ${body.method.owner_repository} @ ${body.method.revision||'revision not pinned'}${body.method.version?` (version ${body.method.version})`:''} · primary metric ${body.primary_metric.name} (${body.primary_metric.direction.replaceAll('_',' ')}) against ${body.primary_metric.baseline}`,'method-note'));
    card.append(el('p',`Pinned plan, question and dataset revisions resolve: ${pins.all_resolve?'yes':'NO'}${pins.plan_superseded_since_freeze?' · the plan has been revised since this freeze (this freeze still pins the original)':''}${pins.missing_revision_ids?.length?` · missing ${pins.missing_revision_ids.join(', ')}`:''}${pins.changed_revision_ids?.length?` · changed ${pins.changed_revision_ids.join(', ')}`:''}`,pins.all_resolve?'method-note':'boundary'));
    if(body.confirmatory_blockers?.length){const list=el('ul');body.confirmatory_blockers.forEach(item=>list.append(el('li',item)));card.append(el('h4','Why this freeze is not confirmatory'),list);}
    card.append(el('p',`Access ledger: ${ledger.n_events??0} event(s) · head ${ledger.head_sha256||'none'} · chain ${ledger.chain_valid===false?'BROKEN':'intact'} · final-test accesses ${ledger.n_final_test_events??0}`,ledger.chain_valid===false?'boundary':'method-note'));
    (ledger.chain_problems||[]).forEach(item=>card.append(el('p',item,'boundary')));
    if(assessment.violations?.length){const list=el('ul');assessment.violations.forEach(item=>list.append(el('li',`${item.id.replaceAll('_',' ')}: ${item.detail}`)));card.append(el('h4','Recorded holdout problems'),list);}
    if(assessment.bindings?.length){const list=el('ul');assessment.bindings.forEach(item=>list.append(el('li',`${item.stage} stage · ${item.binding_status.replaceAll('_',' ')} · receipt ${item.receipt_sha256}`)));card.append(el('h4','Bound receipts'),list);}
    card.append(el('p',`The record supports a confirmatory claim: ${assessment.record_supports_confirmatory_claim?'yes':'no'}. This is procedural bookkeeping. It does not show that the analysis was correct, that a receipt is genuine, or that any biological effect exists.`,'boundary'));
    const row=el('div',null,'row'),access=el('button','Record access'),bind=el('button','Bind receipt');access.type=bind.type='button';
    access.addEventListener('click',()=>startFrozenRecord('holdout_access',{freeze_revision_id:record.revision_id,expected_previous_event_sha256:ledger.head_sha256||null},'Holdout access'));
    bind.addEventListener('click',()=>startFrozenRecord('evaluation_binding',{freeze_revision_id:record.revision_id},'Receipt binding'));
    row.append(access,bind);card.append(row);
  } else if(record.record_type==='holdout_access'){
    card.append(el('p',`#${body.sequence} · ${body.scope.replaceAll('_',' ')} · ${body.action.replaceAll('_',' ')} · actor ${body.actor} (self-reported) · ${new Date(body.recorded_utc).toLocaleString()} · follows ${body.previous_event_sha256||'the start of the ledger'}`,'method-note'));
    if(body.reference||body.note)card.append(el('p',[body.reference,body.note].filter(Boolean).join(' · '),'method-note'));
  } else if(record.record_type==='evaluation_binding'){
    card.querySelector('.section-heading').append(badge(body.binding_status.replaceAll('_',' '),body.binding_status==='mismatch'?'error':body.binding_status==='bound_prospective'?'complete':'partial'));
    card.append(el('p',`${body.stage.replaceAll('_',' ')} stage · ${body.adapter} · receipt ${body.receipt.filename} (${body.receipt.bytes} bytes) SHA-256 ${body.receipt.sha256}`,'method-note'));
    const list=el('ul');body.checks.forEach(item=>list.append(el('li',`${item.id.replaceAll('_',' ')}: ${item.status}. ${item.detail}`)));card.append(el('h4','Checks'),list);
  }
}
function renderStudyRecords() {
  const container=$('#research-records');container.replaceChildren();
  $('#study-design-count').textContent=workspace.research_record_counts?.[selected] || '';
  $('#research-record-total').textContent=researchRecordTotal ? `${researchRecordTotal} immutable revisions` : 'No revisions yet';
  if(!researchRecords.length){container.append(el('p','No research-design records in this area yet. Save a question, a dataset card, then a plan that links their exact revision IDs; freeze the plan before any run.','empty'));}
  for(const record of researchRecords){
    const card=el('article',null,'finding'),heading=el('div',null,'section-heading');
    const isFrozen=frozenRecordTypes.has(record.record_type);
    heading.append(el('h3',record.title),badge(isFrozen?record.record_type.replaceAll('_',' '):`${record.record_type.replaceAll('_',' ')} · revision ${record.revision_number}`,isFrozen?'':record.is_current_revision?'complete':'unreviewed'));
    if(record.content_integrity_valid===false)heading.append(badge('Content hash mismatch','unreviewed'));
    if(record.stale_dependency_revision_ids?.length)heading.append(badge('Plan dependencies changed','partial'));
    card.append(heading,el('p',`Revision ${record.revision_id} · SHA-256 ${record.content_sha256}`,'model-bench-id'));
    card.append(el('p',`${record.record_state} · citations were not fetched · created ${new Date(record.created_utc).toLocaleString()}`,'method-note'));
    if(record.stale_dependency_revision_ids?.length)card.append(el('p',`Superseded input revisions: ${record.stale_dependency_revision_ids.join(', ')}`,'boundary'));
    if(isFrozen&&record.content_integrity_valid!==false)renderFrozenDetails(record,card);
    if(record.data_qualification_gaps?.length){const list=el('ul');record.data_qualification_gaps.forEach(item=>list.append(el('li',item)));card.append(el('h4','Data qualification gaps'),list);}
    const details=el('details'),summary=el('summary','Inspect exact structured content'),pre=el('pre',JSON.stringify(record.content,null,2));details.append(summary,pre);card.append(details);
    if(!isFrozen&&record.is_current_revision&&record.content_integrity_valid!==false){const button=el('button','Create next revision');button.type='button';button.addEventListener('click',()=>{
      const form=$('#research-record-form');form.elements.record_type.value=record.record_type;form.elements.title.value=record.title;
      researchEditorType=record.record_type;
      form.elements.family_id.value=record.family_id;form.elements.supersedes_revision_id.value=record.revision_id;
      $('#research-record-content').value=JSON.stringify(record.content,null,2);$('#research-record-content').placeholder='';
      updateResearchRevisionBanner(`${record.title} (revision ${record.revision_number})`);
      $('#research-record-type').focus();switchTab('study-design');
    });card.append(button);}
    container.append(card);
  }
  const pagination=$('#research-record-pagination');pagination.replaceChildren();
  const pages=Math.max(1,Math.ceil(researchRecordTotal/20));
  if(researchRecordTotal>20){const previous=el('button','Previous');previous.disabled=researchRecordPage===0;previous.addEventListener('click',task(()=>loadResearchRecords(researchRecordPage-1)));
    const next=el('button','Next');next.disabled=researchRecordPage+1>=pages;next.addEventListener('click',task(()=>loadResearchRecords(researchRecordPage+1)));
    pagination.append(previous,el('span',`Page ${researchRecordPage+1} of ${pages}`),next);}
}
async function loadResearchRecords(page=0) {
  const blueprintAtStart=selected,params=new URLSearchParams({blueprint_id:selected,offset:String(page*20),limit:'20'});
  $('#research-records').replaceChildren(el('p','Loading study design records…','empty'));
  const result=await api(`/api/research-records?${params}`);
  if(selected!==blueprintAtStart)return;
  researchRecordBlueprint=selected;researchRecordPage=page;researchRecords=result.records;researchRecordTotal=result.total;renderStudyRecords();
}
async function getRun(id, status) {
  const cached = runCache.get(id);
  if (cached && !busy.has(cached.status) && (!status || status === cached.status)) return cached;
  const run = await api(`/api/run/${id}`); runCache.set(id, run); return run;
}
function areaNavigation() {
  $('#areas').replaceChildren();
  workspace.blueprints.forEach((blueprint, index) => {
    const button = el('button');
    button.append(el('span',String(index+1).padStart(2,'0'),'area-number'),el('span',blueprint.title));
    button.classList.toggle('active', blueprint.id === selected);
    button.setAttribute('aria-current',blueprint.id === selected ? 'page' : 'false');
    button.addEventListener('click',task(async () => { selected = blueprint.id; chemistryRun = null; await renderArea(); }));
    $('#areas').append(button);
  });
}
function renderBlueprint() {
  const blueprint = current();
  $('#blueprint-fields').replaceChildren();
  for (const [field, label] of Object.entries(labels)) {
    const wrapper = el('label', label, ['question','desired_changes','falsifier'].includes(field) ? 'full' : '');
    const input = el(['title','area','query'].includes(field) ? 'input' : 'textarea');
    input.name = field; input.value = blueprint[field] || ''; input.maxLength = 4000;
    if (input.tagName === 'TEXTAREA') input.rows = 3;
    if (field === 'title') input.required = true;
    wrapper.append(input); $('#blueprint-fields').append(wrapper);
  }
}
function renderFindings() {
  const container = $('#findings'); container.replaceChildren();
  const findings = workspace.findings.filter(f => f.blueprint_id === selected)
    .sort((a, b) => (a.priority ?? 100) - (b.priority ?? 100));
  for (const finding of findings) {
    const article = el('article', null, 'finding');
    article.append(badge(`${finding.design} · ${finding.date}`),el('h3',finding.title),el('p',finding.claim),el('p',finding.boundary,'boundary'),safeLink('Primary source',finding.url));
    container.append(article);
  }
  if (!findings.length) container.append(el('div','No reviewed starting point for this area yet.','empty'));
}
function modelNumber(value) {
  return typeof value === 'number' && Number.isFinite(value) ? value.toPrecision(4) : 'not reported';
}
function parseModelTrajectory(text) {
  const lines = text.split(/\r?\n/);
  const header = (lines.shift() || '').split(',');
  const indexes = Object.fromEntries(['dimensionless_time','power_source','sensor_sampled','sensor_reading']
    .map(name => [name,header.indexOf(name)]));
  if (Object.values(indexes).some(index => index < 0)) throw new Error('Trajectory is missing required plot columns.');
  const rows = [];
  let previous = -Infinity;
  for (const line of lines) {
    if (!line) continue;
    if (rows.length >= 50402) throw new Error('Trajectory exceeds the plot row limit.');
    const columns = line.split(',');
    const time = Number(columns[indexes.dimensionless_time]);
    const power = columns[indexes.power_source];
    const sampledText = columns[indexes.sensor_sampled];
    const readingText = columns[indexes.sensor_reading];
    const reading = readingText === '' ? null : Number(readingText);
    if (!Number.isFinite(time) || time <= previous || !['wall','backup','none'].includes(power)
        || !['True','False'].includes(sampledText)
        || (reading !== null && (!Number.isFinite(reading) || Math.abs(reading) > 1e12))) {
      throw new Error('Trajectory contains an invalid dimensionless time, power label, or reading.');
    }
    const sampled = sampledText === 'True';
    if (!sampled && reading !== null) throw new Error('An unscheduled trajectory row contains a reading.');
    rows.push({time,power,sampled,reading});
    previous = time;
  }
  if (rows.length < 2) throw new Error('Trajectory does not contain enough rows to plot.');
  return rows;
}
function drawModelTrajectory(canvas, rows) {
  const measuredWidth = canvas.clientWidth || canvas.parentElement?.clientWidth || (canvas.closest('.model-bench-card')?.clientWidth ? canvas.closest('.model-bench-card').clientWidth - 36 : 0) || 760;
  const width = Math.max(240, Math.floor(measuredWidth)), height = 260;
  const scale = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = Math.round(width * scale); canvas.height = Math.round(height * scale);
  canvas.style.height = `${height}px`;
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label','Dimensionless synthetic sensor readings over time. Shaded intervals indicate backup power or no power.');
  const context = canvas.getContext('2d');
  context.setTransform(scale,0,0,scale,0,0);
  context.fillStyle = '#fff'; context.fillRect(0,0,width,height);
  const margin = {left:58,right:16,top:16,bottom:38};
  const plotWidth = width-margin.left-margin.right, plotHeight = height-margin.top-margin.bottom;
  const readings = rows.filter(row => row.sampled && row.reading !== null).map(row => row.reading);
  if (!readings.length) throw new Error('This fixture has no usable sensor readings to plot.');
  let low = Infinity, high = -Infinity;
  for (const value of readings) { low=Math.min(low,value); high=Math.max(high,value); }
  if (low === high) { low -= 0.5; high += 0.5; }
  const firstTime = rows[0].time, lastTime = rows[rows.length-1].time;
  const x = time => margin.left+(time-firstTime)/(lastTime-firstTime)*plotWidth;
  const y = value => margin.top+(high-value)/(high-low)*plotHeight;
  for (let index=0; index<rows.length-1; index++) {
    const row=rows[index], next=rows[index+1];
    if (row.power === 'wall') continue;
    context.fillStyle = row.power === 'none' ? 'rgba(177,75,61,.12)' : 'rgba(51,116,160,.12)';
    context.fillRect(x(row.time),margin.top,Math.max(1,x(next.time)-x(row.time)),plotHeight);
  }
  context.strokeStyle='#dce2e0'; context.lineWidth=1;
  context.font='10px Segoe UI, Arial, sans-serif'; context.fillStyle='#67736f';
  for (let tick=0;tick<=4;tick++) {
    const fraction=tick/4, yy=margin.top+fraction*plotHeight;
    context.beginPath(); context.moveTo(margin.left,yy); context.lineTo(width-margin.right,yy); context.stroke();
    context.fillText((high-fraction*(high-low)).toPrecision(3),4,yy+3);
  }
  context.strokeStyle='#426e5d'; context.lineWidth=1.8; context.beginPath();
  let active=false;
  for (const row of rows) {
    if (!row.sampled) continue;
    if (row.reading === null) { active=false; continue; }
    if (!active) { context.moveTo(x(row.time),y(row.reading)); active=true; }
    else context.lineTo(x(row.time),y(row.reading));
  }
  context.stroke();
  context.fillStyle='#146b55';
  for (const row of rows) {
    if (!row.sampled || row.reading === null) continue;
    context.beginPath(); context.arc(x(row.time),y(row.reading),2.2,0,Math.PI*2); context.fill();
  }
  context.fillStyle='#67736f'; context.textAlign='left'; context.fillText(modelNumber(firstTime),margin.left,height-12);
  context.textAlign='right'; context.fillText(modelNumber(lastTime),width-margin.right,height-12);
  context.textAlign='center'; context.fillText('dimensionless time',margin.left+plotWidth/2,height-2);
  context.save(); context.translate(13,margin.top+plotHeight/2); context.rotate(-Math.PI/2);
  context.fillText('sensor reading (dimensionless)',0,0); context.restore();
  return {scheduled:rows.filter(row=>row.sampled).length,usable:readings.length,missing:rows.filter(row=>row.sampled&&row.reading===null).length};
}
async function showModelTrajectory(bundleId, section, button) {
  if (!section.hidden) {
    section.hidden = true;
    button.textContent = 'Show synthetic trajectory';
    button.setAttribute('aria-expanded', 'false');
    return;
  }
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
  try {
    let rows = trajectoryCache.get(bundleId);
    if (!rows) {
      const response = await fetch(`/api/ectogenesis/model-artifact/${encodeURIComponent(bundleId)}/trajectory.csv`);
      if (!response.ok) throw new Error(`Trajectory could not be loaded (${response.status}).`);
      const csv = await response.text();
      if (csv.length > 12_000_000) throw new Error('Trajectory exceeds the 12 MB display limit.');
      rows = parseModelTrajectory(csv); trajectoryCache.set(bundleId, rows);
    }
    section.replaceChildren();
    const canvas = el('canvas', null, 'model-bench-chart');
    const summaryEl = el('p', '', 'boundary');
    section.append(canvas, summaryEl);
    section.hidden = false;
    const summary = drawModelTrajectory(canvas, rows);
    summaryEl.textContent = `${summary.usable} of ${summary.scheduled} scheduled readings were usable · ${summary.missing} gaps. Values and time are dimensionless; light blue marks backup power and light red marks no power.`;
    button.textContent = 'Hide synthetic trajectory';
    button.setAttribute('aria-expanded', 'true');
  } catch (error) {
    section.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    throw error;
  } finally {
    button.disabled = false;
    button.removeAttribute('aria-busy');
  }
}
function renderModelBench() {
  const state = modelArtifactState, status = $('#model-bench-status'), container = $('#model-bench-cards');
  container.replaceChildren();
  if (!state) {
    $('#model-bench-comparison').hidden = true;
    status.replaceChildren(badge('Reports have not been loaded','unreviewed'));
    $('#model-bench-count').textContent = '';
    return;
  }
  const verified = (state.bundles || []).filter(bundle => bundle.verified === true);
  $('#model-bench-count').textContent = verified.length ? String(verified.length) : '';
  status.replaceChildren(badge(state.available ? `${verified.length} hash-matched bundles` : 'Sibling artifact folder not mounted',state.available ? 'complete' : 'unreviewed'),el('span',state.message || ''));
  renderModelBenchComparison(verified);
  if (!state.bundles?.length) {
    container.append(el('p',state.available
      ? 'No recognized receipt-bearing reports are available yet. Generate an evidence, simulation, identifiability, design-sweep, or transport-verification bundle in artificial-womb-models/artifacts, then refresh.'
      : (state.message || 'The sibling artifact folder is not mounted.'),'empty'));
    return;
  }
  for (const bundle of state.bundles) {
    const card = el('article',null,'model-bench-card');
    const heading = el('div',null,'model-bench-card-heading');
    heading.append(el('h3',bundle.label || 'Local bundle'),badge(bundle.verified ? 'Receipt hashes match files' : 'Needs review',bundle.verified ? 'complete' : 'unreviewed'));
    card.append(heading,el('p',`Bundle: ${bundle.bundle_id}`,'model-bench-id'));
    if (!bundle.verified) {
      card.append(el('p',bundle.error || 'The bundle did not pass the receipt check. Files are not exposed in this view.','boundary'));
      container.append(card);
      continue;
    }
    const summary = bundle.summary || {};
    if (bundle.bundle_kind === 'reviewed_evidence_map') {
      card.append(el('p',`${summary.source_count ?? '—'} sources · ${summary.claim_count ?? '—'} claims · ${summary.requirement_count ?? '—'} requirements`));
      if (summary.reviewed_on) card.append(el('p',`Ledger review date: ${summary.reviewed_on}. Review and update it before relying on a source card.`,'boundary'));
      const intervalComponents=Array.isArray(summary.interval_components)?summary.interval_components:[];
      if(intervalComponents.length){
        const table=el('table',null,'model-bench-verification-table'),thead=el('thead'),head=el('tr'),tbody=el('tbody');
        for(const label of ['Claim / source','Axis','Claim bounds'])head.append(thCol(label));
        thead.append(head);
        for(const component of intervalComponents){
          const row=el('tr');
          const label=`${component.claim_id||'claim'} · ${component.source_ids||'source not recorded'}`;
          const bounds=`${modelNumber(component.minimum)}–${modelNumber(component.maximum)} ${component.unit||'unit not recorded'}`;
          row.append(thRow(label),el('td',String(component.axis??'not reported')),el('td',bounds));
          tbody.append(row);
        }
        table.append(thead,tbody);
        card.append(wrapTable(table,'Structured interval components'));
        if(summary.interval_components_truncated)card.append(el('p','Showing the first 100 structured interval components. Open the receipt-verified evidence report for the complete ledger.','boundary'));
        card.append(el('p','The desk checks that claim bounds stay inside linked source bounds on the same axis and exact unit. This validates curated ledger structure; it does not verify transcription against the publication.','boundary'));
      }
      const transitions=Array.isArray(summary.transitions)?summary.transitions:[];
      if(transitions.length){
        card.append(el('h4','Developmental stage transitions'));
        const table=el('table',null,'model-bench-verification-table'),thead=el('thead'),head=el('tr'),tbody=el('tbody');
        for(const label of ['Transition','Species / model','Same-unit continuity','Source unit IDs','Source locator','Evidence needed','Boundary'])head.append(thCol(label));
        thead.append(head);
        for(const item of transitions){
          const row=el('tr');
          const values=[`${item.from_stage||item.from_stage_id} → ${item.to_stage||item.to_stage_id}`,item.species,String(item.continuity_state||'not reported').replaceAll('_',' '),item.unit_ids||'not reported',item.source_locations||item.source_ids||'no source linked',item.required_observation,item.boundary];
          row.append(thRow(String(values[0]??'not reported')));
          for(const value of values.slice(1))row.append(el('td',String(value??'not reported')));
          tbody.append(row);
        }
        table.append(thead,tbody);
        card.append(wrapTable(table,'Developmental stage transitions'));
        if(summary.transitions_truncated)card.append(el('p','Showing the first 100 transition edges. Open the receipt-verified report for the complete map.','boundary'));
        card.append(el('p','The desk checks stage, species, source-class, locator, claim and unit-ID bindings. This does not verify source transcription or establish a complete gestation path.','boundary'));
      }else{
        card.append(el('p','No explicit stage-transition records were included in this evidence report.','boundary'));
      }
    } else if (bundle.bundle_kind === 'developmental_observation_intake') {
      card.append(el('p',`${summary.title || summary.dataset_id || 'Dataset'} · source revision ${summary.source_revision_id || 'not recorded'} · source state ${summary.source_review_status || 'not recorded'}`));
      card.append(el('p',`${summary.n_observation_records ?? '—'} records in ${summary.n_exact_comparison_groups ?? '—'} exact-source/unit groups · ${summary.n_transitions ?? '—'} recorded transitions · ${summary.n_continuity_not_reported ?? '—'} with continuity not reported.`));
      const sourceBytes=summary.source_file_verification||{};
      card.append(el('p',`Local source bytes: ${sourceBytes.status||'not reported'} · ${sourceBytes.n_verified??0} matched · ${sourceBytes.n_mismatched??0} mismatched · ${sourceBytes.n_not_checked??'—'} not checked · ${sourceBytes.bytes_hashed??0} bytes read.`,'model-bench-metric'));
      card.append(el('p','Source files stay outside the bundle. A receipt covers the dataset JSON and generated reports; recheck local files after they change. Hash matching does not establish source rights, transcription accuracy or eligibility.','boundary'));
      card.append(el('p',`Analysis eligibility: ${summary.analysis_eligibility || 'requires source-specific review'}. Identifier counts do not verify biological units, and this intake did not perform an assay or pool measurements.`,'boundary'));
      const groups = Array.isArray(summary.groups) ? summary.groups : [];
      if (groups.length) {
        const table=el('table',null,'model-bench-verification-table'),thead=el('thead'),head=el('tr'),tbody=el('tbody');
        for(const label of ['Species','Stage / interval','Endpoint / reported unit','Source file','Records','Distinct unit keys'])head.append(thCol(label));
        thead.append(head);
        for(const group of groups.slice(0,100)){
          const row=el('tr');
          const vals=[group.species,`${group.stage_track} · ${group.interval_label} (${group.interval_unit})`,`${group.endpoint} · ${group.unit}`,group.source_artifact_id,group.n_records,group.n_distinct_reported_unit_keys];
          row.append(thRow(String(vals[0] ?? 'not reported')));
          for(const value of vals.slice(1))row.append(el('td',String(value ?? 'not reported')));
          tbody.append(row);
        }
        table.append(thead,tbody);
        card.append(wrapTable(table,'Exact comparison groups'));
        if(summary.groups_truncated)card.append(el('p',`Showing 100 of ${summary.n_exact_comparison_groups} groups. Download the complete CSV for review.`,'boundary'));
      }
      if(Array.isArray(summary.warnings))summary.warnings.forEach(item=>card.append(el('p',String(item),'boundary')));
    } else if (bundle.bundle_kind === 'synthetic_exchange_software_fixture') {
      const residuals = Object.values(summary.balances || {}).filter(value => typeof value === 'number' && Number.isFinite(value));
      const maxResidual = residuals.length ? Math.max(...residuals) : null;
      card.append(el('p',`${summary.n_monitor_samples ?? '—'} scheduled monitor samples · ${summary.fault_metrics?.fault_intervals?.length ?? 0} modeled fault intervals`));
      card.append(el('p',`Largest accounting residual: ${modelNumber(maxResidual)}`,'model-bench-metric'));
      card.append(el('p','Accounting consistency is a property of this fixture; it is not a physiological validation.','boundary'));
      if ((bundle.outputs || []).includes('trajectory.csv')) {
        const plotButton=el('button','Show synthetic trajectory'); plotButton.type='button'; plotButton.setAttribute('aria-expanded','false');
        const plotSection=el('section',null,'model-bench-plot'); plotSection.hidden=true;
        plotButton.addEventListener('click',task(()=>showModelTrajectory(bundle.bundle_id,plotSection,plotButton)));
        card.append(plotButton,plotSection);
      }
    } else if (bundle.bundle_kind === 'synthetic_exchange_observability_diagnostic') {
      const fit = summary.full_series_fit || {}, early = summary.early_series_fit || {};
      const estimates = fit.parameter_estimates || {};
      card.append(el('p',`${summary.n_usable_readings ?? '—'} usable readings · design rank ${fit.rank ?? 'unresolved'} · condition ${modelNumber(fit.normalized_design_condition_number)}`));
      card.append(el('p',`Full-run fixture-rate estimates · powered input ${modelNumber(estimates.powered_input)} · conversion ${modelNumber(estimates.conversion)}`,'model-bench-metric'));
      const stateModel = summary.noise_aware_state_model || {};
      const forecast = stateModel.prospective_forecast || {};
      const stateFit = stateModel.full_series_fit || {};
      if (forecast.prediction_interval_available === false && forecast.prediction_interval_reason) {
        card.append(el('p',`Forecast uncertainty: ${forecast.prediction_interval_reason}`,'boundary'));
      }
      card.append(el('p',`Forward forecast: ${forecast.estimable ? `${forecast.n_training_readings} prefix readings trained through time ${modelNumber(forecast.split_time)}; ${forecast.n_scored_readings} later readings scored · RMSE ${modelNumber(forecast.fixture_scale_rmse)} vs last-reading baseline ${modelNumber(forecast.baseline_last_observation_rmse)} · 95% interval coverage ${modelNumber(forecast.coverage_95)}` : (forecast.reason || 'not estimable')}.`,'model-bench-metric'));
      card.append(el('p',`Noise-aware state fit: ${stateFit.estimable ? `powered input ${modelNumber(stateFit.parameters?.powered_input)} · conversion ${modelNumber(stateFit.parameters?.conversion)} · assumed sensor noise SD ${modelNumber(stateFit.sensor_noise_sd_assumed)}` : (stateFit.reason || 'not estimable')}. ${early.estimable ? `Legacy balance fit: rank ${early.rank}, condition ${modelNumber(early.normalized_design_condition_number)}.` : ''} The balance residual uses endpoint readings inside its predictors, so it is a same-run consistency diagnostic, not a forecast.`,'boundary'));
    } else if (bundle.bundle_kind === 'synthetic_exchange_design_sweep') {
      card.append(el('p',`${summary.n_synthetic_runs ?? '—'} seeded fixture runs across ${summary.n_designs ?? '—'} design conditions.`));
      const designSummaries = Array.isArray(summary.design_summaries) ? summary.design_summaries : [];
      const profiles = new Set(designSummaries.map(item=>item.monitor_fault_profile));
      const timingProfiles = new Set(designSummaries.map(item=>item.event_timing_profile).filter(value=>typeof value==='string'));
      const reportsTiming = designSummaries.some(item=>typeof item.event_timing_profile==='string');
      const faultBoundary = profiles.has('injected monitor faults removed')
        ? 'The fault-free profile removes injected monitor bias/dropout intervals while retaining wall outages and power-loss-related missing readings.'
        : 'This source fixture has no configured monitor-fault contrast; modeled wall outages and power-loss-related missing readings remain in scope.';
      const timingBoundary = !reportsTiming
        ? 'This report predates the event-timing comparison field, so its timing profile is not recorded.'
        : timingProfiles.has('time-reflected event timing')
          ? 'The reflected schedule preserves event durations and maps intervals across the fixture midpoint; it tests timing sensitivity for this fixture, not a realistic outage distribution.'
          : 'No event-timing contrast was needed because the source fixture contains no outage or monitor-fault intervals.';
      card.append(el('p',`The primary forecast trains on scheduled, unbiased readings through 70% of elapsed dimensionless duration, propagates the fitted state forward without later readings, and compares with a last-reading baseline. The older balance residual uses endpoint readings in its predictors and is shown only as a consistency diagnostic. Seeded runs share one generated fixture, so these are software sensitivity results. ${faultBoundary} ${timingBoundary}`,'boundary'));
      const fields = el('div',null,'model-bench-sweep-controls');
      const faultSelect = el('select'); faultSelect.setAttribute('aria-label','Monitor-fault profile');
      [...new Set(designSummaries.map(item=>item.monitor_fault_profile || 'not reported'))].forEach(value=>{const option=el('option',value);option.value=value;faultSelect.append(option);});
      const timingSelect = el('select'); timingSelect.setAttribute('aria-label','Event timing');
      [...new Set(designSummaries.map(item=>item.event_timing_profile || 'not reported'))].forEach(value=>{const option=el('option',value);option.value=value;timingSelect.append(option);});
      const metricSelect = el('select'); metricSelect.setAttribute('aria-label','Metric (sweep metric)');
      sweepMetricOptions.forEach(([value,label])=>{const option=el('option',label);option.value=value;metricSelect.append(option);});
      for (const [label,control] of [['Monitor-fault profile',faultSelect],['Event timing',timingSelect],['Metric',metricSelect]]) { const wrapper=el('label',label);wrapper.append(control);fields.append(wrapper); }
      card.append(fields);
      const matrixContainer = el('div',null,'model-bench-sweep-matrix table-wrap');
      matrixContainer.tabIndex = 0; matrixContainer.setAttribute('role','region'); matrixContainer.setAttribute('aria-label','Design-sweep metric matrix');
      const drawMatrix = () => {
        const filtered=designSummaries.filter(item=>(item.monitor_fault_profile || 'not reported')===faultSelect.value&&(item.event_timing_profile || 'not reported')===timingSelect.value);
        if(!filtered.length){
          matrixContainer.replaceChildren(el('p','No design-sweep cells match the selected monitor-fault and event-timing filters.','empty'));
          return;
        }
        const byCell=new Map(filtered.map(item=>[`${item.cadence_factor_requested}|${item.noise_multiplier_requested}`,item]));
        const cadences=[...new Set(filtered.map(item=>item.cadence_factor_requested))].sort((a,b)=>a-b);
        const noises=[...new Set(filtered.map(item=>item.noise_multiplier_requested))].sort((a,b)=>a-b);
        const metric=metricSelect.value, meta=sweepMetricMeta[metric]||{estimableCount:'prospective_forecast_estimable_replicates',polarity:'lower_is_better'};
        const values=filtered.map(item=>item[metric]).filter(value=>typeof value==='number'&&Number.isFinite(value));
        const low=values.length?Math.min(...values):0, high=values.length?Math.max(...values):0;
        const table=el('table',null,'model-bench-sweep-table'), thead=el('thead'), header=el('tr'), tbody=el('tbody');header.append(thCol('Cadence × baseline step'));
        noises.forEach(noise=>header.append(thCol(`${modelNumber(noise)}× noise`)));thead.append(header);
        for(const cadence of cadences){const row=el('tr');row.append(thRow(`${modelNumber(cadence)}× cadence · step ${modelNumber(filtered.find(item=>item.cadence_factor_requested===cadence)?.actual_output_step)}`));for(const noise of noises){const item=byCell.get(`${cadence}|${noise}`),cell=el('td');if(!item){cell.textContent='—';}else{const value=item[metric];const estimable=item[meta.estimableCount]??item.prospective_forecast_estimable_replicates??item.cross_replicate_holdout_estimable_replicates??item.temporal_holdout_estimable_replicates??'—';cell.textContent=`${modelNumber(value)}\n${estimable} / ${item.replicates ?? '—'} estimable`;if(typeof value==='number'&&Number.isFinite(value)){const t=high===low?0.5:(value-low)/(high-low);cell.style.backgroundColor=meta.polarity==='neutral'?`hsl(205 ${Math.round(18+30*t)}% ${Math.round(95-12*t)}%)`:`hsl(${125-115*t} 36% 91%)`;}}row.append(cell);}tbody.append(row);}
        table.append(thead,tbody);
        matrixContainer.replaceChildren(table);
      };
      for(const select of [faultSelect,timingSelect,metricSelect])select.addEventListener('change',drawMatrix);
      drawMatrix();card.append(matrixContainer);
    } else if (bundle.bundle_kind === 'dimensionless_transport_theory' || bundle.bundle_kind === 'dimensionless_mechanics_theory') {
      const outputs=summary.outputs || {}, alternative=summary.alternative_model || {};
      const context=summary.stage_context || {};
      card.append(el('p',`${summary.result_kind || 'Dimensionless theory fixture'} · context tags ${context.species || 'unspecified'} / ${context.stage_track || 'unspecified'} / ${context.interval_label || 'unassigned'}. These tags organize questions and do not calibrate the equations to a biological system.`));
      card.append(el('p',`Fixture outputs: ${Object.entries(outputs).map(([key,value])=>`${key.replaceAll('_',' ')} ${modelNumber(value)}`).join(' · ') || 'report contains no scalar output fields'}`,'model-bench-metric'));
      card.append(el('p',`Alternative: ${alternative.name || 'reported comparator'} · ${alternative.equation || 'equation recorded in report'} · ${alternative.comparison_scope || 'theoretical comparison only'}`,'boundary'));
      const assumptions=el('details',null,'model-bench-limitations');assumptions.append(el('summary','Model assumptions'));const list=el('ul');(summary.assumptions || []).slice(0,12).forEach(item=>list.append(el('li',String(item).slice(0,1200))));assumptions.append(list);card.append(assumptions);
    } else if (bundle.bundle_kind === 'dimensionless_transport_numerical_verification') {
      card.append(el('p',`${summary.n_refinement_levels ?? '—'} forward-Euler step sizes · ${summary.n_total_timepoints ?? '—'} total timepoints compared with a closed-form two-state reference.`));
      const method=(summary.reference_method || 'Reference method not recorded').replace(/[.!?]+$/,'');
      card.append(el('p',`${method}. All errors and time values are dimensionless numerical diagnostics for this fixture.`,'boundary'));
      const table=el('table',null,'model-bench-verification-table'),header=el('tr');
      for(const label of ['Step factor','Requested step','Actual max step','Max state error','State RMSE','Observed order'])header.append(thCol(label));
      const thead=el('thead');thead.append(header);const body=el('tbody');
      for(const item of summary.convergence || []){
        const row=el('tr');
        row.append(thRow(modelNumber(item.refinement_factor)));
        for(const value of [modelNumber(item.requested_step),modelNumber(item.actual_max_step),modelNumber(item.max_abs_state_error),modelNumber(item.state_rmse),modelNumber(item.observed_order)])row.append(el('td',value));
        body.append(row);
      }
      table.append(thead,body);card.append(wrapTable(table,'Transport numerical verification'));
    } else if (bundle.bundle_kind === 'dimensionless_transport_parameter_matrix_numerical_verification') {
      const method=(summary.reference_method || 'Reference method not recorded').replace(/[.!?]+$/,'');
      card.append(el('p',`${summary.n_scenarios ?? '—'} deterministic rate regimes · ${summary.n_refinement_levels ?? '—'} refinement levels · ${summary.n_total_timepoints ?? '—'} total dimensionless timepoints.`));
      card.append(el('p',`${method}. Each curve compares forward Euler with the same closed-form two-state reference; profiles are software stress cases, not biological parameter estimates.`,'boundary'));
      const table=el('table',null,'model-bench-verification-table'),header=el('tr');
      for(const label of ['Regime','Exchange','Transfer','Loss','Requested step','Stability product','Finest max error'])header.append(thCol(label));
      const thead=el('thead');thead.append(header);const body=el('tbody');
      for(const item of summary.scenarios || []){
        const row=el('tr'),rates=item.rates || {};
        row.append(thRow(String(item.name ?? 'not reported')));
        for(const value of [modelNumber(rates.boundary_exchange),modelNumber(rates.intercompartment_transport),modelNumber(rates.loss),modelNumber(item.requested_step),modelNumber(item.stability_product),modelNumber(item.finest_max_abs_state_error)])row.append(el('td',value));
        body.append(row);
      }
      table.append(thead,body);card.append(wrapTable(table,'Transport parameter matrix'));
    } else if (bundle.bundle_kind === 'dimensionless_mechanics_numerical_verification') {
      const method=(summary.reference_method || 'Reference method not recorded').replace(/[.!?]+$/,'');
      const errors=summary.errors || {};
      card.append(el('p',`${summary.n_timepoints ?? '—'} timepoints · ${summary.n_load_boundaries ?? '—'} load boundaries compared with a closed-form reference.`));
      card.append(el('p',`${method}. Maximum scaled error ${modelNumber(summary.maximum_scaled_error)} against tolerance ${modelNumber(summary.relative_tolerance)}; ${summary.verification_passed ? 'verification passed' : 'verification status unavailable'}. All values are dimensionless software diagnostics.`,'boundary'));
      const table=el('table',null,'model-bench-verification-table'),header=el('tr');
      for(const label of ['Maximum absolute error','RMSE','Maximum boundary error'])header.append(thCol(label));
      const row=el('tr');
      for(const value of [modelNumber(errors.max_absolute),modelNumber(errors.rmse),modelNumber(errors.max_boundary_absolute)])row.append(el('td',value));
      const thead=el('thead');thead.append(header);const body=el('tbody');body.append(row);
      table.append(thead,body);card.append(wrapTable(table,'Mechanics numerical verification'));
    }
    if (Array.isArray(summary.limitations) && summary.limitations.length) {
      const limits=el('details',null,'model-bench-limitations');
      limits.append(el('summary','Limits recorded by this report'));
      const list=el('ul');
      summary.limitations.slice(0,12).forEach(item=>list.append(el('li',String(item).slice(0,2000))));
      limits.append(list); card.append(limits);
    }
    const links = el('div',null,'row model-bench-links');
    const labelsByFile = {"REPORT.md":"Readable report","observation_intake_report.json":"Observation intake JSON","observation_records.csv":"Source-linked observation records","interval_groups.csv":"Exact comparison groups","transitions.csv":"Developmental transitions","source_files.csv":"Local source-file hash checks","observability_report.json":"Fit summary","simulation_summary.json":"Simulation summary","evidence_report.json":"Evidence map JSON","design_sweep_report.json":"Sweep summary JSON","transport_report.json":"Transport theory JSON","mechanics_report.json":"Mechanics theory JSON","numerical_verification_report.json":"Numerical verification JSON","mechanics_verification_report.json":"Mechanics verification JSON","transport_matrix_report.json":"Transport regime matrix JSON","transport_matrix_convergence.csv":"Transport regime convergence table","transport_matrix_scenario_configs.json":"Exact regime configurations","transport_configured_baseline_finest_errors.csv":"Baseline pointwise errors","transport_zero_dynamics_finest_errors.csv":"Zero-dynamics pointwise errors","transport_exchange_only_finest_errors.csv":"Exchange-only pointwise errors","transport_transfer_only_finest_errors.csv":"Transfer-only pointwise errors","transport_unequal_coupled_finest_errors.csv":"Unequal-rate pointwise errors","transport_high_mixing_finest_errors.csv":"High-mixing pointwise errors","transport_near_degenerate_finest_errors.csv":"Near-degenerate pointwise errors","transport_convergence.csv":"Transport error curve","finest_step_trajectory.csv":"Finest-step pointwise errors","mechanics_pointwise_errors.csv":"Mechanics pointwise errors","mechanics_boundary_errors.csv":"Mechanics boundary errors","transport_trajectory.csv":"Transport trajectory","well_mixed_reference.csv":"Single-compartment reference","mechanics_trajectory.csv":"Mechanics trajectory","elastic_reference.csv":"Elastic reference","sweep_plan.json":"Sweep design plan","design_sweep.csv":"Replicate table","design_summaries.csv":"Design summary table","trajectory.csv":"Trajectory","interval_design.csv":"Design intervals","claims.csv":"Claims table","stage_map.csv":"Stage map","requirements.csv":"Requirements"};
    for (const filename of bundle.outputs || []) {
      if (!labelsByFile[filename]) continue;
      links.append(safeLink(labelsByFile[filename],`/api/ectogenesis/model-artifact/${encodeURIComponent(bundle.bundle_id)}/${encodeURIComponent(filename)}`));
    }
    card.append(links);
    const provenance = el('details',null,'model-bench-provenance');
    provenance.append(el('summary','Receipt, runtime and implementation provenance'),el('pre',JSON.stringify({package_version:bundle.package_version,python_version:bundle.python_version,input_sha256:bundle.input_sha256,implementation_sha256:bundle.implementation_sha256,outputs:bundle.outputs},null,2)));
    card.append(provenance);
    container.append(card);
  }
}
function renderModelBenchComparison(verified) {
  const panel = $('#model-bench-comparison');
  panel.replaceChildren();
  panel.hidden = true;
  const sweeps = verified.filter(bundle => bundle.bundle_kind === 'synthetic_exchange_design_sweep');
  if (sweeps.length < 2) return;
  panel.hidden = false;
  const title = el('h3','Compare compatible design sweeps');
  title.id = 'model-bench-comparison-title';
  panel.append(title,el('p','Select two receipt-verified reports to compare matching dimensionless design conditions. Input hashes and complete coordinates must match; implementation-hash changes are called out. The difference is B−A between reported medians, with no pooling, model ranking, or biological inference.','boundary'));
  const fields = el('div',null,'model-bench-sweep-controls model-bench-comparison-controls');
  const selectA = el('select'); selectA.setAttribute('aria-label','Report A (first design-sweep bundle)');
  const selectB = el('select'); selectB.setAttribute('aria-label','Report B (second design-sweep bundle)');
  const compatiblePair = (()=>{
    const coordinateSet=bundle=>{
      const rows=bundle.summary?.design_summaries;
      if(!Array.isArray(rows)||!rows.length)return null;
      const keys=rows.map(row=>JSON.stringify([row.cadence_factor_requested,row.noise_multiplier_requested,
        row.monitor_fault_profile,row.event_timing_profile ?? null]));
      return new Set(keys).size===keys.length ? new Set(keys) : null;
    };
    for(let i=0;i<sweeps.length;i++)for(let j=i+1;j<sweeps.length;j++){
      if(sweeps[i].input_sha256!==sweeps[j].input_sha256)continue;
      const left=coordinateSet(sweeps[i]),right=coordinateSet(sweeps[j]);
      if(left&&right&&left.size===right.size&&[...left].every(key=>right.has(key)))return [i,j];
    }
    return null;
  })();
  const initialIndexes=compatiblePair || [0,1];
  for (const [select,index] of [[selectA,initialIndexes[0]],[selectB,initialIndexes[1]]]) {
    sweeps.forEach((bundle,i)=>{const option=el('option',`${bundle.bundle_id} · ${bundle.package_version || 'version not recorded'}`);option.value=bundle.bundle_id;select.append(option);});
    select.selectedIndex = Math.min(index,sweeps.length-1);
  }
  const metric = el('select'); metric.setAttribute('aria-label','Metric (comparison metric)');
  sweepMetricOptions.forEach(([value,label])=>{const option=el('option',label);option.value=value;metric.append(option);});
  for (const [label,control] of [['Report A',selectA],['Report B',selectB],['Metric',metric]]) {const wrapper=el('label',label);wrapper.append(control);fields.append(wrapper);}
  const resultPanel=el('div',null,'model-bench-comparison-result');
  panel.append(fields,resultPanel);
  let requestNumber=0;
  const draw=async()=>{
    const thisRequest=++requestNumber;
    resultPanel.replaceChildren(el('p','Rechecking receipts and design coordinates…','boundary'));
    const query=new URLSearchParams({bundle_a:selectA.value,bundle_b:selectB.value,metric:metric.value});
    try {
      const result=await api(`/api/ectogenesis/model-comparison?${query}`);
      if(thisRequest!==requestNumber)return;
      resultPanel.replaceChildren();
      if (!result.compatible) {resultPanel.append(el('p',result.reason || 'These reports cannot be compared.','boundary'));return;}
      const versions=`Report A ${result.bundle_a.bundle_id} (${result.bundle_a.package_version || 'version not recorded'}, ${result.bundle_a.n_synthetic_runs} seeded runs); Report B ${result.bundle_b.bundle_id} (${result.bundle_b.package_version || 'version not recorded'}, ${result.bundle_b.n_synthetic_runs} seeded runs).`;
      resultPanel.append(el('p',`${versions} Implementation hashes ${result.implementation_hashes_match ? 'match' : 'differ'}. Input SHA-256: ${result.input_sha256}.`,'model-bench-id'));
      const table=el('table',null,'model-bench-comparison-table'),head=el('tr');
      for(const label of ['Design condition',`A · ${result.metric_label}`,'A estimable / total',`B · ${result.metric_label}`,'B estimable / total','B − A'])head.append(thCol(label));
      const thead=el('thead');thead.append(head);const body=el('tbody');
      for(const row of result.rows){
        const c=row.coordinate, timing=c.event_timing_profile || 'timing not reported';
        const condition=`${c.monitor_fault_profile} · ${timing} · ${modelNumber(c.cadence_factor_requested)}× cadence · ${modelNumber(c.noise_multiplier_requested)}× noise`;
        const tr=el('tr');
        tr.append(thRow(condition));
        for(const value of [modelNumber(row.value_a),`${row.estimable_a ?? '—'} / ${row.replicates_a ?? '—'}`,modelNumber(row.value_b),`${row.estimable_b ?? '—'} / ${row.replicates_b ?? '—'}`,modelNumber(row.delta_b_minus_a)])tr.append(el('td',value));
        body.append(tr);
      }
      table.append(thead,body);
      const download=el('button','Download comparison JSON');download.type='button';
      download.addEventListener('click',()=>{
        const record={schema_version:1,generated_at:new Date().toISOString(),application:'regen-workbench ResearchDesk',comparison:result};
        const objectUrl=URL.createObjectURL(new Blob([JSON.stringify(record,null,2)],{type:'application/json'}));
        const link=el('a');link.href=objectUrl;
        link.download=`${result.bundle_a.bundle_id}_vs_${result.bundle_b.bundle_id}_${result.metric}.json`;
        link.click();setTimeout(()=>URL.revokeObjectURL(objectUrl),1000);
      });
      resultPanel.append(wrapTable(table,'Design-sweep comparison'),download,el('p',result.interpretation,'boundary'));
    } catch(error) { if(thisRequest===requestNumber)resultPanel.replaceChildren(el('p',error.message || 'Comparison could not be loaded.','boundary')); }
  };
  for(const control of [selectA,selectB,metric])control.addEventListener('change',draw);
  draw();
}
async function refreshModelBench() {
  if (selected !== 'ectogenesis') return;
  const button = $('#refresh-model-bench');
  button.disabled = true;
  try {
    const areaAtStart = selected;
    const result = await api('/api/ectogenesis/models');
    if (areaAtStart !== selected) return;
    modelArtifactState = result;
    renderModelBench();
  } finally { button.disabled = false; }
}
function renderExperiments(records = experimentRecords) {
  const container = $('#experiment-records');
  if (!container) return;
  experimentRecords = records;
  $('#experiment-count').textContent = records.length || '';
  container.replaceChildren();
  if (!records.length) {
    container.append(el('p','No experiment manifests were found under studies/.','empty'));
    return;
  }
  for (const study of records) {
    const card = el('article',null,'experiment-card');
    const heading = el('div',null,'experiment-heading');
    heading.append(el('div',null),badge(study.validation_status,study.validation_status));
    heading.firstChild.append(el('h3',study.title),el('small',`ID ${study.experiment_id} · ${study.manifest_path}`));
    card.append(heading);
    if (study.validation_status !== 'valid') {
      card.append(el('p',study.validation_error || 'Manifest could not be validated.','boundary'));
      container.append(card); continue;
    }
    card.append(el('p',study.question),el('p',study.model_system),el('p',study.claim_boundary,'boundary'));
    const units = study.design?.donor_structure || {};
    const unitSummary = el('p',`Independent donor counts · disease: ${units.disease_donor_count ?? 'unknown'} · healthy: ${units.healthy_donor_count ?? 'unknown'} · observation-level IDs: ${units.observation_level_ids_available ? 'available' : 'unavailable'}`,'experiment-units');
    card.append(unitSummary);
    if (study.developmental_context) {
      const context=study.developmental_context;
      const developmental=el('div',null,'experiment-developmental-context');
      developmental.append(el('h4','Species and developmental context'),el('p',`${context.species.replaceAll('_',' ')} · ${context.stage_track.replaceAll('_',' ')} · ${context.interval_label} · ${context.interval_kind.replaceAll('_',' ')}`),el('p',context.notes,'boundary'));
      card.append(developmental);
    }
    const assays = el('div',null,'experiment-assays');
    assays.append(el('h4','Assay inventory'));
    if (study.assays?.length) {
      const table = el('table'), thead = el('thead'), header = el('tr'), tbody = el('tbody');
      ['Status','Assay','Endpoint','Unit','Experimental unit','Source n'].forEach(label => header.append(thCol(label)));
      thead.append(header);
      for (const assay of study.assays) {
        const row = el('tr');
        const assayStatus = assay.status || 'measured';
        const statusCell = el('td'); statusCell.append(badge(assayStatus,assayStatus === 'measured' ? 'complete' : 'unreviewed'));
        row.append(statusCell);
        [assay.name,assay.endpoint,assay.unit,assay.experimental_unit,assay.source_n].forEach(value => row.append(el('td',value)));
        tbody.append(row);
        if (assay.notes) {
          const notes = el('tr'), cell = el('td',assay.notes,'boundary'); cell.colSpan = 6;
          notes.append(cell); tbody.append(notes);
        }
      }
      table.append(thead,tbody);
      assays.append(wrapTable(table,'Assay inventory'));
    } else assays.append(el('p','No assay entries.','empty'));
    card.append(assays);
    const outcomes = el('div',null,'experiment-outcomes');
    outcomes.append(el('h4','Function, identity, viability, genome stability, adverse effects, and durability'));
    for (const endpoint of study.validation_endpoints || []) {
      const row = el('div',null,'experiment-outcome');
      row.append(el('strong',endpoint.role.replaceAll('_',' ')),badge(endpoint.status,endpoint.status === 'measured' ? 'complete' : 'unreviewed'));
      row.append(el('span',endpoint.rationale || '','experiment-outcome-rationale'));
      if (endpoint.assay_id) row.append(badge(`assay ${endpoint.assay_id}`,'experiment-outcome-assay'));
      outcomes.append(row);
    }
    card.append(outcomes);
    const evidence = el('div',null,'experiment-evidence');
    evidence.append(el('h4','Analysis and limitations'));
    if (study.analysis_history?.length) {
      const history=el('div',null,'experiment-analysis-history');
      history.append(el('h4','Analysis run history'));
      const current=study.current_analysis_by_kind || {};
      for (const run of study.analysis_history) {
        const row=el('section',null,'experiment-analysis-run');
        row.append(el('div',`${run.kind.replaceAll('_',' ')} · ${run.registered_utc}`),badge(run.status,run.status === 'receipt_verified' ? 'complete' : 'unreviewed'),el('small',`Bundle ${run.bundle_id}`));
        if (current[run.kind] === run.bundle_id) row.append(badge('Current','complete'));
        const outputs=el('div',null,'row experiment-analysis-outputs');
        const artifactById=new Map((study.artifacts || []).map(artifact=>[artifact.id,artifact]));
        for (const id of run.artifact_ids || []) {
          const artifact=artifactById.get(id);
          if (artifact?.previewable) outputs.append(safeLink(artifact.id,`/api/experiment/artifact?experiment_id=${encodeURIComponent(study.experiment_id)}&artifact_id=${encodeURIComponent(id)}`));
        }
        row.append(outputs);history.append(row);
      }
      evidence.append(history);
    }
    const validation = study.modeling?.donor_validation || {};
    evidence.append(badge(`Donor validation: ${validation.status || 'not assessed'}`,validation.status === 'passed' ? 'complete' : 'unreviewed'));
    if (validation.reason) evidence.append(el('p',validation.reason));
    if (validation.success_criterion) evidence.append(el('p',`Prespecified criterion: ${validation.success_criterion}`));
    if (study.modeling?.falsifier) evidence.append(el('p',`Falsifier: ${study.modeling.falsifier}`));
    if (study.summary?.interpretation) evidence.append(el('p',study.summary.interpretation,'boundary'));
    if (study.summary?.tool === 'organoid-phenotyping') {
      const receipt = study.summary;
      const intake = el('div',null,'experiment-evidence');
      intake.append(el('h4','Organoid image-analysis receipt'));
      intake.append(el('p',`Frames indexed: ${receipt.n_manifest_rows ?? 'unknown'} · measured masks: ${receipt.n_measured_frames ?? 'unknown'} · pending annotation: ${receipt.n_pending_annotation_frames ?? 'unknown'} · missing: ${receipt.n_missing_frames ?? 'unknown'} · failed: ${receipt.n_failed_frames ?? 'unknown'}`));
      const tracking = receipt.object_tracking || {};
      intake.append(el('p',`Object tracks: ${tracking.n_tracked_object_trajectories ?? 0} trajectories from ${tracking.status || 'no track map'}. No tracked growth is inferred without reviewed object identities.`,'boundary'));
      evidence.append(intake);
    }
    for (const pilot of study.annotation_pilots || []) {
      const plan = el('div',null,'experiment-evidence');
      plan.append(el('h4','Manual annotation pilot plan'));
      plan.append(el('p',`${pilot.n_unique_frames ?? 'unknown'} selected frames · ${pilot.n_total_tasks ?? 'unknown'} assignments, including ${pilot.n_round2_concealed_repeat_tasks ?? 'unknown'} concealed repeats · ${pilot.n_development_source_groups_represented ?? 'unknown'} development source groups · ${pilot.timepoint_h ?? 'unknown'} h`));
      plan.append(el('p',`Final-test source group excluded: ${pilot.final_test_group_excluded ? 'yes' : 'no'}. This is a worklist only; no masks or biological results have been generated. The full-resolution images remain in the sibling annotation pack.`,'boundary'));
      if (pilot.blinding_limit) plan.append(el('p',pilot.blinding_limit,'boundary'));
      evidence.append(plan);
    }
    for (const review of study.annotation_reviews || []) {
      const audit = el('div',null,'experiment-evidence');
      audit.append(el('h4','Manual annotation workflow audit'));
      audit.append(el('p',`${review.n_annotated_tasks} current mask tasks · ${review.n_dispositioned_tasks ?? 0} current non-mask dispositions · ${review.n_superseded_mask_tasks ?? 0} dispositions superseded a saved mask · ${review.n_disposition_revisions ?? 0} disposition revisions · ${review.n_repeat_pairs_scored} concealed mask-repeat pairs scored · ${review.n_repeat_pairs_with_distinct_annotator_ids} mask-repeat pairs used different annotator IDs`));
      const dispositionLabels={no_visible_target:'no visible target',ambiguous:'ambiguous boundary',occluded:'occluded',cropped:'cropped',unusable:'unusable image'};
      const dispositionSummary=Object.entries(review.disposition_counts||{}).filter(([,count])=>count>0).map(([code,count])=>`${dispositionLabels[code]||code}: ${count}`).join(' · ');
      if(dispositionSummary)audit.append(el('p',`Current dispositions: ${dispositionSummary}. These records remain pending annotation and are excluded from measured-mask counts.`));
      audit.append(el('p','Foreground Dice describes segmentation agreement only. It does not establish mask correctness, tissue function, treatment response, or a biological effect. Manual masks still require review.','boundary'));
      evidence.append(audit);
    }
    if (study.summary?.monotone_dose_response_check?.length) {
      const checks = study.summary.monotone_dose_response_check.map(check => `week ${check.week}: ${check.nondecreasing ? 'nondecreasing' : 'not nondecreasing'}`).join(' · ');
      evidence.append(el('p',`Monotonicity check: ${checks}`));
    }
    if (study.summary?.summaries?.length) {
      const measured = el('div',null,'experiment-evidence');
      measured.append(el('h4','Locally recomputed group summaries'));
      measured.append(badge('Descriptive; source workbook values have no vessel IDs','unreviewed'));
      const table = el('table'), thead = el('thead'), header = el('tr'), tbody = el('tbody');
      ['Group','Week','Source values','Mean','SD'].forEach(label => header.append(thCol(label)));
      thead.append(header);
      for (const item of study.summary.summaries) {
        const row = el('tr');
        row.append(thRow(String(item.group ?? '')));
        [`week ${item.week}`,item.n_source_values,item.mean,item.sd].forEach(value => row.append(el('td',value)));
        tbody.append(row);
      }
      table.append(thead,tbody);
      measured.append(wrapTable(table,'Locally recomputed group summaries'));
      const author = study.summary.author_reported_model;
      if (author) {
        measured.append(badge(`Author-reported ${author.method || 'analysis'} · not locally refit`,'unreviewed'));
        const comparisons = [];
        if (author.ratio_p_value !== undefined) comparisons.push(`ratio p=${author.ratio_p_value}`);
        if (author.week_p_value !== undefined) comparisons.push(`week p=${author.week_p_value}`);
        const pair = author.reported_pairwise_comparison;
        if (pair) comparisons.push(`${pair.left} vs ${pair.right}, adjusted p=${pair.adjusted_p_value}`);
        if (comparisons.length) measured.append(el('p',comparisons.join(' · ')));
      }
      evidence.append(measured);
    }
    if (study.limitations?.length) {
      const list = el('ul'); study.limitations.forEach(limitation => list.append(el('li',limitation)));
      evidence.append(list);
    }
    card.append(evidence);
    for (const dataTable of study.tables || []) {
      const details = el('details',null,'experiment-table-details');
      details.append(el('summary',`Linked observation table · ${dataTable.total_rows} rows${dataTable.truncated ? ' (first 100 shown)' : ''}`));
      details.append(el('p',`Declared artifact: ${dataTable.artifact_id}. Blank identifiers are shown as “Not reported”; rows remain observations, not independent donors.`,'boundary'));
      const table = el('table'), thead = el('thead'), header = el('tr'), tbody = el('tbody');
      dataTable.columns.forEach(column => header.append(thCol(column)));
      thead.append(header);
      for (const values of dataTable.rows) {
        const row = el('tr');
        dataTable.columns.forEach(column => row.append(el('td',values[column])));
        tbody.append(row);
      }
      table.append(thead,tbody);
      details.append(wrapTable(table,`Observation table ${dataTable.artifact_id}`)); card.append(details);
    }
    const calibration = study.calibration || {};
    if (study.environmental_conditions?.length) {
      const conditions=el('div',null,'experiment-environment');conditions.append(el('h4','Environmental measurements and assumptions'));
      for (const condition of study.environmental_conditions) conditions.append(el('p',`${condition.domain} · ${condition.name}: ${typeof condition.value === 'object' ? JSON.stringify(condition.value) : condition.value} ${condition.unit} · ${condition.status} · source ${condition.source_artifact_id}`));
      card.append(conditions);
    }
    card.append(el('p',`Calibration: ${calibration.status || 'not assessed'} · ${calibration.notes || ''}`,'experiment-calibration'));
    const links = el('div',null,'row experiment-artifacts');
    for (const artifact of study.artifacts || []) {
      if (artifact.previewable && ['raw_assay_data','analysis_output','analysis_code','calibration_record'].includes(artifact.kind)) {
        const link = safeLink(`${artifact.kind.replaceAll('_',' ')} · ${artifact.id}`,`/api/experiment/artifact?experiment_id=${encodeURIComponent(study.experiment_id)}&artifact_id=${encodeURIComponent(artifact.id)}`);
        links.append(link);
      } else if (artifact.uri) links.append(safeLink(artifact.kind.replaceAll('_',' ')+' · source',artifact.uri));
    }
    card.append(links);
    container.append(card);
  }
}
async function refreshExperiments() {
  const button = $('#refresh-experiments');
  if (button) button.disabled = true;
  try {
    const result = await api('/api/experiments');
    renderExperiments(result.experiments || []);
  } finally { if (button) button.disabled = false; }
}
function renderNotes() {
  const notes = workspace.notes.filter(n => n.blueprint_id === selected);
  $('#notes-count').textContent = `${notes.length} recorded`;
  $('#notes').replaceChildren();
  for (const note of notes) {
    const article = el('article',null,'note');
    const meta = el('div',null,'row'); meta.append(badge(note.kind,'unreviewed'),badge(note.direction),badge(note.review_status));
    article.append(meta,el('h3',note.title || 'Observation'),el('p',note.claim));
    if (note.url) article.append(safeLink('Source',note.url));
    article.append(el('p',`Population: ${note.species || 'Unknown'} · Confounders: ${note.confounders || 'Not assessed'}`),el('small',`${note.origin.replace('user supplied','manually entered')} · ${note.recorded_utc.slice(0,10)}`));
    $('#notes').append(article);
  }
  if (!notes.length) $('#notes').append(el('p','No observations recorded.','empty'));
}
let currentHits = [], currentProviders = [];
function renderRecords() {
  const kind = $('#source-filter').value, filter = $('#record-filter').value.toLowerCase();
  const unique = new Map();
  for (const h of currentHits) {
    const category = ['brave','exa'].includes(h.provider) ? 'web' : h.provider === 'trials' ? 'trials' : h.provider === 'cellxgene' ? 'datasets' : 'literature';
    if ((kind !== 'all' && kind !== category) || !h.title.toLowerCase().includes(filter)) continue;
    const key = h.duplicate_key;
    if (!unique.has(key)) unique.set(key, {...h, providers:[h.provider]});
    else {
      const merged = unique.get(key);
      if (!merged.providers.includes(h.provider)) merged.providers.push(h.provider);
      if (h.is_retracted === true || h.is_retracted === 'Y') merged.is_retracted = true;
      if (!merged.abstract && h.abstract) merged.abstract = h.abstract;
      merged.publication_types = [...new Set([...(merged.publication_types || []),...(h.publication_types || [])])];
    }
  }
  $('#evidence-count').textContent = unique.size;
  $('#records').replaceChildren();
  $('#provider-status').replaceChildren(...currentProviders.map(p => badge(`${p.run_label} / ${p.provider}: ${p.status === 'ok' ? `${p.count} records` : p.error}`,p.status)));
  for (const h of unique.values()) {
    const row = el('article',null,'record');
    const source = el('div',null,'source'); source.append(el('div',h.providers.join(' + ')),el('div',h.date),el('small',h.run_label || ''));
    const body = el('div'); const title = el('h3'); title.append(safeLink(h.title,h.url)); body.append(title,el('p',h.evidence_type));
    if (h.publication_types?.length) body.append(badge(h.publication_types.join(' / ')));
    if (h.status) body.append(badge(h.status),el('p',`${(h.phases || []).join(', ') || 'Phase not specified'} · Results posted: ${h.has_results ? 'Yes' : 'No'}`));
    if (h.is_retracted === true || h.is_retracted === 'Y') body.append(badge('RETRACTED','error'));
    if (h.abstract || h.snippet) { const details = el('details'); details.append(el('summary',h.abstract ? 'Abstract' : 'Search excerpt'),el('p',(h.abstract || h.snippet).replace(/<[^>]*>/g,''))); body.append(details); }
    const add = el('button','Add claim');
    add.addEventListener('click',() => { const form = $('#note-form'); form.elements.title.value = h.title; form.elements.url.value = h.url; form.elements.kind.value = (h.publication_types || []).some(t => /preprint/i.test(t)) ? 'preprint' : ['brave','exa','trials','cellxgene'].includes(h.provider) ? 'other' : 'paper'; $('#note-details').open = true; $('#note-details').scrollIntoView({behavior:'smooth',block:'center'}); form.elements.claim.focus(); });
    row.append(source,body,add); $('#records').append(row);
  }
  if (!unique.size) $('#records').append(el('div','No matching source records.','empty'));
}
async function renderResults() {
  const areaAtStart = selected;
  const searches = workspace.runs.filter(r => r.blueprint_id === selected && r.kind === 'search').slice(0,6);
  const runs = await Promise.all(searches.map(r => getRun(r.id,r.status)));
  if (selected !== areaAtStart) return;
  currentHits = [];
  currentProviders = [];
  for (const run of runs) {
    const query = run.parameters?.query || '';
    const runLabel = `${new Date(run.created_utc).toLocaleString()} · ${query.slice(0,72)}`;
    currentProviders.push(...(run.result?.providers || []).map(provider => ({...provider, run_id:run.id, query, run_label:runLabel})));
    currentHits.push(...(run.result?.hits || []).map(hit => ({...hit, run_id:run.id, query, run_label:runLabel})));
  }
  renderRecords();
  if (!chemistryRun) {
    const latest = workspace.runs.find(r => r.blueprint_id === selected && !['search','docking'].includes(r.kind) && ['complete','partial'].includes(r.status));
    if (latest) {
      const loaded = await getRun(latest.id,latest.status);
      if (selected !== areaAtStart) return;
      chemistryRun = loaded;
    }
  }
  if (selected !== areaAtStart) return;
  renderChemistry();
}
function setReference(row) {
  $('#reference-smiles').value = row.smiles;
  $('#reference-visual').replaceChildren();
  if (row.image) { const img = el('img'); img.src = row.image; img.alt = row.label; $('#reference-visual').append(img); }
  else $('#reference-visual').append(el('span',row.label || 'No depiction'));
}
function renderChemistry() {
  const picker = $('#chemistry-run'); picker.replaceChildren();
  for (const run of workspace.runs.filter(r => r.blueprint_id === selected && !['search','docking'].includes(r.kind) && ['complete','partial'].includes(r.status))) {
    const option = el('option',`${run.kind} · ${new Date(run.created_utc).toLocaleTimeString()} · ${run.id.slice(0,6)}`);
    option.value = run.id; option.selected = run.id === chemistryRun?.id; picker.append(option);
  }
  picker.disabled = picker.options.length === 0;
  const result = chemistryRun?.result;
  $('#molecule-results').replaceChildren(); $('#conformer-results').replaceChildren();
  if (!result) { $('#chemistry-note').textContent = 'No computation selected.'; return; }
  const constraints = chemistryRun.kind === 'variants' ? `Run constraints: MW <= ${chemistryRun.parameters.max_mw}; TPSA <= ${chemistryRun.parameters.max_tpsa}; no PAINS alerts.` : '';
  $('#chemistry-note').textContent = [result.identity_note,result.interpretation,result.enumeration,constraints,result.message].filter(Boolean).join(' ');
  const molecules = result.molecules || [];
  if (!$('#reference-smiles').value && molecules[0]) setReference(molecules[0]);
  const grid = el('div',null,'molecule-grid');
  let shown = 0;
  for (const row of molecules) {
    if ($('#passing-only').checked && row.passes_constraints === false) continue;
    shown++;
    const card = el('article',null,'molecule-card');
    if (row.image) { const img = el('img'); img.src = row.image; img.alt = `${row.label} chemical structure`; img.loading = 'lazy'; card.append(img); }
    card.append(el('h3',row.label));
    if (row.cid) card.append(safeLink(`PubChem CID ${row.cid}`,row.url));
    if (row.passes_constraints !== undefined) card.append(badge(row.passes_constraints ? 'Within property constraints' : 'Outside property constraints', row.passes_constraints ? 'ok' : 'partial'));
    if (row.novelty) card.append(badge('Unmeasured · novelty unverified','unreviewed'));
    if (row.mw !== undefined) {
      const dl = el('dl');
      for (const [key,label] of [['mw','MW'],['logp','cLogP'],['tpsa','TPSA'],['hbd','H-bond donors'],['hba','H-bond acceptors'],['similarity','Morgan similarity']]) {
        if (row[key] !== undefined) { dl.append(el('dt',label),el('dd',String(row[key]))); }
      }
      card.append(dl);
      if (row.delta) card.append(el('p',`Delta MW ${row.delta.mw > 0 ? '+' : ''}${row.delta.mw}; TPSA ${row.delta.tpsa > 0 ? '+' : ''}${row.delta.tpsa}`,'method-note'));
      card.append(el('p',`PAINS alerts: ${row.pains?.length || 0} · Unspecified stereo: ${row.unspecified_stereo || 0}`,'method-note'));
    } else card.append(el('p',row.status || 'Descriptors unavailable','method-note'));
    const actions = el('div',null,'row');
    const ref = el('button','Set reference'); ref.addEventListener('click',() => { setReference(row); notice('Reference structure selected.'); });
    const variant = el('button','Set variant'); variant.addEventListener('click',() => { $('#candidate-smiles').value = row.smiles; notice('Variant selected for comparison.'); });
    actions.append(ref,variant); card.append(actions); grid.append(card);
  }
  if (molecules.length && !shown) {
    $('#molecule-results').append(el('p','No molecules pass the current run constraints. Clear "Pass run constraints" to view all molecules.','empty'));
  } else {
    $('#molecule-results').append(grid);
  }
  for (const compound of result.compounds || []) {
    const section = el('div'); section.append(el('h3',`Conformer result: ${compound.status}`),el('p',`${compound.conformers_converged || 0}/${compound.conformers_generated || 0} conformers converged. Energies refer only to this molecular representation.`,'method-note'));
    const table = el('table'), thead = el('thead'), head = el('tr'), tbody = el('tbody');
    ['Conformer','Converged','Relative kcal/mol','Optimizer code'].forEach(s => head.append(thCol(s)));
    thead.append(head);
    for (const c of compound.conformers || []) { const tr = el('tr'); tr.append(thRow(String(c.id))); [c.converged ? 'Yes':'No',c.relative_energy_kcal_mol === null ? 'Excluded':c.relative_energy_kcal_mol.toFixed(3),c.optimizer_status].forEach(s => tr.append(el('td',String(s)))); tbody.append(tr); }
    table.append(thead,tbody);
    section.append(wrapTable(table,'Conformer energies'));
    if (compound.sdf_file) section.append(safeLink('Download all conformers (SDF)',`/api/artifact/${chemistryRun.id}/conformers/${compound.sdf_file}`));
    $('#conformer-results').append(section);
  }
}
function renderRuns() {
  const runs = historyRuns;
  $('#run-count').textContent = historyTotal;
  const container = $('#run-list'); container.replaceChildren();
  if (!historyTotal) { container.append(el('p','No runs in this blueprint.','empty')); $('#run-pagination').replaceChildren(); return; }
  const table = el('table'), thead = el('thead'), header = el('tr'), tbody = el('tbody');
  ['Started','Operation','Status','Result','Actions'].forEach(s => header.append(thCol(s))); thead.append(header);
  for (const run of runs) {
    const row = el('tr'); row.append(el('td',new Date(run.created_utc).toLocaleString()),el('td',run.kind));
    const status = el('td'); status.append(badge(run.status,run.status)); row.append(status,el('td',run.summary || run.error || 'Pending'));
    const cell = el('td'), open = el('button','Inspect');
    open.addEventListener('click',task(async () => {
      const full = await getRun(run.id,run.status); const detail = el('div',null,'run-detail');
      const heading = el('h3',`${full.kind} · ${full.id.slice(0,12)}`); heading.tabIndex = -1;
      detail.append(heading);
      const links = el('div',null,'row'); links.append(safeLink('Run JSON',`/api/artifact/${run.id}/run.json`));
      if (full.artifacts?.submission) links.append(safeLink('Submission snapshot',`/api/artifact/${run.id}/submission.json`));
      if (full.artifacts?.manifest) links.append(safeLink('Manifest',`/api/artifact/${run.id}/manifest.json`));
      if (full.result && full.artifacts?.result) links.append(safeLink('Results',`/api/artifact/${run.id}/result.json`));
      if (full.kind === 'docking' && full.result) {
        links.append(safeLink('Docked poses',full.result.output_artifact));
        for (const file of full.result.input_artifacts || []) {
          const base = String(file).split('/').pop() || '';
          const inputLabel = /receptor/i.test(base) ? `Receptor input (${base})` : /ligand/i.test(base) ? `Ligand input (${base})` : `Prepared input (${base || 'file'})`;
          links.append(safeLink(inputLabel,file));
        }
      }
      if (!['search','docking'].includes(full.kind) && full.result) { const show = el('button','Open molecule results'); show.addEventListener('click',() => { chemistryRun = full; if (full.result.molecules?.[0]) setReference(full.result.molecules[0]); renderChemistry(); switchTab('molecules'); }); links.append(show); }
      detail.append(links,el('pre',JSON.stringify({parameters:full.parameters,status:full.status,error:full.error,submission_sha256:full.submission_sha256,providers:full.result?.providers,metrics:full.result?.metrics,interpretation:full.result?.interpretation},null,2)));
      $('#run-detail').replaceChildren(detail);
      detail.scrollIntoView?.({ block: 'nearest' });
      heading.focus();
    }));
    cell.append(open); row.append(cell); tbody.append(row);
  }
  table.append(thead,tbody);
  container.append(wrapTable(table,'Run history'));
  const pagination = $('#run-pagination'); pagination.replaceChildren();
  const pages = Math.max(1,Math.ceil(historyTotal / runPageSize));
  const previous = el('button','Previous'); previous.disabled = runPage === 0; previous.addEventListener('click',task(async () => { await loadRunPage(runPage - 1); }));
  const next = el('button','Next'); next.disabled = runPage + 1 >= pages; next.addEventListener('click',task(async () => { await loadRunPage(runPage + 1); }));
  pagination.append(previous,el('span',`Page ${runPage + 1} of ${pages} · ${historyTotal} runs`),next);
}
async function loadRunPage(page = runPage) {
  const areaAtStart = selected;
  const params = new URLSearchParams({blueprint_id:selected,offset:String(page * runPageSize),limit:String(runPageSize)});
  const result = await api(`/api/runs?${params}`);
  if (selected !== areaAtStart) return;
  runPage = page; historyRuns = result.runs; historyTotal = result.total;
  renderRuns();
}
function setConnectionState(text, connected = true) {
  const conn = $('#connection');
  if (conn) conn.textContent = text;
  const dot = $('.status-dot');
  if (dot) dot.classList.toggle('disconnected', !connected);
}
function updateConnectionFromWorkspace() {
  const active = (workspace?.runs || []).filter(r => busy.has(r.status));
  setConnectionState(active.length ? `${active.length} active run${active.length === 1 ? '' : 's'}` : 'Ready', true);
}
async function renderArea() {
  areaNavigation(); const b = current();
  $('#model-bench-tab').hidden = selected !== 'ectogenesis';
  if (selected !== 'ectogenesis' && activeTab === 'model-bench') switchTab('evidence');
  $('#area-category').textContent = b.area; $('#area-title').textContent = b.title; $('#area-question').textContent = b.question;
  $('#query').value = b.query || ''; $('#reference-smiles').value = ''; $('#candidate-smiles').value = '';
  $('#reference-visual').replaceChildren(el('span','No structure selected'));
  $('#run-detail').replaceChildren(); clearNotice();
  $('#study-design-count').textContent = workspace.research_record_counts?.[selected] || '';
  selectedCampaignId = null; $('#link-campaign').checked = false;
  clearResearchRevision(true);
  const bpSelect = $('#bioprint-blueprint');
  if (bpSelect && [...bpSelect.options].some(o => o.value === selected) && bpSelect.value !== selected) {
    bpSelect.value = selected;
    invalidateReview();
  }
  renderBlueprint(); renderFindings(); renderNotes(); renderCampaign(); await loadRunPage(0); await renderResults();
  if(activeTab==='study-design')await loadResearchRecords(0);
  if (selected === 'ectogenesis' && activeTab === 'model-bench') {
    renderModelBench();
    await refreshModelBench();
  }
  if (!experimentRecords.length) await refreshExperiments().catch(error => notice(error.message, true));
  if (progressRecords === null) await refreshProgress().catch(error => notice(error.message, true));
}
async function refresh() {
  workspace = await api('/api/state');
  updateConnectionFromWorkspace();
  renderNotes(); renderCampaignRuns(); await loadRunPage(runPage); await renderResults();
}
async function submitJob(params) {
  const {campaign_id:explicitCampaignId, ...jobParams} = params;
  const campaignId = explicitCampaignId || ($('#link-campaign').checked ? selectedCampaignId : null);
  const run = await api('/api/jobs',{...jobParams,blueprint_id:selected,...(campaignId ? {campaign_id:campaignId} : {})});
  notice(`${run.kind} run queued. ${run.id.slice(0,12)}`);
  await refresh();
}

function campaignById() { return workspace.campaigns.find(c => c.id === selectedCampaignId && c.blueprint_id === selected) || null; }
function updateCampaignLink() {
  const campaign = campaignById(), toggle = $('#link-campaign');
  toggle.disabled = !campaign;
  if (!campaign) toggle.checked = false;
  $('#campaign-link-target').textContent = campaign ? campaign.title : 'Select a saved campaign to link runs';
  const molStatus = $('#molecule-campaign-status');
  if (molStatus) {
    molStatus.textContent = campaign && toggle.checked
      ? `Linked to campaign: ${campaign.title}`
      : campaign
        ? `Campaign "${campaign.title}" selected (check "Link future searches and compound runs" on Evidence to attach runs).`
        : 'Not linked to a campaign.';
  }
}
function updateProviderCap() {
  const boxes = $$('#providers input[type="checkbox"]');
  const checked = boxes.filter(box => box.checked).length;
  for (const box of boxes) {
    const keyMissing = box.dataset.keyMissing === 'true';
    box.disabled = keyMissing || (!box.checked && checked >= 8);
  }
  const hint = $('#provider-cap-hint');
  if (hint) {
    hint.textContent = checked === 0
      ? 'Select 1–8 providers per search (0 selected).'
      : checked >= 8
        ? '8 of 8 providers selected (maximum reached).'
        : `${checked} of 8 providers selected (1–8 allowed).`;
  }
}
function updateRdkitControls() {
  const available = Boolean(workspace?.rdkit_available);
  const note = $('#rdkit-unavailable-note');
  if (note) note.hidden = available;
  for (const selector of ['#compound-form button', '#variant-form button', '#compare-form button', '#conformer-form button']) {
    for (const button of $$(selector)) button.disabled = !available;
  }
}
function renderEvidenceAxes(campaign, preset = []) {
  const container = $('#campaign-evidence'); container.className='evidence-matrix';container.replaceChildren();
  const axes = workspace.campaign_frameworks?.[selected] || [];
  const saved = new Map([...(campaign?.evidence || []), ...preset].map(item => [item.axis_id,item]));
  for (const axis of axes) {
    const value = saved.get(axis.id) || {};
    const fieldset = el('fieldset',null,'evidence-axis'); fieldset.append(el('legend',axis.label),el('small',axis.prompt));
    const fields = el('div',null,'evidence-fields');
    for (const [field,label] of [['status','Source direction'],['value','Reported value'],['unit','Unit / denominator'],['comparator','Comparator'],['timepoint','Timepoint'],['source_url','Source URL'],['notes','Interpretation / limitations']]) {
      const wrapper = el('label',label);
      let input;
      if (field === 'status') {
        input = el('select');
        for (const option of ['not assessed','source reports positive signal','source reports mixed signal','source reports no signal','conflicting sources']) {
          const choice = el('option',option); choice.value = option; input.append(choice);
        }
      } else if (field === 'notes') {
        input = el('textarea'); input.rows = 2; input.maxLength = 3000;
      } else {
        input = el('input'); input.type = field === 'source_url' ? 'url' : 'text'; input.maxLength = 3000;
      }
      input.id = `evidence_${axis.id}_${field}`; input.dataset.axis = axis.id; input.dataset.field = field; input.value = value[field] || (field === 'status' ? 'not assessed' : '');
      wrapper.append(input); fields.append(wrapper);
    }
    fieldset.append(fields); container.append(fieldset);
  }
}
function collectCampaignEvidence() {
  return (workspace.campaign_frameworks?.[selected] || []).map(axis => {
    const entry = {axis_id:axis.id};
    for (const field of ['status','value','unit','comparator','timepoint','source_url','notes']) entry[field] = $(`#evidence_${axis.id}_${field}`).value.trim();
    return entry;
  });
}
const evidenceRecordFields = [
  ['source_type','Source type'],['source_title','Source title'],['source_url','Source URL'],['license','License'],
  ['species','Species / population'],['stage_track','Stage or model track'],['developmental_interval','Developmental interval'],
  ['model_system','Model system'],['comparator','Comparator'],['outcome','Outcome'],['measure','Measure / endpoint'],
  ['value','Reported value'],['unit','Unit / denominator'],['independent_unit','Independent unit'],['sample_size','Reported n'],
  ['follow_up','Follow-up / timepoint'],['status','Source status'],['direction','Interpretation direction'],
  ['dataset_sha256','Dataset SHA-256'],['notes','Design details and limitations'],
];
function renderEvidenceRecords(records=[]) {
  const container=$('#campaign-evidence-records');container.replaceChildren();
  const axes=workspace.campaign_frameworks?.[selected] || [];
  const heading=el('div',null,'evidence-record-heading');heading.append(el('h3','Source-linked observations'),el('p','Keep each source, species, stage, outcome, comparator, reported sample size and independent unit as its own record. Values remain source-reported; this form does not combine them.','boundary'));
  const add=el('button','Add source observation');add.type='button';
  if (!axes.length) {
    add.disabled = true;
    heading.append(add);
    container.append(heading);
    container.append(el('p','Source observations require configured evidence axes for this research area.','boundary'));
  } else {
    add.addEventListener('click',()=>renderEvidenceRecords([...collectCampaignEvidenceRecords(),{}]));
    heading.append(add);
    container.append(heading);
  }
  for(const record of records){
    const fieldset=el('fieldset',null,'evidence-record');fieldset.dataset.recordId=record.record_id || '';
    const legend=el('legend','Source observation');fieldset.append(legend);
    const axisLabel=el('label','Evidence question');const axis=el('select');axis.dataset.recordField='axis_id';
    for(const item of axes){const option=el('option',item.label);option.value=item.id;axis.append(option);}axis.value=record.axis_id || axes[0]?.id || '';axisLabel.append(axis);fieldset.append(axisLabel);
    const grid=el('div',null,'evidence-record-grid');
    for(const [field,label] of evidenceRecordFields){
      const wrapper=el('label',label);let control;
      if(field==='source_type'){control=el('select');for(const value of ['publication','preprint','dataset','trial_registry','patent','protocol','other']){const option=el('option',value.replaceAll('_',' '));option.value=value;control.append(option);}}
      else if(field==='status'){control=el('select');for(const value of ['not assessed','source reports positive signal','source reports mixed signal','source reports no signal','conflicting sources']){const option=el('option',value);option.value=value;control.append(option);}}
      else if(field==='direction'){control=el('select');for(const value of ['unclear','supports','contradicts','mixed']){const option=el('option',value);option.value=value;control.append(option);}}
      else if(field==='notes'){control=el('textarea');control.rows=2;}
      else{control=el('input');control.type=field==='source_url'?'url':'text';}
      control.dataset.recordField=field;control.maxLength=(field==='notes'||field==='source_url')?3000:800;control.value=record[field] || (field==='status'?'not assessed':field==='direction'?'unclear':field==='source_type'?'publication':'');wrapper.append(control);grid.append(wrapper);
    }
    fieldset.append(grid);const remove=el('button','Remove source observation');remove.type='button';remove.addEventListener('click',()=>{const idx=[...container.querySelectorAll('.evidence-record')].indexOf(fieldset);const remaining=collectCampaignEvidenceRecords();remaining.splice(idx,1);renderEvidenceRecords(remaining);const remainingRemove=[...container.querySelectorAll('.evidence-record > button')];if(remainingRemove.length)remainingRemove[Math.min(idx,remainingRemove.length-1)].focus();else container.querySelector('.evidence-record-heading button')?.focus();});fieldset.append(remove);container.append(fieldset);
  }
}
function collectCampaignEvidenceRecords() {
  return [...$('#campaign-evidence-records').querySelectorAll('.evidence-record')].map(fieldset=>{
    const record={record_id:fieldset.dataset.recordId};
    for(const control of fieldset.querySelectorAll('[data-record-field]'))record[control.dataset.recordField]=control.value.trim();
    return record;
  });
}
function renderCampaign() {
  const campaigns = workspace.campaigns.filter(c => c.blueprint_id === selected);
  if (selectedCampaignId && !campaigns.some(c => c.id === selectedCampaignId)) selectedCampaignId = null;
  $('#campaign-count').textContent = campaigns.length || '';
  const picker = $('#campaign-select'); picker.replaceChildren();
  const blank = el('option','New campaign'); blank.value = ''; picker.append(blank);
  for (const campaign of campaigns) { const option = el('option',campaign.title); option.value = campaign.id; picker.append(option); }
  picker.value = selectedCampaignId || '';
  const campaign = campaignById(), form = $('#campaign-form');
  for (const name of ['title','target','species','tissue','hypothesis','endpoint','falsifier','evidence_stage','study_design','reference_url','receptor','structure_notes','starter_id']) form.elements[name].value = campaign?.[name] || '';
  form.elements.experiment_ids.value=(campaign?.experiment_ids || []).join('\n');
  form.elements.model_bundle_ids.value=(campaign?.model_bundle_ids || []).join('\n');
  const starterPicker = $('#campaign-starter'); starterPicker.replaceChildren(el('option','Blank campaign'));
  starterPicker.options[0].value = '';
  for (const starter of workspace.campaign_starters?.[selected] || []) { const option = el('option',starter.title); option.value = starter.id; starterPicker.append(option); }
  starterPicker.value = campaign?.starter_id || '';
  renderEvidenceAxes(campaign);
  renderEvidenceRecords(campaign?.evidence_records || []);
  for (const [axis,index] of [['x',0],['y',1],['z',2]]) {
    form.elements[`center_${axis}`].value = campaign?.center?.[index] ?? 0;
    form.elements[`size_${axis}`].value = campaign?.size?.[index] ?? 20;
  }
  const tools = workspace.docking_tools || {};
  const engine = $('#docking-form').elements.engine;
  engine.querySelector('[value="vina"]').disabled = !tools.vina;
  engine.querySelector('[value="gnina"]').disabled = !tools.gnina;
  if (!tools.vina && tools.gnina) engine.value = 'gnina';
  else if (tools.vina && engine.selectedOptions[0]?.disabled) engine.value = 'vina';
  $('#docking-status').textContent = `Vina ${tools.vina ? 'available' : 'unavailable'} · GNINA ${tools.gnina ? 'available' : 'unavailable'}`;
  const dockDisabled = !campaign || (!tools.vina && !tools.gnina);
  $('#docking-form button[type="submit"]').disabled = dockDisabled;
  const dockReason = $('#docking-disable-reason');
  if (dockReason) {
    if (!tools.vina && !tools.gnina && !campaign) dockReason.textContent = 'Disabled: save a campaign and install AutoDock Vina or GNINA to run docking.';
    else if (!tools.vina && !tools.gnina) dockReason.textContent = 'Disabled: neither AutoDock Vina nor GNINA is available in this environment.';
    else if (!campaign) dockReason.textContent = 'Disabled: save the target campaign above before docking.';
    else dockReason.textContent = '';
  }
  const bundleLabel = $('#model-bundle-ids-label-text');
  if (bundleLabel) {
    bundleLabel.textContent = selected === 'ectogenesis'
      ? 'Linked model bundle IDs'
      : 'Linked model bundle IDs (artificial-womb model bench only)';
  }
  updateCampaignLink();
  renderCampaignRuns();
}
async function saveCampaign() {
  const form = $('#campaign-form');
  const values = Object.fromEntries(new FormData(form));
  const splitIds=value=>String(value || '').split(/\r?\n/).map(item=>item.trim()).filter(Boolean);
  const saved = await api('/api/campaigns',{...values,experiment_ids:splitIds(values.experiment_ids),model_bundle_ids:splitIds(values.model_bundle_ids),evidence:collectCampaignEvidence(),evidence_records:collectCampaignEvidenceRecords(),id:selectedCampaignId || '',blueprint_id:selected});
  workspace = await api('/api/state');
  selectedCampaignId = saved.id;
  renderCampaign();
  notice('Campaign saved.');
  return saved;
}
function renderCampaignRuns() {
  const container = $('#campaign-runs');
  if (!container) return;
  const runs = workspace.runs.filter(r => r.campaign_id === selectedCampaignId);
  container.replaceChildren();
  if (!selectedCampaignId || !runs.length) { container.append(el('p',selectedCampaignId ? 'No runs linked to this campaign.' : 'Save a campaign to start attaching runs.','empty')); return; }
  const controlRoles = new Set(['known_active', 'known_inactive', 'reference_pose']);
  const isControlRun = run => {
    if (run.role) return controlRoles.has(run.role);
    return run.kind === 'docking' && /\b(known active|known inactive|reference pose)\b/i.test(run.summary || '');
  };
  const renderGroup = (title, items, emptyText) => {
    const group = el('div', null, 'campaign-runs-group');
    group.append(el('h3', title));
    if (!items.length) { group.append(el('p', emptyText, 'method-note')); return group; }
    const table = el('table'), thead = el('thead'), header = el('tr'), tbody = el('tbody');
    ['Started','Operation','Status','Result'].forEach(label => header.append(thCol(label)));
    thead.append(header);
    for (const run of items) {
      const row = el('tr'), statusCell = el('td');
      statusCell.append(badge(run.status, run.status));
      row.append(el('td',new Date(run.created_utc).toLocaleString()),el('td',run.kind),statusCell,el('td',run.summary || run.error || 'Pending'));
      tbody.append(row);
    }
    table.append(thead, tbody);
    group.append(wrapTable(table, title));
    return group;
  };
  const controls = runs.filter(isControlRun);
  const candidates = runs.filter(r => !isControlRun(r));
  container.append(
    renderGroup('Control docking runs', controls, 'No control docking runs (known active, known inactive, or bound reference pose) recorded for this campaign yet.'),
    renderGroup('Candidate and linked runs', candidates, 'No candidate docking, search, or chemistry runs recorded for this campaign yet.'),
  );
}
$$('[data-tab]').forEach(button => button.addEventListener('click',task(async () => {
  switchTab(button.dataset.tab);
  if (activeTab === 'progress') await refreshProgress();
  if (button.dataset.tab === 'models') await refreshFoundationModels();
  if (button.dataset.tab === 'model-bench') await refreshModelBench();
  if (button.dataset.tab === 'study-design') await loadResearchRecords(0);
})));
$('#research-record-type').addEventListener('change',event=>{
  const defaultTemplate=JSON.stringify(researchTemplates[researchEditorType],null,2).trim();
  const currentContent=$('#research-record-content').value.trim();
  const hasEdits=Boolean(currentContent)&&currentContent!==defaultTemplate;
  if(hasEdits&&!window.confirm('Discard the current structured content and load the selected template?')){
    event.currentTarget.value=researchEditorType;return;
  }
  clearResearchRevision();
  researchEditorType=event.currentTarget.value;researchRecordTemplate();
});
$('#research-record-new').addEventListener('click',()=>{
  clearResearchRevision(true);$('#research-record-form').elements.title.focus();
});
if($('#research-revision-cancel'))$('#research-revision-cancel').addEventListener('click',()=>{
  clearResearchRevision(true);$('#research-record-type').focus();
});
$('#research-record-form').addEventListener('submit',task(async event=>{
  event.preventDefault();const form=event.currentTarget,blueprintAtStart=selected;
  let content;try{content=JSON.parse($('#research-record-content').value);}catch{throw new Error('Structured content must be valid JSON. Start from the example shown in the editor.');}
  const values=Object.fromEntries(new FormData(form));
  const saved=await api('/api/research-records',{...values,blueprint_id:blueprintAtStart,content});
  if(selected!==blueprintAtStart)return;
  workspace.research_record_counts=workspace.research_record_counts||{};
  workspace.research_record_counts[selected]=(workspace.research_record_counts[selected]||0)+1;
  clearResearchRevision(true);
  await loadResearchRecords(0);notice(`${saved.record_type.replaceAll('_',' ')} revision ${saved.revision_number} saved with SHA-256 ${saved.content_sha256}.`);
}));
$('#source-filter').addEventListener('change',renderRecords); $('#record-filter').addEventListener('input',renderRecords);
$('#passing-only').addEventListener('change',renderChemistry);
$('#refresh-experiments').addEventListener('click',task(refreshExperiments));
$('#refresh-progress').addEventListener('click',task(refreshProgress));
$('#progress-topic').addEventListener('change',renderProgress);
if ($('#refresh-models')) $('#refresh-models').addEventListener('click',task(refreshFoundationModels));
if ($('#refresh-talkfold-runs')) $('#refresh-talkfold-runs').addEventListener('click',task(async () => {
  const outcome = await refreshTalkFoldRuns();
  if (outcome && !outcome.stale) {
    _updateModelsPartialNotice();
  }
}));
if ($('#models-area')) $('#models-area').addEventListener('change',renderFoundationModels);
if ($('#models-repo')) $('#models-repo').addEventListener('change',renderFoundationModels);
if ($('#models-category')) $('#models-category').addEventListener('change',renderFoundationModels);
$('#refresh-model-bench').addEventListener('click',task(refreshModelBench));
$('#chemistry-run').addEventListener('change',task(async event => {
  const area = selected, loaded = await getRun(event.target.value);
  if (selected !== area) return;
  chemistryRun = loaded;
  if (loaded.result?.molecules?.[0]) setReference(loaded.result.molecules[0]);
  renderChemistry();
}));
$('#search-form').addEventListener('submit',task(async event => {
  event.preventDefault();
  const providers = $$('#providers input:checked').map(n => n.value);
  if (!providers.length) throw new Error('Select at least 1 provider before searching.');
  await submitJob({kind:'search',query:$('#query').value,limit:Number($('#limit').value),providers});
}));
$('#campaign-select').addEventListener('change',task(async event => { selectedCampaignId = event.target.value || null; $('#link-campaign').checked = false; renderCampaign(); }));
$('#new-campaign').addEventListener('click',() => { selectedCampaignId = null; renderCampaign(); $('#campaign-form [name=title]').focus(); });
$('#campaign-starter').addEventListener('change',event => {
  if (!event.target.value) {
    selectedCampaignId = null; $('#link-campaign').checked = false;
    renderCampaign();
    notice('Campaign form reset to blank.');
    return;
  }
  const starter = (workspace.campaign_starters?.[selected] || []).find(item => item.id === event.target.value);
  if (!starter) return;
  selectedCampaignId = null; $('#link-campaign').checked = false;
  renderCampaign();
  const form = $('#campaign-form');
  for (const name of ['title','target','species','tissue','hypothesis','endpoint','falsifier','evidence_stage','study_design','reference_url','structure_notes']) form.elements[name].value = starter[name] || '';
  form.elements.starter_id.value = starter.id;
  renderEvidenceAxes(null,starter.evidence || []);
  renderEvidenceRecords(starter.evidence_records || []);
  $('#campaign-starter').value = starter.id;
  updateCampaignLink();
  notice('Reference campaign loaded. Verify its source methods and adapt the hypothesis before saving.');
});
$('#link-campaign').addEventListener('change',() => {
  if ($('#link-campaign').checked && !campaignById()) $('#link-campaign').checked = false;
  updateCampaignLink();
});
$('#campaign-form').addEventListener('submit',task(async event => { event.preventDefault(); await saveCampaign(); }));
$('#docking-form').addEventListener('submit',task(async event => {
  event.preventDefault();
  if (!campaignById()) throw new Error('Save a target campaign before docking.');
  const values = Object.fromEntries(new FormData(event.target));
  await saveCampaign();
  await submitJob({kind:'docking',campaign_id:selectedCampaignId,...values,exhaustiveness:Number(values.exhaustiveness),num_modes:Number(values.num_modes),cpu:Number(values.cpu),seed:Number(values.seed)});
}));
$('#compound-form').addEventListener('submit',task(async event => {
  event.preventDefault();
  await submitJob({kind:event.submitter.value,name:$('#compound-name').value,threshold:Number($('#threshold').value)});
  chemistryRun = null;
  $('#reference-smiles').value = '';
}));
$('#variant-form').addEventListener('submit',task(async event => { event.preventDefault(); await submitJob({kind:'variants',smiles:$('#reference-smiles').value,max_mw:Number($('#max-mw').value),max_tpsa:Number($('#max-tpsa').value)}); }));
$('#compare-form').addEventListener('submit',task(async event => { event.preventDefault(); await submitJob({kind:'compare',smiles:$('#reference-smiles').value,candidate:$('#candidate-smiles').value}); }));
$('#conformer-form').addEventListener('submit',task(async event => { event.preventDefault(); await submitJob({kind:'conformers',smiles:$('#reference-smiles').value,conformers:Number($('#conformer-count').value),seed:Number($('#seed').value)}); }));
$('#blueprint-form').addEventListener('submit',task(async event => { event.preventDefault(); const saved = await api('/api/blueprints',{...Object.fromEntries(new FormData(event.target)),id:selected}); await refresh(); areaNavigation(); $('#area-title').textContent = saved.title; $('#area-question').textContent = saved.question; $('#area-category').textContent = saved.area; $('#query').value = saved.query; notice('Blueprint saved.'); }));
$('#note-form').addEventListener('submit',task(async event => { event.preventDefault(); await api('/api/notes',{...Object.fromEntries(new FormData(event.target)),blueprint_id:selected}); event.target.reset(); await refresh(); notice('Observation saved with its source type and review status.'); }));
$('#new-blueprint').addEventListener('click',task(async () => { const item = await api('/api/blueprints',{title:'Untitled research blueprint',area:'Open exploration'}); workspace = await api('/api/state'); selected = item.id; chemistryRun = null; await renderArea(); switchTab('blueprint'); $('#blueprint-form [name=title]').select(); }));
$('#export').addEventListener('click',task(async () => {
  const includeNotes = $('#include-notes').checked;
  const response = await fetch(`/api/export/${encodeURIComponent(selected)}.zip?include_notes=${includeNotes ? '1' : '0'}`);
  if (!response.ok) { const detail = await response.json(); throw new Error(detail.error || `Export failed (${response.status})`); }
  const url = URL.createObjectURL(await response.blob()), a = el('a'); a.href = url; a.download = `regen-${selected}-dossier.zip`; a.click();
  setTimeout(() => URL.revokeObjectURL(url),1000);
  notice(includeNotes ? 'Dossier archive downloaded with manual notes included.' : 'Dossier archive downloaded. Manual notes were excluded.');
}));

async function init() {
  const progressLoad = refreshProgress().catch(error => notice(error.message,true));
  try {
    initialWorkspacePromise = api('/api/state');
    workspace = await initialWorkspacePromise;
  } catch (error) {
    setConnectionState('Disconnected', false);
    throw error;
  }
  researchRecordTemplate();
  if (!workspace.blueprints.some(b => b.id === selected)) selected = workspace.blueprints[0].id;
  updateConnectionFromWorkspace();
  setInterval(task(async () => {
    if (refreshing || !workspace?.runs?.some(r => busy.has(r.status))) return;
    refreshing = true;
    try {
      const previous = new Set(workspace.runs.filter(r => busy.has(r.status)).map(r => r.id));
      await refresh();
      const finished = workspace.runs.filter(r => previous.has(r.id) && !busy.has(r.status));
      for (const run of finished) {
        if (run.blueprint_id !== selected) continue;
        notice(`${run.kind}: ${run.summary || run.error || run.status}`,run.status === 'failed');
        if (!['search','docking'].includes(run.kind) && ['complete','partial'].includes(run.status)) {
          const loaded = await getRun(run.id,run.status);
          if (run.blueprint_id !== selected) continue;
          chemistryRun = loaded;
          if (['compound','neighbors'].includes(run.kind) && chemistryRun.result?.molecules?.[0]) setReference(chemistryRun.result.molecules[0]);
          renderChemistry();
        }
      }
    } finally { refreshing = false; }
  }),2000);
  $('#compute-status').textContent = workspace.rdkit_available ? 'RDKit available · CPU' : 'RDKit unavailable';
  updateRdkitControls();
  for (const provider of workspace.providers) {
    const label = el('label'), input = el('input'); input.type = 'checkbox'; input.value = provider.id;
    const keyMissing = Boolean(provider.key_required && !provider.key_configured);
    input.dataset.keyMissing = String(keyMissing);
    input.checked = ['pubmed','europepmc','trials'].includes(provider.id);
    input.disabled = keyMissing;
    input.addEventListener('change', updateProviderCap);
    label.append(input,document.createTextNode(provider.name));
    if (provider.key_configured) label.append(el('small','key set'));
    if (keyMissing) label.append(el('small','key missing'));
    $('#providers').append(label);
  }
  updateProviderCap();
  switchTab(activeTab);
  await progressLoad;
  await renderArea();
}
init().catch(error => {
  if (!workspace) setConnectionState('Disconnected', false);
  notice(error.message,true);
});

// Bioprinting exchange panel (Phases F/G): preview-first local file exchange.
(() => {
  const file = document.getElementById('bioprint-file');
  const previewButton = document.getElementById('bioprint-preview');
  const applyButton = document.getElementById('bioprint-apply');
  const exportButton = document.getElementById('bioprint-export');
  const status = document.getElementById('bioprint-status');
  const querySelect = document.getElementById('bioprint-query');
  const blueprintSelect = document.getElementById('bioprint-blueprint');
  const submitQueryButton = document.getElementById('bioprint-submit-query');
  if (file === null || previewButton === null) return;
  let pending = null;
  let generation = 0, applying = false;
  let review = null;
  const selection = document.getElementById('bioprint-selection');
  const show = value => { status.textContent = typeof value === 'string' ? value : JSON.stringify(value, null, 2); };
  invalidateReview = () => {
    review = null;
    if (submitQueryButton) submitQueryButton.disabled = true;
  };
  file.addEventListener('change', () => {
    ++generation;
    pending = null;
    applyButton.disabled = true;
  });
  if (querySelect) querySelect.addEventListener('change', invalidateReview);
  if (blueprintSelect) blueprintSelect.addEventListener('change', invalidateReview);
  const refreshSelection = async () => {
    const response = await fetch('/api/bioprint/state');
    if (!response.ok) throw new Error('Could not load exchange records');
    const state = await response.json();
    selection.replaceChildren();
    let hasArtifacts = false;
    for (const [key, group] of Object.entries({ hypothesisIds: 'hypotheses', queryIds: 'queries', modelRunIds: 'modelRuns', evidenceIds: 'evidence', artifactIds: 'artifacts' })) {
      for (const record of state[group] || []) {
        const label = document.createElement('label'), input = document.createElement('input');
        input.type = 'checkbox'; input.dataset.selection = key; input.value = record.id;
        if (group === 'artifacts') {
          input.checked = false;
          input.disabled = true;
          hasArtifacts = true;
        } else {
          input.checked = true;
        }
        label.append(input, document.createTextNode(` ${group}: ${record.id}`));
        selection.append(label);
      }
    }
    if (hasArtifacts) {
      selection.append(el('p', 'Desk does not store raw artifact bytes; artifact entries are listed for reference only.', 'boundary'));
    }
    querySelect.replaceChildren();
    for (const query of state.queries || []) {
      const option = document.createElement('option'); option.value = query.id; option.textContent = `${query.id}: ${query.query}`; querySelect.append(option);
    }
    invalidateReview();
    if (blueprintSelect) {
      const previous = blueprintSelect.value;
      blueprintSelect.replaceChildren();
      const deskState = workspace?.blueprints
        ? workspace
        : await (initialWorkspacePromise || api('/api/state'));
      for (const item of deskState.blueprints || []) {
        const option = document.createElement('option'); option.value = item.id; option.textContent = `${item.id}: ${item.title}`; blueprintSelect.append(option);
      }
      const available = [...blueprintSelect.options].map(o => o.value);
      if (available.includes(selected)) blueprintSelect.value = selected;
      else if (available.includes(previous)) blueprintSelect.value = previous;
    }
  };
  document.getElementById('bioprint-refresh').addEventListener('click', () => refreshSelection().catch(error => show(String(error))));
  previewButton.addEventListener('click', async () => {
    if (applying) return;
    const operation = ++generation;
    pending = null; applyButton.disabled = true;
    const chosen = file.files && file.files[0];
    if (!chosen) { show('Select a bundle file first.'); return; }
    try {
      if (chosen.size > 5 * 1024 * 1024) throw new Error('Exchange manifest exceeds 5 MiB');
      const bundle = JSON.parse(await chosen.text());
      if (operation !== generation) return;
      const response = await fetch('/api/bioprint/preview', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(bundle) });
      const preview = await response.json();
      if (operation !== generation) return;
      if (!response.ok) { show(preview.error || 'Preview failed'); return; }
      pending = { bundle, preview: { bundleSha256: preview.bundleSha256, expectedStoreSha256: preview.expectedStoreSha256 } }; applyButton.disabled = preview.blockedReasons.length > 0;
      show(preview);
    } catch (error) { if (operation === generation) show(String(error)); }
  });
  applyButton.addEventListener('click', async () => {
    if (pending === null || applying) return;
    applying = true;
    applyButton.disabled = true;
    previewButton.disabled = true;
    try {
      const response = await fetch('/api/bioprint/apply', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(pending) });
      const result = await response.json();
      show(response.ok ? result : (result.error || 'Apply failed'));
      if (response.ok) { pending = null; applyButton.disabled = true; await refreshSelection(); }
    } catch (error) { show(String(error)); }
    finally { applying = false; previewButton.disabled = false; pending = null; applyButton.disabled = true; }
  });
  exportButton.addEventListener('click', async () => {
    try {
      const payload = {};
      for (const input of selection.querySelectorAll('input:checked')) (payload[input.dataset.selection] ||= []).push(input.value);
      const runIds = document.getElementById('bioprint-run-ids').value.split(',').map(id => id.trim()).filter(Boolean);
      if (runIds.length) payload.deskRunIds = runIds;
      const totalSelected = Object.values(payload).reduce((sum, items) => sum + items.length, 0);
      if (!totalSelected) {
        show('Select at least one exchange record or enter at least one Desk run ID before exporting.');
        return;
      }
      const response = await fetch('/api/bioprint/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      if (!response.ok) throw new Error((await response.json()).error || 'Export failed');
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'bioprint-results.zip'; anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      show('Selected results downloaded. Extract the ZIP and select its manifest and artifact files in Workbench.');
    } catch (error) { show(String(error)); }
  });
  document.getElementById('bioprint-review-query').addEventListener('click', async () => {
    invalidateReview();
    try {
      const blueprintId = blueprintSelect.value;
      const response = await fetch('/api/bioprint/review-query', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ queryId: querySelect.value, blueprintId }) });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      review = { queryId: result.queryId, blueprintId, reviewToken: result.reviewToken, confirmed: true };
      show(result); submitQueryButton.disabled = false;
    } catch (error) { show(String(error)); }
  });
  submitQueryButton.addEventListener('click', async () => {
    if (!review) return;
    const request = review; invalidateReview();
    try {
      const response = await fetch('/api/bioprint/submit-query', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request) });
      const result = await response.json();
      if (!response.ok) {
        show(result.error || `Query submission failed (${response.status})`);
        return;
      }
      show(result);
      await refresh().catch(() => {});
    } catch (error) { show(`Submission outcome unknown; do not automatically retry: ${error}`); }
  });
  refreshSelection().catch(error => show(String(error)));
})();
