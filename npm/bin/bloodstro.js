#!/usr/bin/env node
// npx entry point: installs Bloodstro on first run, then runs the CLI.
"use strict";

const { spawn, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

// The installer that ships with this package, so the wrapper and the installer can never disagree.
const INSTALLER = path.join(__dirname, "..", "..", "install.sh");
const QUICKSTART = "https://github.com/entrptaher/bloodstro#quickstart";

if (process.platform !== "linux" && process.platform !== "darwin") {
  console.error(`Bloodstro needs Linux or macOS, and this is ${process.platform}. See ${QUICKSTART}`);
  process.exit(1);
}

const binDir = process.env.BLOODSTRO_BIN_DIR || path.join(os.homedir(), ".blood", "bin");
const launcher = path.join(binDir, "bloodstro");

// A launcher left behind by an interrupted install points at a binary that is not there.
function launcherWorks() {
  try {
    const target = /^exec "([^"]+)"/m.exec(fs.readFileSync(launcher, "utf8"));
    return Boolean(target) && fs.existsSync(target[1]);
  } catch {
    return false;
  }
}

function sleep(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function requireTool(tool) {
  const found = spawnSync("sh", ["-c", 'command -v "$1"', "sh", tool], { stdio: "ignore" });
  if (found.status !== 0) {
    console.error(`Bloodstro needs ${tool} on PATH to install itself. See ${QUICKSTART}`);
    process.exit(1);
  }
}

function install() {
  const major = Number(process.versions.node.split(".")[0]);
  if (!(major >= 18)) {
    console.error(`Bloodstro needs Node 18 or newer, and this is Node ${process.versions.node}. See ${QUICKSTART}`);
    process.exit(1);
  }
  for (const tool of ["bash", "git", "curl"]) requireTool(tool);
  if (!fs.existsSync(INSTALLER)) {
    console.error(`Bloodstro could not be installed: ${INSTALLER} is missing. See ${QUICKSTART}`);
    process.exit(1);
  }
  console.log("Installing Bloodstro, this happens once...");
  for (let attempt = 0; attempt < 2; attempt += 1) {
    spawnSync("bash", [INSTALLER], { stdio: "inherit" });
    if (launcherWorks()) return;
    // A second run may have been updating the same tree; give it a moment before failing.
    sleep(2000);
  }
  console.error(`Bloodstro could not be installed. Prerequisites and help: ${QUICKSTART}`);
  process.exit(1);
}

if (!launcherWorks()) install();

const child = spawn(launcher, process.argv.slice(2), { stdio: "inherit" });
for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  process.on(signal, () => child.kill(signal));
}
child.on("error", (error) => {
  console.error(`Could not run ${launcher}: ${error.message}`);
  process.exit(1);
});
child.on("exit", (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
    return;
  }
  process.exit(code === null ? 1 : code);
});
