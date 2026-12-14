'use strict';

importScripts('tesseract.min.js');

const languages = new Set(['eng', 'tur', 'deu', 'fra', 'spa', 'por', 'ita', 'ara', 'rus', 'hin']);

self.onmessage = async ({ data: { file, value } }) => {
  let worker;
  try {
    const codes = value.split('+');
    if (codes.length > 2 || !codes.every(code => languages.has(code))) throw Error();
    const packages = codes.map(code => {
      importScripts('ocr-model-' + code + '.js');
      const data = Uint8Array.fromBase64(globalThis.NovaOcrModel);
      delete globalThis.NovaOcrModel;
      return { code, data };
    });
    const localUrl = filename => new URL(filename, self.location.href).href;
    worker = await new Promise((resolve, reject) => {
      Tesseract.createWorker(packages, 1, {
        workerPath: localUrl('ocr-engine-worker.js'),
        corePath: localUrl('tesseract-core.js'),
        workerBlobURL: false,
        cacheMethod: 'none',
        errorHandler: reject,
      }).then(resolve, reject);
    });
    const { data: { text } } = await worker.recognize(new Uint8Array(await file.arrayBuffer()));
    if (!text.trim()) throw 'No text could be recognized.';
    self.postMessage({ result: new Blob([text], { type: 'text/plain;charset=utf-8' }) });
  } catch (error) {
    self.postMessage({ error: typeof error === 'string' && error === 'No text could be recognized.' ?
      error : 'Could not recognize text in this image.' });
  } finally {
    await worker?.terminate();
  }
};
