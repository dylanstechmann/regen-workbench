'use strict';

const { describe, it } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const deskAppSource = fs.readFileSync(
  path.join(__dirname, '../tools/desk/app.js'),
  'utf8',
);
const publicAppSource = fs.readFileSync(
  path.join(__dirname, '../tools/public_desk/app.js'),
  'utf8',
);

function makeNode(tag, text = '', className = '') {
  return {
    tag,
    tagName: tag.toUpperCase(),
    text,
    className,
    children: [],
    options: [],
    value: '',
    disabled: false,
    hidden: false,
    textContent: text ?? '',
    dataset: {},
    id: '',
    selectedIndex: 0,
    listeners: {},
    attrs: {},
    focused: false,
    scrolledIntoView: null,
    setAttribute(name, value) {
      this.attrs[name] = String(value);
      if (name === 'scope') this.scope = String(value);
    },
    getAttribute(name) {
      return this.attrs[name] ?? null;
    },
    append(...children) {
      for (const child of children) {
        this.children.push(child);
        if (tag === 'select') this.options.push(child);
      }
    },
    replaceChildren(...children) {
      this.children = [...children];
      if (tag === 'select') this.options = [...children];
    },
    addEventListener(type, fn) {
      (this.listeners[type] ||= []).push(fn);
    },
    trigger(type, event = {}) {
      for (const fn of this.listeners[type] || []) fn(event);
    },
    focus() {
      this.focused = true;
    },
    scrollIntoView(opts) {
      this.scrolledIntoView = opts;
    },
  };
}

function collectText(node) {
  if (node == null) return '';
  if (typeof node === 'string') return node;
  const own = node.textContent || node.text || '';
  const childText = (node.children || []).map(collectText).join(' ');
  return `${own} ${childText}`.trim();
}

function collectTags(node, tagName, out = []) {
  if (!node || typeof node === 'string') return out;
  if (node.tag === tagName) out.push(node);
  for (const child of node.children || []) collectTags(child, tagName, out);
  return out;
}

function buildModelsContext(apiImpl) {
  const startMarker = '// @test-export:models:start';
  const endMarker = '// @test-export:models:end';
  const startIdx = deskAppSource.indexOf(startMarker);
  const endIdx = deskAppSource.indexOf(endMarker);
  assert.ok(startIdx !== -1 && endIdx > startIdx, 'Missing models test-export markers in tools/desk/app.js');
  const slice = deskAppSource.slice(startIdx + startMarker.length, endIdx);

  const nodes = {
    '#models-records': makeNode('div'),
    '#models-provider-status': makeNode('div'),
    '#models-filter-status': makeNode('div'),
    '#models-count': makeNode('span'),
    '#models-boundary': makeNode('p'),
    '#models-area': makeNode('select'),
    '#models-repo': makeNode('select'),
    '#models-category': makeNode('select'),
    '#refresh-models': makeNode('button'),
    '#talkfold-runs-records': makeNode('div'),
    '#talkfold-runs-status': makeNode('div'),
  };
  const notices = [];
  const context = {
    el: (tag, text, className) => makeNode(tag, text, className),
    badge: (text, cls = '') => makeNode('span', text, `tag ${cls}`),
    safeLink: (title, url) => Object.assign(makeNode('a', title), { href: url }),
    Option: function Option(text, value) {
      this.text = text;
      this.value = value;
      this.tag = 'option';
    },
    encodeURIComponent,
    $: (selector) => nodes[selector] || null,
    notice: (msg, error = false) => notices.push({ msg, error }),
    foundationModelState: null,
    virtualCellAdapterState: null,
    talkfoldRunState: null,
    talkfoldRunsError: null,
    modelsRequestGeneration: 0,
    modelsLoading: false,
    modelsError: null,
    modelsProviderStatusDirty: true,
    api: apiImpl,
  };
  vm.createContext(context);
  vm.runInContext(slice, context);
  return { context, nodes, notices };
}

