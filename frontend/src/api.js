export async function streamGeneration({ prompt, maxRetries, onEvent, signal }) {
  const response = await fetch('/api/generate/stream', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ prompt, max_retries: maxRetries }), signal })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.detail || `Request failed (${response.status})`)
  }
  if (!response.body) throw new Error('Streaming is not supported by this browser.')
  const reader = response.body.getReader(), decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split(/\r?\n\r?\n/); buffer = blocks.pop() || ''
    for (const block of blocks) {
      const line = block.split(/\r?\n/).find(row => row.startsWith('data:'))
      if (line) onEvent(JSON.parse(line.slice(5).trim()))
    }
  }
}

export async function downloadProject(filename) {
  const response = await fetch(`/api/download/${encodeURIComponent(filename)}`)
  if (!response.ok) throw new Error('Could not download the generated archive.')
  const blob = await response.blob(), url = URL.createObjectURL(blob), link = document.createElement('a')
  link.href = url; link.download = filename; document.body.append(link); link.click(); link.remove(); URL.revokeObjectURL(url)
}
