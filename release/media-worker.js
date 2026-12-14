import {
  ADTS, FLAC, MATROSKA, MP3, MP4, MPEG_TS, OGG, QTFF, WAVE, WEBM,
  BlobSource, BufferTarget, Conversion, FlacOutputFormat, Input, Mp3OutputFormat,
  Mp4OutputFormat, OggOutputFormat, Output, QUALITY_HIGH, WavOutputFormat, WebMOutputFormat,
} from './mediabunny.js';

const localFormats = [ADTS, FLAC, MATROSKA, MP3, MP4, MPEG_TS, OGG, QTFF, WAVE, WEBM];
const formats = {
  'convert-wav': { output: WavOutputFormat, type: 'audio/wav', audio: 'pcm-s16' },
  'convert-flac': { output: FlacOutputFormat, type: 'audio/flac', audio: 'flac' },
  'convert-mp3': { output: Mp3OutputFormat, type: 'audio/mpeg', audio: 'mp3' },
  'convert-ogg': { output: OggOutputFormat, type: 'audio/ogg', audio: 'opus' },
  'convert-mp4': { output: Mp4OutputFormat, type: 'video/mp4', audio: 'aac', video: 'avc' },
  'convert-webm': { output: WebMOutputFormat, type: 'video/webm', audio: 'opus', video: 'vp9' },
};

async function registerAudioEncoder(codec) {
  if (codec === 'mp3') {
    globalThis[Symbol.for('@mediabunny/mp3-encoder:workerUrl')] = new URL('./mp3-encoder-worker.js', import.meta.url);
    const { registerMp3Encoder } = await import('./mp3-encoder.js');
    registerMp3Encoder();
  } else if (codec === 'flac') {
    globalThis[Symbol.for('@mediabunny/flac-encoder:workerUrl')] = new URL('./flac-encoder-worker.js', import.meta.url);
    const { registerFlacEncoder } = await import('./flac-encoder.js');
    registerFlacEncoder();
  }
}

self.onmessage = async ({ data: { action, file } }) => {
  let input;
  try {
    const config = formats[action];
    if (!config) throw Error();
    const videoOutput = Boolean(config.video);
    input = new Input({ formats: localFormats, source: new BlobSource(file) });
    const video = videoOutput ? await input.getPrimaryVideoTrack() : null;
    const audio = await input.getPrimaryAudioTrack();
    if (videoOutput && !video) throw 'Choose a file with video.';
    if (!videoOutput && !audio) throw 'Choose a file with audio.';
    const duration = await input.computeDuration([video, audio]);
    if (!Number.isFinite(duration) || duration <= 0 || duration > 120) {
      throw 'Choose media up to 120 seconds.';
    }
    if (video && (await video.getDisplayWidth() > 3840 || await video.getDisplayHeight() > 3840)) {
      throw 'The video exceeds the size limit.';
    }
    if (audio) await registerAudioEncoder(config.audio);
    const target = new BufferTarget();
    const output = new Output({ format: new config.output(), target });
    const conversion = await Conversion.init({
      input, output, tracks: 'primary', showWarnings: false,
      video: videoOutput ? { codec: config.video, bitrate: QUALITY_HIGH } : { discard: true },
      audio: { codec: config.audio, bitrate: QUALITY_HIGH, numberOfChannels: 2 },
    });
    if (!conversion.isValid ||
        conversion.discardedTracks.some(({ track }) => track === audio || track === video)) {
      throw 'Format unsupported in this browser';
    }
    await conversion.execute();
    self.postMessage({ result: new Blob([target.buffer], { type: config.type }) });
  } catch (error) {
    self.postMessage({ error: typeof error === 'string' ? error : 'Format unsupported in this browser' });
  } finally {
    input?.dispose();
  }
};
