import { spawn } from 'node:child_process'
import { mkdtempSync, accessSync, constants } from 'node:fs'
import { fileURLToPath } from 'node:url'

import { networkInterfaces } from 'node:os'
import { createSocket } from 'node:dgram'

// Seccomp may block even interface enumeration. Check socket denial in that case.
function hasNetwork() {
  try {
    return Object.values(networkInterfaces()).flat().some(ip => !ip.internal)
  } catch (error) {
    if (error.info?.errno !== 1) throw error
    return new Promise(resolve => {
      const socket = createSocket('udp4')
      socket.once('error', err => resolve(err.code !== 'EPERM'))
      socket.bind(0, '127.0.0.1', () => {
        socket.close()
        resolve(true)
      })
    })
  }
}
if (await hasNetwork()) {
  throw new Error('Network interface detected. Run in the isolated container.')
}
try {
  accessSync('/app', constants.W_OK)
  throw new Error('Expected read-only application directory')
} catch (err) {
  if (!['EACCES', 'EROFS'].includes(err.code)) throw err
}
const cwd = mkdtempSync('/tmp/probe-')
const cli = fileURLToPath(new URL('./node_modules/.bin/dsh', import.meta.url))
const child = spawn(process.execPath, ['--max-old-space-size=256', cli, '--profile', 'sdk-minimal'], {
  cwd,
  env: {
    PATH: process.env.PATH, HOME: '/tmp', DSH_HOME: '/tmp/dsh',
    DEEPSEEK_API_KEY: 'offline-placeholder'
  },
  stdio: ['pipe', 'pipe', 'inherit']
})
let finished = false
const timer = setTimeout(() => finish(false, 'timeout'), 25000)
function finish(ok, reason) {
  if (finished) return
  finished = true
  clearTimeout(timer)
  process.exitCode = ok ? 0 : 1
  console.log(ok ? 'PASS initialize' : 'FAIL initialize', reason)
  child.kill('SIGKILL')
}
child.on('error', () => finish(false, 'launch'))
child.on('close', () => finish(false, 'early exit'))
child.stdin.on('error', () => finish(false, 'pipe'))
let pending = ''
let bytes = 0
child.stdout.setEncoding('utf8')
child.stdout.on('data', chunk => {
  bytes += Buffer.byteLength(chunk)
  if (bytes > 65536) return finish(false, 'output limit')
  pending += chunk
  while (!finished && pending.includes('\n')) {
    const index = pending.indexOf('\n')
    const line = pending.slice(0, index)
    pending = pending.slice(index + 1)
    let msg
    try { msg = JSON.parse(line) } catch { return finish(false, 'invalid JSON') }
    if (msg?.jsonrpc !== '2.0') return finish(false, 'protocol')
    if (msg.id === undefined && typeof msg.method === 'string') continue
    if (msg.id !== 1 || msg.error || msg.method) return finish(false, 'unexpected response')
    const info = msg.result?.serverInfo
    if (info?.name !== 'deepseek-harness-sdk-runtime') return finish(false, 'server info')
    finish(true, JSON.stringify(info))
  }
})
child.stdin.write(JSON.stringify({
  jsonrpc: '2.0', id: 1, method: 'initialize',
  params: { cwd, provider: 'deepseek-official', model: 'deepseek-v4-flash', maxTokens: 32 }
}) + '\n')
