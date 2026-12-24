import s from 'sanitize-html';
import fs from 'fs';
const docs = [
 '<p>Hi <script>alert(1)</script><b onclick="x()">bold</b></p>',
 '<img src="/a.png" alt="A" onerror="x"><img src="javascript:alert(1)">',
 '<a href="javascript:evil()">j</a> <a href="https://e.com" target="_blank" rel="x" class="c">ok</a> <a href="/rel">r</a>',
 '<style>p{}</style><div class="x" id="y">d<iframe src="x"></iframe><custom>kept text</custom></div>',
 '<table><tr><td>1</td></tr></table><textarea>gone</textarea><br/><hr>',
 '<p>a &amp; b &lt;c&gt; "q" \'s\'</p><pre><code class="language-js">x &lt; 1</code></pre>',
 '<A HREF="HTTPS://X.COM">Up</A><svg><circle/></svg><h2 id="t">T</h2>',
 '<a href="  JaVaScRiPt:x">sp</a><a href="data:text/html,1">d</a><a href="mailto:a@b">m</a><a href="//cdn">pr</a>',
];
const opts = { allowedTags: s.defaults.allowedTags.concat(['img']) };
fs.writeFileSync(process.argv[2], JSON.stringify(docs.map((d) => ({ src: d, html: s(d, opts) })), null, 1) + '\n');
