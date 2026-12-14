'use strict';

(() => {
  const form = document.querySelector('#pdf-form');
  if (!form) return;
  const input = document.querySelector('#pdf-file');
  const drop = document.querySelector('#pdf-drop');
  const setting = document.querySelector('#pdf-setting');
  const selected = document.querySelector('#pdf-files');
  const run = document.querySelector('#pdf-run');
  const status = document.querySelector('#pdf-status');
  const download = document.querySelector('#pdf-download');
  const action = form.dataset.action;
  const engine = form.dataset.engine;
  const pdfInput = ['reader', 'pdf', 'password'].includes(engine);
  const minimum = action === 'merge' ? 2 : 1;
  const maximum = action === 'merge' ? 20 : engine === 'batch' ? 10 : 1;
  const names = {
    merge: 'merged.pdf', split: 'split.pdf', rotate: 'rotate.pdf',
    delete: 'delete.pdf', reverse: 'reverse.pdf', pdfcompress: 'rasterized.pdf',
    'pdf-number': 'pdf-number.pdf', 'pdf-metadata': 'pdf-metadata.pdf',
    'pdf-watermark': 'watermarked.pdf', 'pdf-images': 'pdf-images.zip',
    'pdf-excel': 'tables.xlsx', 'batch-convert': 'converted-media.zip',
    'pdf-word': 'converted.docx', pdftext: 'extracted.txt',
    'pdf-text-server': 'extracted-by-page.txt', pdfjpg: 'page.jpg', pdfpng: 'page.png',
    'pdf-encrypt': 'protected.pdf', 'pdf-unlock': 'unlocked.pdf',
    heic: 'converted.jpg', ocr: 'recognized.txt',
  };
  const t = key => globalThis.NovaLocale?.text(key) ?? key;
  let files = [];
  let busy = false;
  let resultUrl;

  function clearResult() {
    if (resultUrl) URL.revokeObjectURL(resultUrl);
    resultUrl = undefined;
    download.removeAttribute('href');
    download.hidden = true;
  }

  function choose(list) {
    if (busy) return;
    files = Array.from(list);
    clearResult();
    selected.textContent = files.map(file => file.name).join('\n');
    status.textContent = '';
    run.disabled = files.length < minimum || files.length > maximum;
    if (files.length && run.disabled) {
      status.textContent = t(action === 'merge' ? 'Choose 2–20 PDF files.' :
        engine === 'batch' ? 'Choose 1–10 media files.' : pdfInput ? 'Choose one PDF file.' : 'Choose one file.');
    }
  }

  async function watermark(text) {
    if (!text || text.length > 80) throw 'Enter watermark text.';
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d');
    const font = '600 80px system-ui, sans-serif';
    context.font = font;
    const { width, actualBoundingBoxLeft, actualBoundingBoxRight } = context.measureText(text);
    const left = Math.ceil(Math.max(0, actualBoundingBoxLeft));
    canvas.width = Math.ceil(Math.max(width, left + actualBoundingBoxRight)) + 16;
    canvas.height = 120;
    context.font = font;
    context.textAlign = 'left';
    context.textBaseline = 'middle';
    context.fillStyle = '#222';
    context.fillText(text, left + 8, 60);
    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
    if (!blob) throw 'PDF conversion failed.';
    return blob.arrayBuffer();
  }

  async function convert() {
    if (engine !== 'pdf' && engine !== 'reader') {
      const { convertFile, convertBatch } = await import('./browser-conversions.js');
      if (engine === 'batch') {
        return convertBatch(files, setting.value, (number, total) => {
          status.textContent = `${t('Processing')} ${number}/${total}`;
        });
      }
      return convertFile(engine, action, files[0], setting?.value);
    }
    const value = action === 'delete' ? setting.value : Number(setting?.value);
    if (engine === 'reader') {
      return import('./pdf-reader.js').then(({ exportPdf }) => exportPdf(files[0], action, value));
    }
    const mark = action === 'pdf-watermark' ? await watermark(setting.value.trim()) : undefined;
    return new Promise((resolve, reject) => {
      const worker = new Worker('pdf-worker.js');
      const timeout = setTimeout(() => finish(reject, 'PDF processing timed out.'), 60_000);
      function finish(settle, value) {
        clearTimeout(timeout);
        worker.terminate();
        settle(value);
      }
      worker.onmessage = ({ data }) => {
        if (data.bytes) finish(resolve, new Blob([data.bytes], { type: 'application/pdf' }));
        else finish(reject, data.error);
      };
      worker.onerror = () => finish(reject, 'PDF conversion failed.');
      try {
        worker.postMessage({ action, files, value: mark ?? value });
      } catch {
        finish(reject, 'PDF conversion failed.');
      }
    });
  }

  input.addEventListener('change', () => choose(input.files));
  drop.addEventListener('dragover', event => event.preventDefault());
  drop.addEventListener('drop', event => {
    event.preventDefault();
    choose(event.dataTransfer.files);
  });
  setting?.addEventListener('change', () => {
    clearResult();
    status.textContent = '';
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || run.disabled) return;
    clearResult();
    busy = input.disabled = run.disabled = true;
    if (setting) setting.disabled = true;
    status.textContent = t('Processing');
    try {
      const result = await convert();
      resultUrl = URL.createObjectURL(result);
      download.href = resultUrl;
      download.download = names[action] ?? `converted.${action.slice('convert-'.length)}`;
      download.hidden = false;
      status.textContent = t('Complete');
    } catch (error) {
      status.textContent = t(typeof error === 'string' ? error :
        pdfInput ? 'PDF conversion failed.' : 'Conversion failed');
    } finally {
      busy = input.disabled = run.disabled = false;
      if (setting) setting.disabled = false;
    }
  });
  addEventListener('pagehide', clearResult);
})();
