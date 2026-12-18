import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const sandbox = { console, Promise };
sandbox.window = {};
vm.createContext(sandbox);
vm.runInContext(readFileSync(new URL('../guide-reader.js', import.meta.url), 'utf8'), sandbox);
const GR = sandbox.window.GuideReader;

test('mermaid fences become diagram figures, not a GitHub placeholder', () => {
  const html = GR.render('```mermaid\nflowchart LR\nA["x<br/>y"]\n```\n');
  assert.match(html, /<figure class="gr-mermaid"/);
  assert.match(html, /<pre class="mermaid"[^>]*>flowchart LR\nA\[&quot;x&lt;br\/&gt;y&quot;\]<\/pre>/);
  assert.doesNotMatch(html, /view on/);
});

test('other fenced code stays a code block', () => {
  const html = GR.render('```spl\nindex=main\n```\n');
  assert.match(html, /<span class="gr-lang-label">spl<\/span>/);
  assert.doesNotMatch(html, /gr-mermaid/);
});

test('use-case autolinks skip mermaid source', () => {
  const html = GR.autoLinkUCs(GR.render('See UC-1.2.3.\n\n```mermaid\nflowchart LR\nA[UC-9.9.9]\n```\n'));
  assert.match(html, /href="index.html#uc-1\.2\.3"/);
  assert.match(html, /A\[UC-9\.9\.9\]/);
  assert.doesNotMatch(html, /uc-9\.9\.9/);
});
