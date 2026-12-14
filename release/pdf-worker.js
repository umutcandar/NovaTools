'use strict';

importScripts('pdf-lib.min.js');

const { PDFDocument, PDFName, PDFRef, StandardFonts, degrees, rgb } = PDFLib;
const maxInput = 25 * 1024 * 1024;
const maxOutput = 50 * 1024 * 1024;
const maxPages = 150;

function keptPages(spec, count) {
  const removed = new Set();
  for (const item of spec.split(',')) {
    const match = /^\s*(\d{1,3})(?:\s*-\s*(\d{1,3}))?\s*$/.exec(item);
    if (!match) throw 'Enter valid page numbers or ranges.';
    const first = Number(match[1]);
    const last = Number(match[2] || match[1]);
    if (first < 1 || first > last || last > count) throw 'The page number is outside this PDF.';
    for (let page = first; page <= last; page++) removed.add(page - 1);
  }
  return Array.from({ length: count }, (_, index) => index).filter(index => !removed.has(index));
}

async function addPageNumbers(document) {
  const font = await document.embedFont(StandardFonts.Helvetica);
  document.getPages().forEach((page, index) => {
    const { x, y, width, height } = page.getCropBox();
    if (width < 25 || height < 25) throw Error();
    const angle = (page.getRotation().angle + 360) % 360;
    const text = String(index + 1);
    const displayWidth = angle % 180 ? height : width;
    const size = Math.min(10, (displayWidth - 12) / font.widthOfTextAtSize(text, 1));
    const length = font.widthOfTextAtSize(text, size);
    // Place the number at the bottom center in the page's displayed orientation.
    const [left, bottom] = {
      0: [x + (width - length) / 2, y + 12],
      90: [x + width - 12, y + (height - length) / 2],
      180: [x + (width + length) / 2, y + height - 12],
      270: [x + 12, y + (height + length) / 2],
    }[angle];
    page.drawText(text, {
      x: left, y: bottom, font, size, rotate: degrees(angle), color: rgb(0.3, 0.3, 0.3),
    });
  });
}

function clearMetadata(document) {
  const { context, catalog } = document;
  const info = context.trailerInfo.Info;
  if (info instanceof PDFRef) context.delete(info);
  delete context.trailerInfo.Info;
  const metadata = PDFName.of('Metadata');
  const stream = catalog.get(metadata);
  if (stream instanceof PDFRef) context.delete(stream);
  catalog.delete(metadata);
}

async function addWatermark(document, bytes) {
  const image = await document.embedPng(bytes);
  for (const page of document.getPages()) {
    const box = page.getCropBox();
    if (box.width <= 0 || box.height <= 0) throw Error();
    const maxSide = Math.min(box.width, box.height) * 0.75;
    const imageBox = image.scaleToFit(maxSide, maxSide * 0.24);
    const angle = (page.getRotation().angle + 35) * Math.PI / 180;
    page.drawImage(image, {
      x: box.x + box.width / 2 - (imageBox.width * Math.cos(angle) - imageBox.height * Math.sin(angle)) / 2,
      y: box.y + box.height / 2 - (imageBox.width * Math.sin(angle) + imageBox.height * Math.cos(angle)) / 2,
      ...imageBox,
      rotate: degrees(angle * 180 / Math.PI),
      opacity: 0.28,
    });
  }
}

self.onmessage = async ({ data: { action, files, value } }) => {
  try {
    const preserve = ['pdf-number', 'pdf-metadata', 'pdf-watermark'].includes(action);
    if ((!preserve && !['merge', 'split', 'rotate', 'delete', 'reverse'].includes(action)) || !Array.isArray(files) ||
        (action === 'merge' ? files.length < 2 || files.length > 20 : files.length !== 1)) {
      throw Error();
    }
    if (files.some(file => !(file instanceof Blob) || !file.size) ||
        files.reduce((total, file) => total + file.size, 0) > maxInput) {
      self.postMessage({ error: 'Choose PDF files up to 25 MiB total.' });
      return;
    }
    if (action === 'rotate' && ![90, 180, 270].includes(value)) throw Error();
    if (action === 'delete' && (typeof value !== 'string' || value.length > 1000)) throw Error();
    if (action === 'pdf-watermark' && (!(value instanceof ArrayBuffer) || value.byteLength > 1_000_000)) throw Error();

    let output = preserve ? null : await PDFDocument.create();
    for (const file of files) {
      if (await file.slice(0, 5).text() !== '%PDF-') throw Error();
      const document = await PDFDocument.load(await file.arrayBuffer(), { updateMetadata: false });
      const count = document.getPageCount();
      const selectedCount = action === 'split' ? 1 : count;
      if (count < 1 || count > maxPages || (output?.getPageCount() ?? 0) + selectedCount > maxPages) {
        self.postMessage({ error: 'The PDF exceeds the 150-page limit.' });
        return;
      }
      if (action === 'split' && (!Number.isInteger(value) || value < 1 || value > count)) {
        self.postMessage({ error: 'The page number is outside this PDF.' });
        return;
      }
      if (preserve) {
        output = document;
        if (action === 'pdf-number') await addPageNumbers(output);
        else if (action === 'pdf-watermark') await addWatermark(output, value);
        else clearMetadata(output);
        break;
      }
      let indices = document.getPageIndices();
      if (action === 'split') indices = [value - 1];
      if (action === 'reverse') indices.reverse();
      if (action === 'delete') {
        indices = keptPages(value, count);
        if (!indices.length) throw 'Keep at least one PDF page.';
      }
      const pages = await output.copyPages(document, indices);
      for (const page of pages) {
        if (action === 'rotate') page.setRotation(degrees((page.getRotation().angle + value) % 360));
        output.addPage(page);
      }
    }
    const bytes = await output.save();
    if (!bytes.byteLength || bytes.byteLength > maxOutput) throw Error();
    self.postMessage({ bytes }, [bytes.buffer]);
  } catch (error) {
    self.postMessage({ error: typeof error === 'string' ? error : 'PDF conversion failed.' });
  }
};
