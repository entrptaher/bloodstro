'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { tokenize, scopesOf } = require('./tokenize');

const has = (scopes, s) => assert.ok(scopes.some((x) => x === s || x.startsWith(s + '.')), `expected ${s} in ${scopes.join(' > ')}`);
const hasnt = (scopes, s) => assert.ok(!scopes.some((x) => x.startsWith(s)), `unexpected ${s} in ${scopes.join(' > ')}`);

const FM = '---\nimport Layout from "../layouts/Base.bstro"\nstruct Props { title: str }\nlet { title } = props\n---\n';

test('frontmatter fences and embedded Blood', async () => {
  const toks = await tokenize(FM + '<p/>');
  assert.ok(toks[0].scopes.includes('punctuation.definition.frontmatter.begin.bloodstro'));
  has(await scopesOf(FM, 'import'), 'keyword.control.import.bloodstro');
  has(await scopesOf(FM, 'import'), 'meta.embedded.block.blood');
  has(await scopesOf(FM, 'struct'), 'storage.type.blood');
  has(await scopesOf(FM, 'str'), 'support.type.primitive.blood');
  has(await scopesOf(FM, '"'), 'string.quoted.double.blood');
  const end = toks.filter((t) => t.scopes.includes('punctuation.definition.frontmatter.end.bloodstro'));
  assert.equal(end.length, 1);
  assert.equal(end[0].line, 4);
});

test('no frontmatter when the first line is not a fence', async () => {
  const s = await scopesOf('<p>a</p>\n---\nx', 'p');
  hasnt(s, 'meta.frontmatter');
});

test('`---` inside an expression line is not a closing fence', async () => {
  const toks = await tokenize('---\nlet a = "---"\n---\n<b/>');
  assert.equal(toks.filter((t) => t.scopes.includes('punctuation.definition.frontmatter.end.bloodstro')).length, 1);
});

test('html elements, void and attribute forms', async () => {
  has(await scopesOf('<div id="a" hidden data-n=3 title=\'q\'>x</div>', 'div'), 'entity.name.tag.html');
  has(await scopesOf('<div id="a" hidden data-n=3>x</div>', 'id'), 'entity.other.attribute-name.html');
  has(await scopesOf('<div id="a" hidden data-n=3>x</div>', 'hidden'), 'entity.other.attribute-name.html');
  has(await scopesOf('<div id="a" hidden data-n=3>x</div>', 'data-n'), 'entity.other.attribute-name.html');
  has(await scopesOf('<div data-n=3>x</div>', '3'), 'string.unquoted.html');
  has(await scopesOf('<div title=\'q\'>', 'q'), 'string.quoted.single.html');
  has(await scopesOf('<div id="a">', 'a'), 'string.quoted.double.html');
  has(await scopesOf('<br />', '/>'), 'punctuation.definition.tag.end.html');
});

test('comments, doctype, entities', async () => {
  has(await scopesOf('<!-- hi {x} -->', ' hi {x} '), 'comment.block.html.bloodstro');
  has(await scopesOf('<!doctype html>', 'doctype'), 'entity.name.tag.doctype.html');
  has(await scopesOf('<p>a &amp; b</p>', '&amp;'), 'constant.character.entity.html.bloodstro');
  has(await scopesOf('<p>&#169; &#xA9;</p>', '&#xA9;'), 'constant.character.entity.html.bloodstro');
});

test('component tags are distinguished from html tags', async () => {
  has(await scopesOf('<Layout title="x"></Layout>', 'Layout'), 'entity.name.type.component.bloodstro');
  has(await scopesOf('<Layout title="x"></Layout>', 'Layout', 1), 'entity.name.type.component.bloodstro');
  has(await scopesOf('<Ui.Button />', 'Ui.Button'), 'entity.name.type.component.bloodstro');
  has(await scopesOf('<Fragment set:html={x} />', 'Fragment'), 'entity.name.tag.fragment.bloodstro');
  has(await scopesOf('<slot name="x" />', 'slot'), 'entity.name.tag.slot.bloodstro');
  hasnt(await scopesOf('<section></section>', 'section'), 'entity.name.type.component');
});

test('{expr} in text and attributes embeds Blood', async () => {
  const s = await scopesOf('<h1>{title}</h1>', 'title');
  has(s, 'meta.embedded.expression.blood');
  const b = await tokenize('<h1>{title}</h1>');
  assert.ok(b.some((t) => t.text === '{' && t.scopes.includes('punctuation.section.embedded.begin.bloodstro')));
  assert.ok(b.some((t) => t.text === '}' && t.scopes.includes('punctuation.section.embedded.end.bloodstro')));
  has(await scopesOf('<Card href={url} />', 'url'), 'meta.embedded.expression.blood');
  has(await scopesOf('<p>{n + 1}</p>', '1'), 'constant.numeric');
  has(await scopesOf('<p>{f("}")}</p>', '"'), 'string.quoted.double.blood');
});

