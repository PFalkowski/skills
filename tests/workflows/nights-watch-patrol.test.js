const fs = require('fs')
const path = require('path')

const doc = fs.readFileSync(path.join(__dirname, '../../nights-watch', 'WATCH.md'), 'utf8')
const script = [...doc.matchAll(/```js\n([\s\S]*?)```/g)].map(m => m[1]).find(s => s.includes('export const meta')) ?? ''
const callSites = (script.match(/\bawait agent\(/g) || []).length
const options = script.match(/\{ label: `[\s\S]*?schema:/g) || []

let pass = 0, fail = 0
const t = (n, ok) => { if (ok) { pass++; console.log('  ok  ' + n) } else { fail++; console.log('FAIL  ' + n) } }

console.log('the patrol script names a model and an effort on every dispatch (#350):')
t(`every agent() call has its options read (${callSites} calls, ${options.length} read)`, callSites > 0 && callSites === options.length)
for (const o of options) t(`${o.match(/label: `([a-z]+)/)[1]} names its model and effort`, /\bmodel: /.test(o) && /\beffort: /.test(o))
t('the reviewer runs at high effort', options.some(o => o.includes('label: `grill:') && o.includes("effort: 'high'")))

console.log(`\n${pass} passed, ${fail} failed`)
process.exit(fail ? 1 : 0)