function sampleCatalog() {
  return {
    epistemic_boundary: 'in_silico_or_synthetic_only',
    scientific_review: 'not_established_by_this_tool',
    total_count: 3,
    available_areas: ['dental', 'nanomedicine', 'senescence'],
    available_repos: ['anagen', 'regen-workbench'],
    provider_readiness: {
      nvidia_nim: { env_var: 'NVIDIA_API_KEY', configured: true },
      omtx: { env_var: 'OMTX_API_KEY', configured: false },
    },
    models: [
      {
        id: 'cellgemma-e4b',
        name: 'CellGemma E4B',
        organization: 'Google',
        upstream_id: 'google/cellgemma-e4b',
        modality: 'single_cell_perturbation',
        category: 'virtual_cell_foundation_model',
        integration_status: 'request_schema_ready_opt_in_endpoint',
        evidence_tier_ceiling: 'in_silico_or_synthetic_only',
        license_review_required: true,
        license: 'Gemma Terms',
        local_16gb_vram_fit: 'feasible_quantized_or_sglang',
        provider_routes: ['local_sglang'],
        cli_entrypoint: 'regen cellgemma',
        architecture: 'Multimodal decoder',
        domain_notes: 'Perturbation notes',
        research_desk_areas: ['dental', 'senescence'],
        target_portfolio_repos: ['regen-workbench'],
        required_negative_controls: ['DMSO control'],
        urls: ['https://example.org/cellgemma'],
      },
      {
        id: 'nvidia-boltz2',
        name: 'NVIDIA Boltz-2',
        organization: 'NVIDIA',
        upstream_id: 'nvidia/boltz2',
        modality: 'protein_ligand_cofolding',
        category: 'structural_or_hosted_provider',
        integration_status: 'live_cli_adapter',
        evidence_tier_ceiling: 'in_silico_or_synthetic_only',
        license_review_required: true,
        license: 'NVIDIA BioNeMo',
        local_16gb_vram_fit: 'hosted_nim_recommended',
        provider_routes: ['nvidia_nim'],
        cli_entrypoint: 'regen boltz2',
        architecture: 'Diffusion co-folding',
        domain_notes: 'Co-folding notes',
        research_desk_areas: ['nanomedicine'],
        target_portfolio_repos: ['anagen', 'regen-workbench'],
        required_negative_controls: ['Known inactive'],
        urls: ['https://example.org/boltz2'],
      },
      {
        id: 'arc-state-st',
        name: 'Arc State ST',
        organization: 'Arc Institute',
        upstream_id: 'arcinstitute/SE-ST',
        modality: 'perturbation_transition',
        category: 'virtual_cell_foundation_model',
        integration_status: 'cataloged_link_and_route_only',
        evidence_tier_ceiling: 'in_silico_or_synthetic_only',
        license_review_required: true,
        license: 'Apache-2.0',
        local_16gb_vram_fit: 'cloud_recommended',
        provider_routes: ['local_gpu'],
        cli_entrypoint: null,
        architecture: 'State transition model',
        domain_notes: 'State notes',
        research_desk_areas: ['dental'],
        target_portfolio_repos: ['anagen'],
        required_negative_controls: ['Vehicle control'],
        urls: ['https://example.org/arc'],
      },
    ],
  };
}

function sampleAdapters() {
  return {
    env_readiness: {
      NVIDIA_API_KEY: { configured: true },
      OMTX_API_KEY: { configured: false },
      CELLGEMMA_ENDPOINT_URL: { configured: false },
    },
    by_model_id: {
      'cellgemma-e4b': {
        adapter_id: 'cellgemma',
        request_schema: 'cellgemma-perturbation-request/1',
        output_dir: 'data/virtual_cells/cellgemma',
        dry_run_fixtures: ['examples/cellgemma.json'],
        cli_commands: [
          'regen cellgemma validate REQUEST.json',
          'regen vc validate --adapter cellgemma REQUEST.json',
        ],
      },
      'arc-state-st': {
        adapter_id: 'arc-state-st',
        request_schema: 'arc-state-st-request/1',
        output_dir: 'data/virtual_cells/arc-state-st',
        dry_run_fixtures: ['examples/arc-state-st.json'],
        cli_commands: ['regen vc validate --adapter arc-state-st REQUEST.json'],
      },
    },
  };
}

