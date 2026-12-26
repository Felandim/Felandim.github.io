const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { runInNewContext } = require('node:vm');

const source = readFileSync(join(__dirname, '..', 'site.js'), 'utf8');

function load(hostname, alreadyLoaded = false) {
  const scripts = [];
  const document = {
    querySelectorAll: () => [],
    querySelector: (selector) => alreadyLoaded && selector === 'script[data-domain="felandim.github.io"]' ? {} : null,
    createElement: () => ({ dataset: {} }),
    head: { append: (script) => scripts.push(script) },
  };
  runInNewContext(source, { document, location: { hostname } });
  return scripts;
}

test('carrega uma vez nos domínios de produção e mantém o painel existente', () => {
  for (const hostname of ['brasileiraoemrodadas.com.br', 'www.brasileiraoemrodadas.com.br', 'felandim.github.io']) {
    const scripts = load(hostname);
    assert.equal(scripts.length, 1);
    assert.equal(scripts[0].src, 'https://plausible.io/js/script.js');
    assert.equal(scripts[0].dataset.domain, 'felandim.github.io');
    assert.equal(scripts[0].defer, true);
    assert.equal(load(hostname, true).length, 0);
  }
});

test('não conta acessos de desenvolvimento nem domínios desconhecidos', () => {
  for (const hostname of ['localhost', '127.0.0.1', '', 'preview.example', 'brasileiraoemrodadas.com.br.example']) {
    assert.equal(load(hostname).length, 0);
  }
});

// Exercise the actual shared script against the rendered fixture page's opt-out.
function cardLinks(pathname, page) {
  const navTag = page.match(/<nav\b[^>]*aria-label="Navegação principal"[^>]*>/u)[0];
  const links = [];
  const nav = {
    hasAttribute: (attribute) => navTag.includes(' ' + attribute),
    querySelector: (selector) => selector === '[data-create-card-link]' &&
      links.some((link) => Object.hasOwn(link.dataset, 'createCardLink')) ? {} : null,
    append: (link) => links.push(link),
  };
  const document = {
    querySelectorAll: (selector) => selector === '.br-nav nav' ? [nav] : [],
    querySelector: () => null,
    createElement: () => ({ dataset: {} }),
    head: { append() {} },
  };
  runInNewContext(source, { document, location: { hostname: 'localhost', pathname } });
  return links;
}

test('não injeta card em calendário estático da Copa do Brasil de 2027', () => {
  const page = readFileSync(join(__dirname, '..', 'copa-do-brasil-2027', 'index.html'), 'utf8');
  assert.equal(cardLinks('/copa-do-brasil-2027/', page).length, 0);
  assert.equal(cardLinks('/copa-do-brasil-2027/index.html', page).length, 0);
});

test('mantém a criação de card na home e nas páginas do Brasileirão', () => {
  const home = readFileSync(join(__dirname, '..', 'index.html'), 'utf8');
  const homeLinks = cardLinks('/', home);
  assert.equal(homeLinks.length, 1);
  assert.equal(homeLinks[0].href, 'gerador-card-futebol.html?campeonato=serie-a');
  const team = readFileSync(join(__dirname, '..', 'brasileirao', 'times', 'palmeiras.html'), 'utf8');
  const teamLinks = cardLinks('/brasileirao/times/palmeiras.html', team);
  assert.equal(teamLinks.length, 1);
  assert.equal(teamLinks[0].href, '../../gerador-card-futebol.html?campeonato=serie-a');
});
