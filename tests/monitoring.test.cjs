const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync('site.js', 'utf8');

function simulate({ host = 'brasileiraoemrodadas.com.br', path = '/', dnt = '0', configured = true } = {}) {
  const inputs = [], scripts = [], events = [], storage = new Map();
  const handlers = {};
  const footer = { append() {} };
  const document = {
    querySelectorAll: () => [],
    querySelector: selector => selector === '.br-footer .br-shell' ? footer : null,
    addEventListener: (type, fn) => { handlers[type] = fn; },
    createElement(tag) {
      const el = { dataset: {}, append() {}, addEventListener(type, fn) { this[type] = fn; } };
      if (tag === 'input') inputs.push(el);
      return el;
    },
    head: { append: el => scripts.push(el) },
  };
  const window = { addEventListener() {}, Sentry: { init(opts) { handlers.send = opts.beforeSend; } } };
  const code = configured ? source
    .replace(/const posthogKey = '.*?';/, "const posthogKey = 'test';")
    .replace(/const sentryDsn = '.*?';/, "const sentryDsn = 'test';") : source.replace(/const (posthogKey|sentryDsn) = '.*?';/g, "const $1 = '';");
  const location = new URL('https://' + host + path + '?token=private#private');
  vm.runInNewContext(code, {
    URL, window, document, location, navigator: { doNotTrack: dnt },
    crypto: require('node:crypto'),
    localStorage: { getItem: k => storage.get(k), setItem: (k,v) => storage.set(k,v), removeItem: k => storage.delete(k) },
    fetch: async (url, options) => events.push(JSON.parse(options.body)),
  });
  const toggle = (i, value) => { inputs[i].checked = value; inputs[i].change(); };
  const click = href => handlers.click({target: {closest: () => ({href})}});
  return { handlers, toggle, click, inputs, scripts, events, storage };
}

test('o site preserva o Plausible e não carrega os novos serviços antes do aceite', () => {
  for (const options of [{}, {host:'localhost'}, {path:'/projetos.html'}, {dnt:'1'}]) {
    const { inputs, scripts, events } = simulate(options);
    assert.equal(inputs.length, options.host || options.path || options.dnt ? 0 : 2);
    assert.equal(events.length, 0);
    assert.equal(scripts.length, options.host ? 0 : 1);
    if (!options.host) assert.match(scripts[0].src, /^https:\/\/plausible\.io\//);
  }
});

test('sem chaves, não há novos controles', () => {
  assert.equal(simulate({ configured: false }).inputs.length, 0);
});

test('o PostHog recebe apenas caminhos internos e respeita a revogação', () => {
  const { toggle, click, events, scripts, storage } = simulate();
  toggle(0,true);
  click('https://externo.example/');
  click('/about.html');
  click('/brasileirao/rodadas/rodada-36.html?private#private');
  assert.deepEqual(events.map(e => e.event), ['$pageview', 'navegacao_brasileirao']);
  assert.equal(events[1].properties.destino, '/brasileirao/rodadas/rodada-36.html');
  assert.equal(events[0].distinct_id, events[1].distinct_id);
  assert.doesNotMatch(JSON.stringify(events), /private/);
  assert.equal(scripts.length, 1);
  toggle(0,false);
  click('/');
  assert.equal(events.length, 2);
  assert.equal(storage.size, 0);
  toggle(0,true);
  click('/');
  assert.equal(events.length, 3);
  assert.notEqual(events[2].distinct_id, events[0].distinct_id);
});

test('o Sentry ignora scripts externos, dados pessoais e eventos após revogação', () => {
  const { toggle, scripts, handlers, events } = simulate({ path: '/brasileirao/times/remo.html' });
  toggle(1,true);
  scripts.at(-1).onload();
  const frames = [{ filename: 'https://example.org/third.js' }];
  const error = { user: 'private', request: 'private', exception: { values: [
    { type:'TypeError', value:'private', stacktrace:{frames} },
  ] } };
  assert.equal(handlers.send(error), null);
  frames.push({filename:'https://brasileiraoemrodadas.com.br/site.js?private', lineno:12});
  const result = handlers.send(error);
  assert.equal(result.exception.values[0].stacktrace.frames[0].lineno, 12);
  assert.doesNotMatch(JSON.stringify(result), /private|third/);
  toggle(1,false);
  assert.equal(handlers.send(error), null);
  assert.equal(events.length, 0);
});
