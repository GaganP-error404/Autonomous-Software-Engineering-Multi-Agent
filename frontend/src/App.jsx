import { useState } from 'react'
import { Bot, Check, Circle, Download, FileCode2, Play, Sparkles, Workflow } from 'lucide-react'
import { downloadProject, streamGeneration } from './api.js'

const presets = [
  ['E-Commerce Store', 'Develop an e-commerce web application with a product catalog, shopping cart, checkout flow, and API tests.'],
  ['Task Manager App', 'Build a task manager with projects, priorities, due dates, CRUD APIs, a responsive interface, and tests.'],
  ['Blog Platform', 'Create a full-stack blog platform with authoring, tags, search, article pages, and API tests.'],
]
const stages = ['architect', 'coder', 'verifier', 'fixer', 'packager']
const stageNames = { architect: 'Architect', coder: 'Coder', verifier: 'Verifier', fixer: 'Fixer', packager: 'Packager' }

export default function App() {
  const [prompt, setPrompt] = useState(''), [maxRetries, setMaxRetries] = useState(2), [running, setRunning] = useState(false)
  const [stage, setStage] = useState(''), [state, setState] = useState({}), [error, setError] = useState(''), [jobDone, setJobDone] = useState(false)
  async function start() {
    if (!prompt.trim() || running) return
    setRunning(true); setError(''); setState({}); setStage(''); setJobDone(false)
    try {
      await streamGeneration({ prompt, maxRetries, onEvent: event => {
        setStage(event.stage); setState(event.state_snapshot || {})
        if (event.stage === 'error') setError(event.data?.message || 'Generation failed.')
        if (event.stage === 'done') setJobDone(true)
      } })
    } catch (e) { setError(e.message) } finally { setRunning(false) }
  }
  const files = state.file_blueprint || [], completed = new Set(state.completed_files || [])
  const stepIndex = stages.indexOf(stage)
  return <div className="app">
    <header className="topbar"><div className="brand"><span className="brand-icon"><Workflow size={20}/></span> autonomous-swe-agent</div><div className="online">●&nbsp; Agent system ready</div></header>
    <section className="hero"><div className="eyebrow">AI software engineering team</div><h1>Build software from a prompt.</h1><p>Describe what you need. Five specialized agents plan, build, verify, and package it.</p></section>
    <main className="layout"><section>
      <div className="panel"><div className="panel-head"><h2>Project brief</h2><span className="muted">Describe your application</span></div>
        <textarea className="prompt" value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="What should the agents build? Include features, preferred stack, and testing needs…"/>
        <div className="samples">{presets.map(([name, value]) => <button className="chip" key={name} onClick={() => setPrompt(value)}>{name}</button>)}</div>
        <div className="controls"><label className="control-label">Maximum repair attempts <select value={maxRetries} onChange={e => setMaxRetries(Number(e.target.value))}>{[1,2,3,4,5].map(n => <option key={n} value={n}>{n}</option>)}</select></label><button className="primary" disabled={running || !prompt.trim()} onClick={start}>{running ? <><Sparkles size={16}/> Building…</> : <><Play size={15} fill="currentColor"/> Generate project</>}</button></div>
        {error && <div className="error">{error}</div>}
      </div>
      <div className="panel"><div className="panel-head"><h2>Agent pipeline</h2><span className="muted">{running ? 'Working in real time' : jobDone ? 'Run complete' : 'Waiting for a project'}</span></div>
        <div className="pipeline">{stages.map((name, i) => { const done = jobDone || (stepIndex >= 0 && i < stepIndex), active = !jobDone && stage === name; return <div className={`step ${done ? 'done' : ''} ${active ? 'active' : ''}`} key={name}><div className="step-dot">{done ? <Check size={15}/> : active ? <Sparkles size={14}/> : <Circle size={11}/>}</div><div className="step-label">{stageNames[name]}</div></div> })}</div>
      </div>
      <div className="panel"><div className="panel-head"><h2>Verification & build logs</h2><div className="badges"><span className={`badge ${state.build_passed ? 'pass' : stage === 'verifier' ? 'fail' : ''}`}>{state.build_passed ? 'Build passed' : stage === 'verifier' ? 'Checking' : 'Not run'}</span><span className="badge">{state.retry_count || 0} repairs</span></div></div><div className="logs">{state.build_logs || 'Verification output will appear here after the files are generated.'}</div></div>
    </section>
    <aside>
      <div className="panel"><div className="panel-head"><h2>Architecture blueprint</h2>{state.tech_stack && <span className="badge">{state.tech_stack}</span>}</div>
        {state.summary && <p className="muted" style={{lineHeight:1.5,marginTop:0}}>{state.summary}</p>}
        {state.api_contracts?.length > 0 && <div className="badges" style={{marginBottom:12}}><span className="badge">{state.api_contracts.length} API contracts</span></div>}
        {files.length ? <div className="files">{files.map(f => <div className="file" key={f.path}><div><div className="file-name">{f.path}</div><div className="file-purpose">{state.file_summaries?.[f.path] || f.purpose}</div></div>{completed.has(f.path) ? <Check className="check" size={17}/> : <FileCode2 size={16} color="#abb1bd"/>}</div>)}</div> : <div className="empty">Your planned files will show up here once the Architect has finished.</div>}
      </div>
      {jobDone && state.zip_filename && <div className="download"><div><strong>Project package is ready</strong><p>Verified project archive · .zip</p></div><button className="secondary" onClick={() => downloadProject(state.zip_filename)}><Download size={15} style={{verticalAlign:'-3px',marginRight:6}}/>Download ZIP</button></div>}
      {!jobDone && <div className="panel" style={{display:'flex',gap:12,alignItems:'center',color:'#767f91'}}><Bot size={20} color="#6459dd"/><span style={{fontSize:12,lineHeight:1.5}}>The agents work through a shared plan, with a bounded repair loop if verification catches a problem.</span></div>}
    </aside></main>
  </div>
}
