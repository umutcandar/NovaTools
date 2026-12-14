import { getDocument, GlobalWorkerOptions, ImageKind, OPS } from './pdfjs.js';

GlobalWorkerOptions.workerSrc = new URL('./pdfjs-worker.js', import.meta.url).href;
const maxInput = 25 * 1024 * 1024;
const maxOutput = 50 * 1024 * 1024;
const maxPages = 150;
const maxText = 1_000_000;
const docxType = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
const xmlHeader = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';

function responseText(items) {
  const lines = [];
  let line = '';
  let previousY;
  for (const item of items) {
    if (typeof item.str !== 'string') continue;
    const y = item.transform[5];
    if (line && Math.abs(y - previousY) > Math.max(2, item.height * 0.7)) {
      lines.push(line.trimEnd());
      line = '';
    }
    line += item.str;
    previousY = y;
    if (item.hasEOL) {
      lines.push(line.trimEnd());
      line = '';
    }
  }
  if (line) lines.push(line.trimEnd());
  return lines;
}

const xmlText = value => value.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]/g, '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');

async function wordDocument(pages) {
  const paragraph = line => `<w:p><w:r><w:t xml:space="preserve">${xmlText(line)}</w:t></w:r></w:p>`;
  const pageBreak = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>';
  const body = pages.map(lines => lines.map(paragraph).join('')).join(pageBreak);
  const parts = {
    '[Content_Types].xml': '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      + '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      + '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      + '</Types>',
    '_rels/.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
      + '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
      + '</Relationships>',
    'word/document.xml': '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
      + `<w:body>${body}</w:body></w:document>`,
  };
  const archive = await NovaFiles.zipParts(Object.entries(parts).map(([name, xml]) =>
    Object.assign(new Blob([xmlHeader, xml], { type: 'application/xml' }), { name })
  ));
  return new Blob([archive], { type: docxType });
}

async function exportText(pdf, action) {
  const pages = [];
  let size = 0;
  for (let number = 1; number <= pdf.numPages; number++) {
    const page = await pdf.getPage(number);
    const { items } = await page.getTextContent();
    const lines = responseText(items);
    size += lines.reduce((total, line) => total + line.length + 1, 0);
    if (size > maxText) throw 'Extracted text exceeds the limit.';
    pages.push(lines);
    page.cleanup();
  }
  if (!pages.some(lines => lines.some(line => line.trim()))) throw 'This PDF has no selectable text.';
  if (action === 'pdf-word') return wordDocument(pages);
  const separator = action === 'pdf-text-server' ? '\n\f\n' : '\n\n';
  return new Blob([pages.map(lines => lines.join('\n')).join(separator)], { type: 'text/plain;charset=utf-8' });
}

async function renderPage(page, scale, type, quality, pixelsLeft) {
  const viewport = page.getViewport({ scale });
  const width = Math.ceil(viewport.width);
  const height = Math.ceil(viewport.height);
  if (width < 1 || height < 1 || width > 8192 || height > 8192 ||
      width * height > Math.min(16_000_000, pixelsLeft)) {
    throw 'The PDF exceeds the image size limit.';
  }
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  try {
    await page.render({ canvas, viewport, background: '#fff' }).promise;
    const blob = await new Promise(resolve => canvas.toBlob(resolve, type, quality));
    if (!blob || blob.type !== type) throw Error();
    return { blob, width, height, viewport };
  } finally {
    canvas.width = canvas.height = 0;
    page.cleanup();
  }
}

async function rasterizePdf(pdf, quality) {
  const output = await globalThis.PDFLib.PDFDocument.create();
  let pixels = 40_000_000;
  let size = 0;
  for (let number = 1; number <= pdf.numPages; number++) {
    const page = await pdf.getPage(number);
    const { blob, width, height, viewport } = await renderPage(page, 1, 'image/jpeg', quality, pixels);
    pixels -= width * height;
    size += blob.size;
    if (size > maxOutput) throw Error();
    const jpeg = await output.embedJpg(await blob.arrayBuffer());
    const copy = output.addPage([viewport.width, viewport.height]);
    copy.drawImage(jpeg, { x: 0, y: 0, width: viewport.width, height: viewport.height });
  }
  return new Blob([await output.save()], { type: 'application/pdf' });
}

function imageCanvas(image) {
  const { width, height, data, kind, bitmap } = image;
  if (width < 1 || height < 1 || width > 8192 || height > 8192 || width * height > 16_000_000) {
    throw 'The PDF exceeds the image size limit.';
  }
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d');
  if (bitmap) {
    context.drawImage(bitmap, 0, 0);
    return canvas;
  }
  if (!data) throw Error();
  const pixels = context.createImageData(width, height);
  if (kind === ImageKind.RGBA_32BPP) {
    if (data.length !== pixels.data.length) throw Error();
    pixels.data.set(data);
  } else if (kind === ImageKind.RGB_24BPP) {
    if (data.length !== width * height * 3) throw Error();
    for (let src = 0, dst = 0; src < data.length; src += 3, dst += 4) {
      pixels.data[dst] = data[src];
      pixels.data[dst + 1] = data[src + 1];
      pixels.data[dst + 2] = data[src + 2];
      pixels.data[dst + 3] = 255;
    }
  } else if (kind === ImageKind.GRAYSCALE_1BPP) {
    const stride = Math.ceil(width / 8);
    if (data.length !== stride * height) throw Error();
    for (let y = 0, dst = 0; y < height; y++) {
      for (let x = 0; x < width; x++, dst += 4) {
        const gray = data[y * stride + (x >> 3)] & (128 >> (x & 7)) ? 255 : 0;
        pixels.data.fill(gray, dst, dst + 3);
        pixels.data[dst + 3] = 255;
      }
    }
  } else {
    throw Error();
  }
  context.putImageData(pixels, 0, 0);
  return canvas;
}