test('markup inside expressions, nested braces and closures', async () => {
  const src = '<ul>{items.map { i => <li class="x">{i}</li> }}</ul><p>after</p>';
  has(await scopesOf(src, 'li'), 'entity.name.tag.html');
  has(await scopesOf(src, 'class'), 'entity.other.attribute-name.html');
  has(await scopesOf(src, 'i'), 'meta.embedded.expression.blood');
  // the outer braces close correctly: `after` is plain text again
  hasnt(await scopesOf(src, 'after'), 'meta.embedded.expression');
  const c = '{cond && <p>shown</p>}<i>t</i>';
  has(await scopesOf(c, 'p'), 'entity.name.tag.html');
  hasnt(await scopesOf(c, 't'), 'meta.embedded.expression');
});

test('client:* directives', async () => {
  for (const d of ['load', 'idle', 'visible', 'media', 'only']) {
    const src = `<Counter client:${d} start={0} />`;
    has(await scopesOf(src, 'client'), 'keyword.control.directive.client.bloodstro');
    has(await scopesOf(src, d), 'entity.other.attribute-name.directive.client.bloodstro');
    has(await scopesOf(src, 'start'), 'entity.other.attribute-name.html');
  }
  has(await scopesOf('<Ui client:media="(max-width: 600px)" />', '(max-width: 600px)'), 'string.quoted.double.html');
});

test('set:html, set:text, class:list, define:vars', async () => {
  has(await scopesOf('<Fragment set:html={x} />', 'set'), 'keyword.control.directive.set.bloodstro');
  has(await scopesOf('<Fragment set:html={x} />', 'html'), 'entity.other.attribute-name.directive.set.bloodstro');
  has(await scopesOf('<p set:text={x} />', 'text'), 'entity.other.attribute-name.directive.set.bloodstro');
  has(await scopesOf('<p class:list={["a", {b: f}]} />', 'class'), 'keyword.control.directive.class.bloodstro');
  has(await scopesOf('<p class:list={["a", {b: f}]} />', 'list'), 'entity.other.attribute-name.directive.class.bloodstro');
  has(await scopesOf('<p class:list={["a", {b: f}]} />', '"'), 'string.quoted.double.blood');
  has(await scopesOf('<p class:list={["a", {b: f}]} />', 'b: f'), 'meta.embedded.expression.blood');
  has(await scopesOf('<style define:vars={{ c: c }}>a{}</style>', 'define'), 'keyword.control.directive.define.bloodstro');
  has(await scopesOf('<style define:vars={{ c: c }}>a{}</style>', 'vars'), 'entity.other.attribute-name.directive.define.bloodstro');
});

test('is:* directives', async () => {
  for (const d of ['global', 'inline', 'raw']) {
    const tag = d === 'inline' ? 'script' : 'style';
    const src = `<${tag} is:${d}></${tag}>`;
    has(await scopesOf(src, 'is'), 'keyword.control.directive.is.bloodstro');
    has(await scopesOf(src, d), 'entity.other.attribute-name.directive.is.bloodstro');
  }
});

test('<style> embeds CSS, braces inside are not expressions', async () => {
  const src = '<style>h1 { color: red }</style><p>{x}</p>';
  has(await scopesOf(src, 'color'), 'support.type.property-name.css');
  has(await scopesOf(src, 'color'), 'source.css');
  hasnt(await scopesOf(src, 'color'), 'meta.embedded.expression');
  has(await scopesOf(src, 'x'), 'meta.embedded.expression.blood');
});

test('<script> embeds JavaScript, braces inside are not expressions', async () => {
  const src = '<script>const a = {b: 1}; console.log("hi")</script>';
  has(await scopesOf(src, 'const'), 'source.js');
  has(await scopesOf(src, 'const'), 'storage.type');
  hasnt(await scopesOf(src, 'const'), 'meta.embedded.expression');
  has(await scopesOf(src, 'hi'), 'string.quoted.double.js');
});

test('multi-line style and script blocks', async () => {
  const src = '<style>\n  a { color: red }\n</style>\n<script>\n  let x = 1\n</script>\n<p>done</p>';
  has(await scopesOf(src, 'color'), 'source.css');
  has(await scopesOf(src, 'let'), 'source.js');
  hasnt(await scopesOf(src, 'p', 0), 'source.js');
  hasnt(await scopesOf(src, 'done'), 'source.css');
});

test('fragment shorthand <></>', async () => {
  const toks = await tokenize('<></><p/>');
  assert.ok(toks.some((t) => t.text === '<' && t.scopes.includes('punctuation.definition.tag.begin.html')));
});

test('every shipped sample file tokenizes with no unbalanced frontmatter', async () => {
  const fs = require('fs');
  const path = require('path');
  const dirs = [path.join(__dirname, '../../../../bloodstro-demo/src'), path.join(__dirname, '../../../cli/fixtures/site/src')];
  let n = 0;
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
  for (const d of dirs) for (const f of walk(d).filter((p) => p.endsWith('.bstro'))) {
    const src = fs.readFileSync(f, 'utf8');
    const toks = await tokenize(src);
    if (src.startsWith('---')) {
      const ends = toks.filter((t) => t.scopes.includes('punctuation.definition.frontmatter.end.bloodstro'));
      assert.equal(ends.length, 1, f);
    }
    // after frontmatter we must be back at top level: last token not inside an expression/tag
    const last = toks.filter((t) => t.text.trim()).pop();
    assert.ok(!last.scopes.includes('meta.embedded.expression.blood'), `${f}: unterminated expression scope at EOF`);
    n++;
  }
  assert.ok(n >= 10, `only ${n} files`);
});