function sampleTalkFoldRuns() {
  return {
    available: true,
    read_only: true,
    remote_execution_via_desk_allowed: false,
    message: 'Receipt SHA-256 hashes verify file integrity; they do not establish biological validity.',
    total_count: 2,
    verified_count: 1,
    bundles: [
      {
        bundle_id: '2026-12-31-bclxl-smoke',
        verified: true,
        target_id: 'bclxl_4qnq_bh3_pocket_steering',
        research_area: 'senescence',
        backbone: 'boltz2',
        execution_mode: 'colab_mcp_split',
        backend: 'codex',
        api_provider: null,
        seed_idx: 0,
        created_utc: '2026-12-31T15:00:00Z',
        structure_compare_status: 'computed',
        instruction: 'Widen BH3 groove rim gently.',
        is_noop: false,
        evidence_tier: 'in_silico_or_synthetic_only',
        license: 'LicenseRef-MITNC-1.0',
        colab_cu_audit: {
          session_name: 'regen-tf-bclxl',
          gpu: 'L4',
          cu_delta: 1.25,
          sessions_clear_after: true,
        },
        samples: [
          {
            sample_idx: 0,
            cif_filename: 'sample_0.cif',
            ranking_score: 0.8812,
            rmsd_vs_baseline_ca: 1.742,
            rmsd_vs_reference_ca: 1.315,
            contact_delta_vs_baseline: null,
          },
        ],
        negative_controls: [
          {
            kind: 'unsteered_baseline',
            description: 'Unsteered Boltz-2 baseline.',
            status: 'recorded',
            artifact_filename: 'b0_sample_0.cif',
          },
        ],
        outputs: ['b0_sample_0.cif', 'receipt.json', 'sample_0.cif'],
      },
      {
        bundle_id: '2026-12-31-tampered',
        verified: false,
        error: 'SHA-256 mismatch for sample_0.cif',
        outputs: [],
      },
    ],
  };
}

