// Regenerate bloodstro/conformance/areas/goldens/markdoc.json with @markdoc/markdoc (npm i @markdoc/markdoc).
import Markdoc from '@markdoc/markdoc';
import fs from 'fs';
const cfg = { tags: { callout: { render: 'aside', attributes: { type: { type: String, default: 'note' }, title: { type: String } } }, box: { render: 'div', attributes: { id: { type: String } } }, em2: { render: 'em', inline: true } },
  variables: { name: 'World', flag: 'true', n: '3', empty: '' }, partials: { 'p.mdoc': Markdoc.parse('Partial **body** {% $name %}') } };
const docs = [
  "# Hello {% $name %}\n\nText with *em* and {% em2 %}inline{% /em2 %} tag.\n\n{% callout type=\"warning\" title=\"Careful\" %}\nBody **bold**\n\n- a\n- b\n{% /callout %}\n",
  "{% if $flag %}\nShown\n{% else /%}\nHidden\n{% /if %}\n",
  "# Title {% #the-id .big %}\n\nPara {% .x %}\n",
  "{% callout %}\nInner\n{% /callout %}\n\n---\n\n> quote\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n```js\nlet a = 1\n```\n",
  "```\nplain {% $name %}\n```\n\n`code {% $name %}` and & \"q\"\n\nline\\\nbreak\n",
  "1. one\n2. two\n\n![alt](/i.png \"t\") [l](/u \"ti\")\n",
  "{% partial file=\"p.mdoc\" /%}\n",
  "{% box id=\"x\" %}\n{% callout %}\nnested\n{% /callout %}\n{% /box %}\n\n## H2\n\nline1\nline2\n",
  "{% if $empty %}\nno\n{% else /%}\nyes\n{% /if %}\n\n{% if $flag %}A {% $n %}{% /if %}\n",
  "Some {% em2 %}one{% /em2 %} and {% em2 %}two{% /em2 %}.\n\n### Deep {% .k %}\n",
  "{% if equals($n, \"3\") %}\nthree\n{% /if %}\n\n{% if and($flag, not(equals($name, \"X\"))) %}\nboth\n{% /if %}\n\n{% if or(false, $flag) %}\nany\n{% /if %}\n",
  "Hi {% default($missing, \"anon\") %} and {% default($name, \"anon\") %}.\n",
  "{% table %}\n* Head A\n* Head B\n---\n* a1\n* b1\n---\n* a2\n* **b2**\n{% /table %}\n",
];
const out = docs.map((d) => ({ src: d, html: Markdoc.renderers.html(Markdoc.transform(Markdoc.parse(d), cfg)) }));
fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1) + '\n');
