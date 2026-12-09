#!/usr/bin/env node
/**
 * Build a minimal OpenCode auth DB for a disposable runner.
 * Never prints, exports, or modifies source credentials. Protect and remove the destination securely.
 */
import { DatabaseSync, backup } from "node:sqlite"
import { dirname, resolve } from "node:path"
import { mkdir, stat } from "node:fs/promises"
import { execFileSync } from "node:child_process"

const [sourceArg, provider, destinationArg, label] = process.argv.slice(2)
if (!sourceArg || !provider || !destinationArg || process.argv.length < 5 || process.argv.length > 6) {
  console.error("usage: node snapshot_opencode_auth.mjs SOURCE_DB PROVIDER DESTINATION_DB [ACCOUNT_LABEL]")
  process.exit(2)
}

const sourcePath = resolve(sourceArg)
const destination = resolve(destinationArg)
if (sourcePath === destination) throw new Error("Source and destination must differ")
const parent = dirname(destination)
await mkdir(parent, { recursive: true, mode: 0o700 })
if (process.platform !== "win32" && ((await stat(parent)).mode & 0o077)) {
  throw new Error("Destination directory must be private (mode 0700 on POSIX; restrict Windows ACLs)")
}
if (process.platform === "win32") {
  const identity = `${process.env.USERDOMAIN}\\${process.env.USERNAME}`
  execFileSync("icacls", [parent, "/inheritance:r", "/grant:r",
    `${identity}:(OI)(CI)(F)`, "SYSTEM:(OI)(CI)(F)", "Administrators:(OI)(CI)(F)"],
  { stdio: "ignore" })
}

const source = new DatabaseSync(sourcePath, { readOnly: true })
const staged = new DatabaseSync(":memory:")
try {
  const credential = label
    ? source.prepare("SELECT * FROM credential WHERE integration_id=? AND label=? ORDER BY time_updated DESC LIMIT 1").get(provider, label)
    : source.prepare("SELECT * FROM credential WHERE integration_id=? AND active=1 ORDER BY time_updated DESC LIMIT 1").get(provider)
  if (!credential) throw new Error(`No matching saved credential for ${provider}`)
  credential.active = 1

  const definitions = source.prepare(
    "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL AND type IN ('table','index','trigger','view') ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END, name",
  ).all()
  for (const definition of definitions) staged.exec(definition.sql)

  const migrationColumns = source.prepare("PRAGMA table_info(migration)").all().map(row => row.name)
  const migrationRows = source.prepare("SELECT * FROM migration").all()
  const insertMigrations = staged.prepare(
    `INSERT INTO migration (${migrationColumns.map(name => `"${name}"`).join(",")}) VALUES (${migrationColumns.map(() => "?").join(",")})`,
  )
  for (const row of migrationRows) insertMigrations.run(...migrationColumns.map(name => row[name]))

  const credentialColumns = source.prepare("PRAGMA table_info(credential)").all().map(row => row.name)
  const insertCredential = staged.prepare(
    `INSERT INTO credential (${credentialColumns.map(name => `"${name}"`).join(",")}) VALUES (${credentialColumns.map(() => "?").join(",")})`,
  )
  insertCredential.run(...credentialColumns.map(name => credential[name]))
  await backup(staged, destination)

  const verify = new DatabaseSync(destination, { readOnly: true })
  const counts = verify.prepare(
    "SELECT (SELECT count(*) FROM credential) AS credentials, (SELECT count(*) FROM session_v2) AS sessions, (SELECT count(*) FROM project) AS projects",
  ).get()
  verify.close()
  if (counts.credentials !== 1 || counts.sessions !== 0 || counts.projects !== 0) {
    throw new Error("Auth snapshot verification failed")
  }
} finally {
  staged.close()
  source.close()
}

if (process.platform === "win32") {
  const identity = `${process.env.USERDOMAIN}\\${process.env.USERNAME}`
  execFileSync("icacls", [destination, "/inheritance:r", "/grant:r",
    `${identity}:(F)`, "SYSTEM:(F)", "Administrators:(F)"], { stdio: "ignore" })
}

console.log(`Created auth-only OpenCode snapshot for ${provider}; one credential, zero sessions/projects.`)
