Golden: Astro 7.5.3 build of src/pages/m.md with
  markdown.shikiConfig.transformers = [transformerNotationDiff(), transformerNotationHighlight(), transformerMetaHighlight()]
from @shikijs/transformers (same version as astro-compare's shiki; not installed in astro-compare). Source:
```js {1,3}
const a = 1 // [!code ++]
const b = 2 // [!code --]
const c = 3
const d = 4 // [!code highlight]
```
