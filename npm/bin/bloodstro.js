#!/usr/bin/env node
// npx entry point: installs Bloodstro on first run, then runs the CLI.
"use strict";

const { spawn, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const INSTALL_URL = "https://raw.githubusercontent.com/entrptaher/bloodstro/HEAD/install.sh";
const QUICKSTART = "https://github.com/entrptaher/bloodstro#quickstart";

if (process.platform !== "linux" && process.platform !== "darwin") {
  console.error(`Bloodstro needs Linux or macOS, and this is ${process.platform}. See ${QUICKSTART}`);
  process.exit(1);
}

const binDir = process.env.BLOODSTRO_BIN_DIR || path.join(os.homedir(), ".blood", "bin");
const launcher = path.join(binDir, "bloodstro");

if (!fs.existsSync(launcher)) {
  console.log("Installing Bloodstro, this happens once...");
  const install = spawnSync("bash", ["-c", `curl -fsSL ${INSTALL_URL} | bash`], { stdio: "inherit" });
  if (install.status !== 0 || !fs.existsSync(launcher)) {
    console.error(`Bloodstro could not be installed. Prerequisites and help: ${QUICKSTART}`);
    process.exit(install.status === null ? 1 : install.status);
  }
}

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
