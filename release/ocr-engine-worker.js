'use strict';

// Local models are passed as objects for loading. Initialization expects language codes.
self.addEventListener('message', ({ data }) => {
  if (data?.action === 'initialize' && Array.isArray(data.payload.langs)) {
    data.payload.langs = data.payload.langs.map(language => typeof language === 'string' ? language : language.code);
  }
});
importScripts('tesseract-worker.js');