async function extractImages(pdf) {
  const files = [];
  const seen = new Set();
  let pixels = 0;
  let size = 0;
  async function capture(canvas, number, box = { x: 0, y: 0, w: canvas.width, h: canvas.height }) {
    pixels += box.w * box.h;
    if (files.length >= 20 || pixels > 40_000_000) throw 'The PDF exceeds the image extraction limit.';
    const cropped = box.x || box.y || box.w !== canvas.width || box.h !== canvas.height;
    const target = cropped ? document.createElement('canvas') : canvas;
    try {
      if (cropped) {
        target.width = box.w;
        target.height = box.h;
        target.getContext('2d').drawImage(canvas, box.x, box.y, box.w, box.h, 0, 0, box.w, box.h);
      }
      const blob = await new Promise(resolve => target.toBlob(resolve, 'image/png'));
      if (!blob) throw Error();
      size += blob.size;
      if (size > maxInput) throw 'The PDF exceeds the image extraction limit.';
      files.push(new File([blob], `page-${number}-image-${files.length + 1}.png`));
    } finally {
      if (cropped) target.width = target.height = 0;
    }
  }
  for (let number = 1; number <= pdf.numPages; number++) {
    const page = await pdf.getPage(number);
    const { fnArray, argsArray } = await page.getOperatorList();
    for (let i = 0; i < fnArray.length; i++) {
      const op = fnArray[i];
      const args = argsArray[i];
      let image;
      if (op === OPS.paintImageXObject || op === OPS.paintImageXObjectRepeat) {
        const id = args[0];
        const global = id.startsWith('g_');
        const key = global ? id : `${number}:${id}`;
        if (seen.has(key)) continue;
        seen.add(key);
        image = await new Promise((resolve, reject) => (global ? page.commonObjs : page.objs).get(id, resolve, reject));
        if (!image) throw 'The PDF contains an image this browser could not decode.';
      } else if (op === OPS.paintInlineImageXObject || op === OPS.paintInlineImageXObjectGroup) {
        image = args[0];
      } else {
        continue;
      }
      const canvas = imageCanvas(image);
      try {
        for (const box of op === OPS.paintInlineImageXObjectGroup ? args[1] : [undefined]) {
          await capture(canvas, number, box);
        }
      } finally {
        canvas.width = canvas.height = 0;
      }
    }
    page.cleanup();
  }
  if (!files.length) throw 'No embedded photos or raster images were found.';
  return NovaFiles.zip(files);
}

export async function exportPdf(file, action, value) {
  if (!file.size || file.size > maxInput) throw 'Choose PDF files up to 25 MiB total.';
  if (await file.slice(0, 5).text() !== '%PDF-') throw Error();
  const textOnly = ['pdf-word', 'pdftext', 'pdf-text-server', 'pdf-excel'].includes(action);
  const loading = getDocument({
    data: await file.arrayBuffer(),
    disableFontFace: textOnly,
    useSystemFonts: !textOnly,
    isEvalSupported: false,
    useWasm: false,
    useWorkerFetch: false,
    maxImageSize: 16_000_000,
  });
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    loading.destroy().catch(() => {});
  }, 60_000);
  try {
    const pdf = await loading.promise;
    if (pdf.numPages < 1 || pdf.numPages > maxPages) throw 'The PDF exceeds the 150-page limit.';
    let result;
    if (action === 'pdf-excel') {
      const { pdfSpreadsheet } = await import('./pdf-spreadsheet.js');
      result = await pdfSpreadsheet(pdf);
    } else if (textOnly) {
      result = await exportText(pdf, action);
    } else if (action === 'pdf-images') {
      result = await extractImages(pdf);
    } else if (action === 'pdfcompress') {
      if (!Number.isInteger(value) || value < 10 || value > 90) throw Error();
      result = await rasterizePdf(pdf, value / 100);
    } else {
      if (!Number.isInteger(value) || value < 1 || value > pdf.numPages) {
        throw 'The page number is outside this PDF.';
      }
      const type = action === 'pdfpng' ? 'image/png' : 'image/jpeg';
      const page = await pdf.getPage(value);
      result = (await renderPage(page, 1.5, type, 0.92, 16_000_000)).blob;
    }
    if (!result.size || result.size > maxOutput) throw Error();
    return result;
  } catch (error) {
    if (timedOut) throw 'PDF processing timed out.';
    throw error;
  } finally {
    clearTimeout(timeout);
    await loading.destroy().catch(() => {});
  }
}
