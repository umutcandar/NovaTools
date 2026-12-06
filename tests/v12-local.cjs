const {test}=require('node:test');const assert=require('node:assert/strict');const {calculate,textOps}=require('../v12-local.js');const f=require('./v12-fixtures.json');
for(const c of f.calculators)test(c.id,()=>assert.ok(Math.abs(calculate(c.id,c.input)-c.expected)<1e-9));
for(const c of f.texts)test(c.id,()=>{const v=textOps[c.id](c.input);if(c.expected===null)assert.match(v,/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/);else assert.equal(v,c.expected);});
for(const [id,v] of [['density',[1,0]],['discount',[10,101]],['percent-change',[0,1]],['ratio',[0,1,1]],['unit-price',[2,-1]],['energy-kwh',[1,NaN]],['median',[1,2]],['speed',[-1,2]]])test('reject '+id,()=>assert.throws(()=>calculate(id,v)));
test('regex round trip',()=>assert.ok(new RegExp('^'+textOps['regex-escape']('a[b]+(c)?\\$')+'$').test('a[b]+(c)?\\$')));
test('HTML decoding never evaluates markup',()=>assert.equal(textOps['html-unescape']('&lt;script&gt;'),' <script>'.trim()));
