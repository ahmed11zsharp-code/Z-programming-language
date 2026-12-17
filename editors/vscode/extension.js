const vscode = require("vscode");
const { execFile } = require("child_process");
const path = require("path");

function getPythonCmd() {
  return process.platform === "win32" ? "python" : "python3";
}

function activate(context) {
  const diagnosticCollection = vscode.languages.createDiagnosticCollection("zsharp");
  const outputChannel = vscode.window.createOutputChannel("Zsharp");
  context.subscriptions.push(diagnosticCollection, outputChannel);

  const compilerDir = path.join(context.extensionPath, "compiler");
  const runScript = path.join(compilerDir, "run_zsharp.py");
  const checkScript = path.join(compilerDir, "check_vscode.py");

  // Live Diagnostics (Red Squiggles on Open / Save)
  function runDiagnostics(document) {
    if (document.languageId !== "zsharp" || document.uri.scheme !== "file") {
      return;
    }

    execFile(getPythonCmd(), [checkScript, document.fileName], (err, stdout) => {
      if (!stdout) {
        diagnosticCollection.delete(document.uri);
        return;
      }
      try {
        const items = JSON.parse(stdout);
        const diagnostics = items.map((item) => {
          const lineIdx = Math.max(0, (item.line || 1) - 1);
          const lineText = document.lineAt(Math.min(lineIdx, document.lineCount - 1)).text;
          const range = new vscode.Range(lineIdx, 0, lineIdx, Math.max(1, lineText.length));
          const diag = new vscode.Diagnostic(range, item.message, vscode.DiagnosticSeverity.Error);
          diag.source = "Zsharp";
          diag.code = item.code;
          return diag;
        });
        diagnosticCollection.set(document.uri, diagnostics);
      } catch (_) {}
    });
  }

  // "▶ Run Zsharp" Button Command
  const runCommand = vscode.commands.registerCommand("zsharp.runFile", async () => {
    const editor = vscode.window.activeTextEditor;
    if (!editor || editor.document.languageId !== "zsharp") {
      vscode.window.showWarningMessage("Open a .zs file to run Zsharp.");
      return;
    }

    await editor.document.save();
    runDiagnostics(editor.document);

    outputChannel.clear();
    outputChannel.show(true);
    outputChannel.appendLine(`> Running ${path.basename(editor.document.fileName)}...\n`);

    execFile(getPythonCmd(), [runScript, editor.document.fileName], (err, stdout, stderr) => {
      if (stdout) outputChannel.appendLine(stdout);
      if (stderr) outputChannel.appendLine(stderr);
      if (!err && !stderr) {
        outputChannel.appendLine("\n[Process exited cleanly]");
      }
    });
  });

  context.subscriptions.push(runCommand);

  if (vscode.window.activeTextEditor) {
    runDiagnostics(vscode.window.activeTextEditor.document);
  }
  context.subscriptions.push(
    vscode.window.onDidOpenTextDocument(runDiagnostics),
    vscode.window.onDidSaveTextDocument(runDiagnostics)
  );
}

function deactivate() {}

module.exports = { activate, deactivate };
