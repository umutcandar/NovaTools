'use strict';

importScripts('qpdf-core.js', 'qpdf-data.js');

self.onmessage = async ({ data: { action, file, value } }) => {
  try {
    let invalidPassword = false;
    const core = await createQpdfCore({
      wasmBinary: Uint8Array.fromBase64(globalThis.NovaQpdfData),
      thisProgram: 'qpdf',
      print() {},
      printErr(message) { invalidPassword ||= /invalid password/i.test(message); },
    });
    core.FS.writeFile('/input.pdf', new Uint8Array(await file.arrayBuffer()));
    const randomBytes = crypto.getRandomValues(new Uint8Array(24));
    const ownerPassword = Array.from(randomBytes, byte => byte.toString(16).padStart(2, '0')).join('');
    const options = action === 'pdf-encrypt'
      ? ['--encrypt', '--user-password=' + value, '--owner-password=' + ownerPassword, '--bits=256', '--']
      : ['--password=' + value, '--decrypt'];
    let exitCode;
    try {
      exitCode = core.callMain(['/input.pdf', '/output.pdf', ...options]);
    } catch (error) {
      if (typeof error?.status !== 'number') throw error;
      exitCode = error.status;
    }
    if (invalidPassword) throw 'The PDF password is incorrect or required.';
    if (exitCode !== 0 && exitCode !== 3) throw Error();
    const output = core.FS.readFile('/output.pdf');
    self.postMessage({ result: new Blob([output], { type: 'application/pdf' }) });
  } catch (error) {
    self.postMessage({ error: typeof error === 'string' ? error : 'PDF conversion failed.' });
  }
};
