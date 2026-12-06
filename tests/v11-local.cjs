const test=require('node:test'),assert=require('node:assert/strict'),o=require('../v11-local.js');
const cases=[['line-count','a\n\nb','3'],['remove-duplicates','a\nb\na','a\nb'],['sort-lines','b\na','a\nb'],['remove-empty-lines','a\n \nb','a\nb'],['trim-lines',' a \n b ','a\nb'],['reverse-text','A👩‍💻B','B👩‍💻A'],['character-count','a👩‍💻e\u0301','3'],['slug-generator','İstanbul Türkçe ölçüm','istanbul-turkce-olcum'],['text-to-binary','A','01000001'],['binary-to-text','01000001','A'],['json-validate','{"a":2}','Valid JSON / Geçerli JSON'],['unicode-normalize','e\u0301','é'],['text-to-codepoints','A😀','U+0041 U+1F600'],['codepoints-to-text','U+0041 U+1F600','A😀']];
for(const [k,input,expected] of cases)test(k,()=>assert.equal(o[k](input),expected));
test('UTF-8 Turkish roundtrip',()=>assert.equal(o['binary-to-text'](o['text-to-binary']('Türkçe ölçüm 😀')),'Türkçe ölçüm 😀'));
test('invalid binary',()=>assert.throws(()=>o['binary-to-text']('111')));
test('invalid UTF-8',()=>assert.throws(()=>o['binary-to-text']('11111111')));
test('invalid JSON',()=>assert.throws(()=>o['json-validate']('{')));
test('invalid Unicode',()=>assert.throws(()=>o['codepoints-to-text']('U+D800')));
