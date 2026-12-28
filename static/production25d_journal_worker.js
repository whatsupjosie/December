/* One local writer for the Studio page. Keep IndexedDB requests and their
 * completion callbacks independent of WebGL and the Program render loop. */
'use strict';
importScripts('./production25d_storage.js');
self.onmessage = async ({data: {key, operation, args}}) => {
  try {
    const store = self.PubCast25DStore;
    if (operation === 'append') await store.appendCapture(...args);
    else if (operation === 'renew') await store.renewCapture(...args);
    else throw Error('Unknown capture journal operation');
    self.postMessage({key});
  } catch (error) {
    self.postMessage({key, error: error.message || 'Capture journal write failed'});
  }
};
