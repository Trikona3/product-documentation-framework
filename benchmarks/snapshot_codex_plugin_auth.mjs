#!/usr/bin/env node
/** Stage one ChatGPT OAuth account from the user's plugin pool without printing secrets. */
import { dirname, resolve } from "node:path"
import { execFileSync } from "node:child_process"
import { chmod, mkdir, readFile, stat, writeFile } from "node:fs/promises"

const [sourceArg, destinationArg, indexArg] = process.argv.slice(2)
if (!sourceArg || !destinationArg || process.argv.length > 5) {
  console.error("usage: node snapshot_codex_plugin_auth.mjs SOURCE_ACCOUNTS_JSON DESTINATION_JSON [ACCOUNT_INDEX]")
  process.exit(2)
}
const sourcePath = resolve(sourceArg)
const destination = resolve(destinationArg)
if (sourcePath === destination) throw new Error("Source and destination must differ")
const parent = dirname(destination)
await mkdir(parent, { recursive: true, mode: 0o700 })
if (process.platform !== "win32" && ((await stat(parent)).mode & 0o077)) {
  throw new Error("Destination directory must be private (mode 0700)")
}
if (process.platform === "win32") {
  const identity = `${process.env.USERDOMAIN}\\${process.env.USERNAME}`
  execFileSync("icacls", [parent, "/inheritance:r", "/grant:r",
    `${identity}:(OI)(CI)(F)`, "SYSTEM:(OI)(CI)(F)", "Administrators:(OI)(CI)(F)"],
  { stdio: "ignore" })
}
const document = JSON.parse(await readFile(sourcePath, "utf8"))
if (!Array.isArray(document.accounts) || !document.accounts.length) {
  throw new Error("Plugin account pool is empty or malformed")
}
const index = indexArg === undefined ? document.activeIndex : Number(indexArg)
if (!Number.isSafeInteger(index) || index < 0 || index >= document.accounts.length) {
  throw new Error("Account index is outside the available pool")
}
const selected = document.accounts[index]
if (typeof selected?.refreshToken !== "string" || typeof selected?.accessToken !== "string"
    || typeof selected?.accountId !== "string") {
  throw new Error("Selected plugin account is missing OAuth fields")
}
const snapshot = {
  ...document,
  accounts: [selected],
  activeIndex: 0,
  activeIndexByFamily: Object.fromEntries(Object.keys(document.activeIndexByFamily ?? {}).map(key => [key, 0])),
}
await writeFile(destination, `${JSON.stringify(snapshot)}\n`, { flag: "wx", mode: 0o600 })
await chmod(destination, 0o600)
if (process.platform === "win32") {
  const identity = `${process.env.USERDOMAIN}\\${process.env.USERNAME}`
  execFileSync("icacls", [destination, "/inheritance:r", "/grant:r",
    `${identity}:(F)`, "SYSTEM:(F)", "Administrators:(F)"], { stdio: "ignore" })
}
console.log("Staged one ChatGPT OAuth account in a private file; no credentials were displayed.")
