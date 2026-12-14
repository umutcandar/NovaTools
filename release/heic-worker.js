'use strict';

importScripts('libheif.js');

self.onmessage = async ({ data: { file } }) => {
  let images = [];
  try {
    const { HeifDecoder } = await libheif();
    const decoder = new HeifDecoder();
    images = decoder.decode(new Uint8Array(await file.arrayBuffer()));
    const selected = images.find(image => image.is_primary()) ?? images[0];
    if (!selected) throw Error();
    const width = selected.get_width();
    const height = selected.get_height();
    if (width < 1 || height < 1 || width > 8192 || height > 8192 || width * height > 25_000_000) {
      throw 'The image exceeds the size limit.';
    }
    const canvas = new OffscreenCanvas(width, height);
    const context = canvas.getContext('2d', { alpha: false });
    const pixels = context.createImageData(width, height);
    await new Promise((resolve, reject) => selected.display(pixels, result => result ? resolve() : reject(Error())));
    context.putImageData(pixels, 0, 0);
    const result = await canvas.convertToBlob({ type: 'image/jpeg', quality: 0.93 });
    if (result.type !== 'image/jpeg') throw Error();
    self.postMessage({ result });
  } catch (error) {
    self.postMessage({ error: typeof error === 'string' ? error : 'Could not decode this HEIC image.' });
  } finally {
    for (const image of images) image.free();
  }
};
