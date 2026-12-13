import { useState } from 'react'
import { Sparkles, Copy, Check, RefreshCw, PenLine, ShieldCheck, Search, Bot, AlertCircle } from 'lucide-react'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function App() {
  const [topic, setTopic] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [stage, setStage] = useState('Ready to create')

  async function generate(e) {
    e.preventDefault()
    if (!topic.trim() || loading) return
    setLoading(true)
    setError('')
    setResult(null)
    setCopied(false)
    setStage('Connecting to Gemini writer…')

    try {
      const response = await fetch(`${API_URL}/api/generate/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic: topic.trim() })
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail || 'Could not start generation.')
      }
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const events = buffer.split('\n\n')
        buffer = events.pop() || ''
        for (const event of events) {
          const line = event.split('\n').find(x => x.startsWith('data: '))
          if (!line) continue
          const data = JSON.parse(line.slice(6))
          if (data.type === 'error') throw new Error(data.message)
          if (data.type === 'progress') {
            if (data.attempts > 0) setStage(`Reviewing draft ${data.attempts}…`)
            else setStage('Researching and writing your post…')
            setResult(data)
          }
          if (data.type === 'complete') {
            setResult(data)
            setStage(data.approved ? 'Approved and ready to publish' : 'Maximum attempts reached')
          }
        }
      }
    } catch (err) {
      setError(err.message || 'Something went wrong.')
      setStage('Generation failed')
    } finally {
      setLoading(false)
    }
  }

  async function copyPost() {
    if (!result?.draft) return
    await navigator.clipboard.writeText(result.draft)
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
  }

  const wordCount = result?.draft ? result.draft.trim().split(/\s+/).filter(Boolean).length : 0

  return (
    <main className="shell">
      <nav className="topbar">
        <a className="brand" href="#"><span className="brand-mark"><PenLine size={18}/></span> PostCraft <span className="brand-muted">/ AI Studio</span></a>
        <div className="nav-right"><span className="status-dot"/><span>Gemini + Groq workflow</span></div>
      </nav>

      <section className="hero">
        <div className="eyebrow"><Sparkles size={14}/> AI-POWERED LINKEDIN WRITING</div>
        <h1>Turn your ideas into<br/><span>thoughtful posts.</span></h1>
        <p className="hero-copy">Generate, review, and refine professional LinkedIn content through an iterative AI workflow.</p>
      </section>

      <section className="workspace">
        <div className="composer panel">
          <div className="panel-heading">
            <div><span className="step">01</span><div><h2>What do you want to write about?</h2><p>Start with a topic, idea, or industry trend.</p></div></div>
            <span className="model-pill"><Sparkles size={13}/> Gemini writer</span>
          </div>
          <form onSubmit={generate}>
            <label htmlFor="topic">POST TOPIC</label>
            <textarea id="topic" value={topic} onChange={e => setTopic(e.target.value)} placeholder="e.g. How generative AI is changing software development…" maxLength={500} rows={4}/>
            <div className="input-footer"><span>{topic.length}/500 characters</span><span>Target length: 150–200 words</span></div>
            <button className="generate-btn" disabled={!topic.trim() || loading}>
              {loading ? <><RefreshCw className="spin" size={17}/> Generating…</> : <><Sparkles size={17}/> Generate LinkedIn post <span>→</span></>}
            </button>
          </form>
          <div className="workflow">
            <div className="workflow-item"><span className="workflow-icon"><Search size={16}/></span><div><b>Research</b><small>Tavily web search</small></div></div>
            <div className="workflow-line"/>
            <div className="workflow-item"><span className="workflow-icon"><Bot size={16}/></span><div><b>Write</b><small>Gemini Flash</small></div></div>
            <div className="workflow-line"/>
            <div className="workflow-item"><span className="workflow-icon"><ShieldCheck size={16}/></span><div><b>Review</b><small>Groq GPT-OSS 120B</small></div></div>
          </div>
        </div>

        <div className="output panel">
          <div className="panel-heading output-heading">
            <div><span className="step">02</span><div><h2>Your LinkedIn post</h2><p>Drafts are reviewed for clarity, structure, and quality.</p></div></div>
            {result?.draft && <button className="copy-btn" onClick={copyPost}>{copied ? <Check size={15}/> : <Copy size={15}/>} {copied ? 'Copied' : 'Copy post'}</button>}
          </div>

          {loading && <div className="progress-card"><div className="loader-ring"/><div><b>{stage}</b><p>The writer and reviewer are working through the workflow.</p></div></div>}
          {error && <div className="error-box"><AlertCircle size={18}/><span>{error}</span></div>}
          {!result?.draft && !loading && !error && <div className="empty-state"><div className="empty-icon"><PenLine size={25}/></div><b>Your post will appear here</b><p>Enter a topic and generate your first draft. Your final version will show here.</p></div>}
          {result?.draft && <div className="post-content">
            <div className="result-meta">
              <span className={result.approved ? 'approval approved' : 'approval pending'}>{result.approved ? <Check size={13}/> : <RefreshCw size={13}/>} {result.approved ? 'Reviewer approved' : loading ? 'In progress' : 'Not approved'}</span>
              <span>{wordCount} words</span><span>Attempt {result.attempts || 1}/3</span>
            </div>
            <article className="post-text">{result.draft}</article>
            {result.feedback && <div className="feedback"><b>Reviewer feedback</b><p>{result.feedback}</p></div>}
          </div>}
          <div className="output-foot"><span><span className="status-dot"/>{stage}</span><span>Built with LangGraph</span></div>
        </div>
      </section>

      <footer><span>POSTCRAFT <span className="footer-dot">•</span> YOUR AI WRITING WORKSPACE</span><span>Built with React, FastAPI & LangGraph</span></footer>
    </main>
  )
}