describe('ResearchDesk Models & Tools UI', () => {
  it('filters by area, repo, and category, updates live counter, dedupes env badges, and renders separate <code> CLI items', async () => {
    const catalog = sampleCatalog();
    const adapters = sampleAdapters();
    const tfRuns = { available: false, bundles: [], message: 'No local bundles' };
    const { context, nodes, notices } = buildModelsContext(async (url) => {
      if (url === '/api/foundation-models') return catalog;
      if (url === '/api/virtual-cell-adapters') return adapters;
      if (url === '/api/talkfold/runs') return tfRuns;
      throw new Error(`Unexpected URL: ${url}`);
    });

    await context.refreshFoundationModels();
    assert.equal(notices.length, 0);
    assert.equal(nodes['#models-count'].textContent, '3');
    assert.equal(nodes['#models-filter-status'].textContent, '3 of 3 models');

    // Env badges deduplicated across provider_readiness and env_readiness (NVIDIA_API_KEY + OMTX_API_KEY + CELLGEMMA_ENDPOINT_URL = 3)
    const providerBadges = nodes['#models-provider-status'].children;
    assert.equal(providerBadges.length, 3);
    assert.deepEqual(
      providerBadges.map((b) => b.text),
      [
        'NVIDIA_API_KEY: configured (not verified)',
        'OMTX_API_KEY: not set',
        'CELLGEMMA_ENDPOINT_URL: not set',
      ],
    );

    // Separate <code> elements for CLI commands (never joined with " | ")
    const codeNodes = collectTags(nodes['#models-records'], 'code');
    assert.deepEqual(
      codeNodes.map((n) => n.text),
      [
        'regen cellgemma validate REQUEST.json',
        'regen vc validate --adapter cellgemma REQUEST.json',
        'regen vc validate --adapter arc-state-st REQUEST.json',
      ],
    );
    assert.ok(!collectText(nodes['#models-records']).includes(' | '));

    // Reconciled status for cataloged_link_and_route_only with attached adapter
    assert.ok(collectText(nodes['#models-records']).includes('opt-in adapter schema'));

    // Filter by area + repo without rebuilding provider status strip
    const sentinelStrip = nodes['#models-provider-status'].children;
    nodes['#models-area'].value = 'dental';
    nodes['#models-repo'].value = 'anagen';
    context.renderFoundationModels();
    assert.equal(nodes['#models-filter-status'].textContent, '1 of 3 models');
    assert.equal(nodes['#models-records'].children.length, 1);
    assert.ok(collectText(nodes['#models-records']).includes('Arc State ST'));
    assert.strictEqual(nodes['#models-provider-status'].children, sentinelStrip);

    // Category filter with empty match shows explicit empty state
    nodes['#models-category'].value = 'structural_or_hosted_provider';
    context.renderFoundationModels();
    assert.equal(nodes['#models-filter-status'].textContent, '0 of 3 models');
    assert.ok(collectText(nodes['#models-records']).includes('No cataloged models match'));
  });

  it('surfaces /api/virtual-cell-adapters failure via notice while still rendering the base catalog', async () => {
    const catalog = sampleCatalog();
    const tfRuns = { available: false, bundles: [], message: 'No local bundles' };
    const { context, nodes, notices } = buildModelsContext(async (url) => {
      if (url === '/api/foundation-models') return catalog;
      if (url === '/api/virtual-cell-adapters') throw new Error('Adapter endpoint offline');
      if (url === '/api/talkfold/runs') return tfRuns;
      throw new Error(`Unexpected URL: ${url}`);
    });

    await context.refreshFoundationModels();
    assert.equal(notices.length, 1);
    assert.equal(notices[0].error, true);
    assert.match(notices[0].msg, /Adapter endpoint offline/);
    assert.equal(nodes['#models-filter-status'].textContent, '3 of 3 models');
    assert.equal(nodes['#models-records'].children.length, 3);
  });

  it('guards against stale concurrent responses and clears stale cards on catalog failure', async () => {
    const catalog = sampleCatalog();
    const adapters = sampleAdapters();
    const deferreds = [];
    const { context, nodes } = buildModelsContext((url) => {
      if (url === '/api/virtual-cell-adapters') return Promise.resolve(adapters);
      if (url === '/api/talkfold/runs') return Promise.resolve({ available: false, bundles: [] });
      return new Promise((resolve, reject) => deferreds.push({ resolve, reject }));
    });

    const older = context.refreshFoundationModels();
    const newer = context.refreshFoundationModels();
    assert.equal(nodes['#refresh-models'].disabled, true);

    // Resolve newer with filtered 1-model catalog, then resolve older with 3-model catalog
    const newerCatalog = { ...catalog, total_count: 1, models: [catalog.models[1]] };
    deferreds[1].resolve(newerCatalog);
    await newer;
    assert.equal(nodes['#refresh-models'].disabled, false);
    assert.equal(nodes['#models-filter-status'].textContent, '1 of 1 models');

    deferreds[0].resolve(catalog);
    await older;
    assert.equal(nodes['#models-filter-status'].textContent, '1 of 1 models');
    assert.ok(collectText(nodes['#models-records']).includes('NVIDIA Boltz-2'));
    assert.ok(!collectText(nodes['#models-records']).includes('CellGemma E4B'));

    // Now simulate a failing reload: stale cards must be cleared and error rendered
    deferreds.length = 0;
    const failing = context.refreshFoundationModels();
    assert.equal(context.foundationModelState, null);
    assert.ok(collectText(nodes['#models-records']).includes('Loading cataloged models'));
    deferreds[0].reject(new Error('Backend 503'));
    await assert.rejects(failing, /Backend 503/);
    assert.equal(context.foundationModelState, null);
    assert.equal(nodes['#models-count'].textContent, '');
    assert.ok(!collectText(nodes['#models-records']).includes('NVIDIA Boltz-2'));
    assert.ok(collectText(nodes['#models-records']).includes('Backend 503'));
  });

  it('renders verified TalkFold runs with accessible tables and disambiguated links, withholds tampered bundles, and filters by area', async () => {
    const catalog = sampleCatalog();
    const adapters = sampleAdapters();
    const tfRuns = sampleTalkFoldRuns();
    const { context, nodes, notices } = buildModelsContext(async (url) => {
      if (url === '/api/foundation-models') return catalog;
      if (url === '/api/virtual-cell-adapters') return adapters;
      if (url === '/api/talkfold/runs') return tfRuns;
      throw new Error(`Unexpected URL: ${url}`);
    });

    await context.refreshFoundationModels();
    assert.equal(notices.length, 0);
    const tfCards = nodes['#talkfold-runs-records'].children;
    assert.equal(tfCards.length, 2);

    // Verified bundle shows table with caption + scoped headers + disambiguated download links
    const goodText = collectText(tfCards[0]);
    assert.ok(goodText.includes('bclxl_4qnq_bh3_pocket_steering'));
    assert.ok(goodText.includes('Receipt hashes match files'));
    assert.ok(goodText.includes('1.742'));
    const captions = collectTags(tfCards[0], 'caption');
    assert.equal(captions.length, 1);
    const headers = collectTags(tfCards[0], 'th');
    assert.ok(headers.some((h) => h.scope === 'col'));
    assert.ok(headers.some((h) => h.scope === 'row'));
    const links = collectTags(tfCards[0], 'a');
    assert.equal(links.length, 3);
    assert.equal(links[0].getAttribute('aria-label'), 'b0_sample_0.cif (2026-12-31-bclxl-smoke)');

    // Tampered bundle renders Needs review and exposes zero artifact links
    const badText = collectText(tfCards[1]);
    assert.ok(badText.includes('Needs review'));
    assert.ok(badText.includes('SHA-256 mismatch'));
    assert.equal(collectTags(tfCards[1], 'a').length, 0);

    // Filtering by area narrows TalkFold runs to verified matching area
    nodes['#models-area'].value = 'senescence';
    context.renderFoundationModels();
    assert.equal(nodes['#talkfold-runs-records'].children.length, 1);
    assert.ok(collectText(nodes['#talkfold-runs-records']).includes('bclxl_4qnq_bh3_pocket_steering'));

    nodes['#models-area'].value = 'dental';
    context.renderFoundationModels();
    assert.ok(collectText(nodes['#talkfold-runs-records']).includes('No verified TalkFold bundles match'));
  });

  it('surfaces /api/talkfold/runs failure via notice without disrupting the foundation-model catalog', async () => {
    const catalog = sampleCatalog();
    const adapters = sampleAdapters();
    const { context, nodes, notices } = buildModelsContext(async (url) => {
      if (url === '/api/foundation-models') return catalog;
      if (url === '/api/virtual-cell-adapters') return adapters;
      if (url === '/api/talkfold/runs') throw new Error('TalkFold endpoint unavailable');
      throw new Error(`Unexpected URL: ${url}`);
    });

    await context.refreshFoundationModels();
    assert.equal(notices.length, 1);
    assert.equal(notices[0].error, true);
    assert.match(notices[0].msg, /TalkFold endpoint unavailable/);
    assert.equal(nodes['#models-records'].children.length, 3);
    assert.ok(collectText(nodes['#talkfold-runs-records']).includes('TalkFold endpoint unavailable'));
  });
});

