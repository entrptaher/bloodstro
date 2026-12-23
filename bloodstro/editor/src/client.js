'use strict';
// VS Code activation: starts src/server.js over stdio via vscode-languageclient.
const path = require('path');

let client;
function serverOptions(context, bin) {
  const module_ = context.asAbsolutePath(path.join('src', 'server.js'));
  const { TransportKind } = require('vscode-languageclient/node');
  return { module: module_, transport: TransportKind.stdio, options: { env: { ...process.env, BLOODSTRO_BIN: bin } } };
}
async function activate(context) {
  const vscode = require('vscode');
  const { LanguageClient } = require('vscode-languageclient/node');
  const bin = vscode.workspace.getConfiguration('bloodstro').get('path') || 'bloodstro';
  client = new LanguageClient('bloodstro', 'Bloodstro', serverOptions(context, bin), {
    documentSelector: [{ scheme: 'file', language: 'bloodstro' }],
    initializationOptions: { bloodstroPath: bin },
  });
  await client.start();
}
function deactivate() { return client ? client.stop() : undefined; }
module.exports = { activate, deactivate, serverOptions };
