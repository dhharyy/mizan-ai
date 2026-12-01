import { Config } from "@remotion/cli/config";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

// Windows: if the project sits in a very deep folder, Chrome can't be launched from
// node_modules (path > 260 chars). Fall back to Playwright's headless shell, which lives
// in a short path. Override with REMOTION_BROWSER=<path to chrome-headless-shell.exe>.
const pw = path.join(os.homedir(), "AppData", "Local", "ms-playwright");
const candidates = [process.env.REMOTION_BROWSER ?? ""];
if (fs.existsSync(pw)) {
  for (const d of fs.readdirSync(pw).filter((x) => x.startsWith("chromium_headless_shell-")).sort().reverse()) {
    candidates.push(path.join(pw, d, "chrome-headless-shell-win64", "chrome-headless-shell.exe"));
    candidates.push(path.join(pw, d, "chrome-win", "headless_shell.exe"));
  }
}
const exe = candidates.find((c) => c && fs.existsSync(c));
if (process.platform === "win32" && exe && process.cwd().length > 120) Config.setBrowserExecutable(exe);
Config.setVideoImageFormat("jpeg");
Config.setConcurrency(4);
Config.setPublicDir("remotion/public");