describe('Public Desk filter UI (tools/public_desk/app.js)', () => {
  function runPublicDesk(initialUrl) {
    const cards = [
      Object.assign(makeNode('article', 'Senolytic carnosine glycation assay'), {
        id: 'card-glycation',
        dataset: { topic: 'Glycation', kind: 'illustrative_model' },
      }),
      Object.assign(makeNode('article', 'Kidney tubuloid cyst imaging'), {
        id: 'card-tissues',
        dataset: { topic: 'Tissues', kind: 'measured_study' },
      }),
    ];
    const makeSelect = (values) => {
      const select = makeNode('select');
      select.options = values.map((v) => ({ value: v }));
      Object.defineProperty(select, 'selectedIndex', {
        get() {
          return this.options.findIndex((o) => o.value === this.value);
        },
      });
      return select;
    };
    const topic = makeSelect(['', 'Glycation', 'Tissues']);
    const kind = makeSelect(['', 'illustrative_model', 'measured_study']);
    const query = makeNode('input');
    const count = makeNode('span');
    const empty = makeNode('p');
    const clear = makeNode('button');
    const filters = Object.assign(makeNode('div'), { hidden: true });
    const windowListeners = {};
    const replacedUrls = [];

    const parsedInitial = new URL(initialUrl);
    const location = {
      href: parsedInitial.href,
      search: parsedInitial.search,
      hash: parsedInitial.hash,
    };

    const selectorMap = {
      '#topic': topic,
      '#kind': kind,
      '#query': query,
      '#result-count': count,
      '#no-results': empty,
      '#clear': clear,
      '#filters': filters,
    };

    const context = {
      URL,
      URLSearchParams,
      location,
      history: {
        replaceState(_state, _title, url) {
          const next = new URL(String(url));
          location.href = next.href;
          location.search = next.search;
          location.hash = next.hash;
          replacedUrls.push(next.href);
        },
      },
      document: {
        querySelector: (sel) => selectorMap[sel] || null,
        querySelectorAll: (sel) => (sel === '.research-card' ? cards : []),
      },
      window: {
        addEventListener(type, fn) {
          (windowListeners[type] ||= []).push(fn);
        },
        trigger(type, event = {}) {
          for (const fn of windowListeners[type] || []) fn(event);
        },
      },
    };
    vm.createContext(context);
    vm.runInContext(publicAppSource, context);
    return { context, cards, topic, kind, query, count, empty, clear, filters, location, replacedUrls };
  }

  it('restores valid URL filters, resets unknown select options, and updates counts', () => {
    const env = runPublicDesk('https://example.org/desk/?topic=Glycation&kind=unknown&q=carnosine');
    assert.equal(env.filters.hidden, false);
    assert.equal(env.topic.value, 'Glycation');
    assert.equal(env.kind.value, '');
    assert.equal(env.query.value, 'carnosine');
    assert.equal(env.cards[0].hidden, false);
    assert.equal(env.cards[1].hidden, true);
    assert.equal(env.count.textContent, '1 of 2 entries');
    assert.equal(env.empty.hidden, true);
  });

  it('filters entries, updates URL on input, clears via #clear, and reveals hidden hash targets', () => {
    const env = runPublicDesk('https://example.org/desk/');
    assert.equal(env.count.textContent, '2 of 2 entries');

    env.query.value = 'tubuloid';
    env.query.trigger('input');
    assert.equal(env.cards[0].hidden, true);
    assert.equal(env.cards[1].hidden, false);
    assert.equal(env.count.textContent, '1 of 2 entries');
    assert.match(env.location.search, /q=tubuloid/);

    // Non-matching query reveals #no-results
    env.query.value = 'nonexistent';
    env.query.trigger('input');
    assert.equal(env.count.textContent, '0 of 2 entries');
    assert.equal(env.empty.hidden, false);

    // Clear resets all filters and focuses #query
    env.clear.trigger('click');
    assert.equal(env.query.value, '');
    assert.equal(env.count.textContent, '2 of 2 entries');
    assert.equal(env.empty.hidden, true);
    assert.equal(env.query.focused, true);

    // Filter out card-glycation, then trigger hashchange to reveal it
    env.topic.value = 'Tissues';
    env.topic.trigger('input');
    assert.equal(env.cards[0].hidden, true);
    env.location.hash = '#card-glycation';
    env.context.window.trigger('hashchange');
    assert.equal(env.topic.value, '');
    assert.equal(env.cards[0].hidden, false);
    assert.deepEqual({ ...env.cards[0].scrolledIntoView }, { block: 'start' });
  });
  it('excludes repeated boilerplate from search when data-search is populated on cards', () => {
    const cards = [
      Object.assign(makeNode('article', 'Senolytic carnosine glycation assay Byte verification: 1 of 1 artifact digests match at export'), {
        id: 'card-glycation',
        dataset: { topic: 'Glycation', kind: 'illustrative_model', search: 'Glycation Senolytic carnosine glycation assay' },
      }),
      Object.assign(makeNode('article', 'Kidney tubuloid cyst imaging Byte verification: 1 of 1 artifact digests match at export'), {
        id: 'card-tissues',
        dataset: { topic: 'Tissues', kind: 'measured_study', search: 'Tissues Kidney tubuloid cyst imaging' },
      }),
    ];
    const makeSelect = (values) => {
      const select = makeNode('select');
      select.options = values.map((v) => ({ value: v }));
      Object.defineProperty(select, 'selectedIndex', {
        get() { return this.options.findIndex((o) => o.value === this.value); },
      });
      return select;
    };
    const topic = makeSelect(['', 'Glycation', 'Tissues']);
    const kind = makeSelect(['', 'illustrative_model', 'measured_study']);
    const query = makeNode('input');
    const count = makeNode('span');
    const empty = makeNode('p');
    const clear = makeNode('button');
    const filters = Object.assign(makeNode('div'), { hidden: true });
    const parsedInitial = new URL('https://example.org/desk/');
    const location = { href: parsedInitial.href, search: parsedInitial.search, hash: parsedInitial.hash };
    const selectorMap = { '#topic': topic, '#kind': kind, '#query': query, '#result-count': count, '#no-results': empty, '#clear': clear, '#filters': filters };
    const context = {
      URL, URLSearchParams, location,
      history: { replaceState() {} },
      document: {
        querySelector: (sel) => selectorMap[sel] || null,
        querySelectorAll: (sel) => (sel === '.research-card' ? cards : []),
      },
      window: { addEventListener() {} },
    };
    vm.createContext(context);
    vm.runInContext(publicAppSource, context);

    query.value = 'verification';
    query.trigger('input');
    assert.equal(cards[0].hidden, true);
    assert.equal(cards[1].hidden, true);
    assert.equal(count.textContent, '0 of 2 entries');
    assert.equal(empty.hidden, false);

    query.value = 'tubuloid';
    query.trigger('input');
    assert.equal(cards[0].hidden, true);
    assert.equal(cards[1].hidden, false);
    assert.equal(count.textContent, '1 of 2 entries');
  });
});

