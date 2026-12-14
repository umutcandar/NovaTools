const fileLimit = 25 * 1024 * 1024;
const outputLimit = 50 * 1024 * 1024;
const workerScripts = {
  password: 'pdf-password-worker.js',
  heic: 'heic-worker.js',
  ocr: 'ocr-worker.js',
  media: 'media-worker.js',
};

export async function convertFile(engine, action, file, value) {
  if (!file.size || file.size > fileLimit) throw 'Choose one file up to 25 MiB.';
  if (engine === 'password') {
    if (await file.slice(0, 5).text() !== '%PDF-') throw 'PDF conversion failed.';
    const length = new TextEncoder().encode(value).length;
    if (/\p{Cc}/u.test(value) || !length || (action === 'pdf-encrypt' ? length < 8 || length > 40 : length > 127)) {
      throw action === 'pdf-encrypt' ? 'Use a password of 8–40 UTF-8 bytes.' : 'Enter the known PDF password.';
    }
  }
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL(workerScripts[engine], import.meta.url), {
      type: engine === 'media' ? 'module' : 'classic',
    });
    const timer = setTimeout(() => finish(reject, 'Conversion timed out.'), 120_000);
    function finish(settle, result) {
      clearTimeout(timer);
      worker.terminate();
      settle(result);
    }
    worker.onmessage = ({ data: { result, error } }) => {
      if (result instanceof Blob && result.size && result.size <= outputLimit) finish(resolve, result);
      else finish(reject, error || 'Conversion failed');
    };
    worker.onerror = () => finish(reject, 'Conversion failed');
    try {
      worker.postMessage({ action, file, value });
    } catch {
      finish(reject, 'Conversion failed');
    }
  });
}

const batchFormats = new Set(['mp3', 'wav', 'flac', 'ogg', 'mp4', 'webm']);

export async function convertBatch(files, format, onProgress) {
  if (!batchFormats.has(format) || files.length < 1 || files.length > 10) throw 'Choose 1–10 media files.';
  if (files.reduce((sum, file) => sum + file.size, 0) > fileLimit) throw 'The batch exceeds 25 MiB.';
  const outputs = [];
  let size = 0;
  for (const [index, file] of files.entries()) {
    onProgress(index + 1, files.length);
    const blob = await convertFile('media', 'convert-' + format, file);
    size += blob.size;
    if (size > fileLimit) throw 'The batch exceeds 25 MiB.';
    const stem = file.name.replace(/\.[^.]+$/, '').replace(/[\\/:\x00-\x1f\x7f]/g, '_').slice(0, 120);
    outputs.push(new File([blob], `${index + 1}-${stem || 'media'}.${format}`));
  }
  return NovaFiles.zip(outputs);
}