describe('ResearchDesk HTML structure and accessibility contracts', () => {
  const html = fs.readFileSync(
    path.join(__dirname, '../tools/desk/index.html'),
    'utf8',
  );

  it('places bioprint-exchange inside <main> before <footer> with labeled file input and polite status region', () => {
    const mainStart = html.search(/<main\b/);
    const bioprintIdx = html.indexOf('<section id="bioprint-exchange"');
    const footerIdx = html.indexOf('<footer>');
    const mainEnd = html.indexOf('</main>');
    assert.ok(mainStart !== -1 && bioprintIdx > mainStart);
    assert.ok(footerIdx > bioprintIdx && mainEnd > footerIdx);
    assert.match(html, /<a class="skip" href="#main">/);
    assert.match(html, /<main id="main">/);
    assert.match(html, /<span class="brand-mark" aria-hidden="true">/);
    assert.match(html, /<option value="datasets">Datasets<\/option>/);
    assert.match(html, /id="provider-cap-hint"/);
    assert.match(html, /id="docking-disable-reason"/);
    assert.match(html, /<label>[^<]*<input[^>]*id="bioprint-file"/);
    assert.match(html, /<pre id="bioprint-status"[^>]*role="status"[^>]*aria-live="polite"/);
  });

  it('separates #models-provider-status from the #models-filter-status live counter and includes revision banner', () => {
    assert.match(html, /<div id="models-provider-status" class="status-strip"><\/div>/);
    assert.doesNotMatch(html, /id="models-provider-status"[^>]*role="status"/);
    assert.match(html, /<div id="models-filter-status"[^>]*role="status"[^>]*aria-live="polite"/);
    assert.match(html, /<div id="research-revision-banner"[^>]*hidden>[\s\S]*id="research-revision-cancel"/);
  });
});

