import { useEffect, useRef, useState } from 'react'

const ROUTES = [
  ['auto', 'Auto'],
  ['general', 'Général'],
  ['code', 'Code'],
  ['math', 'Maths'],
]

const STARTER_MESSAGES = [
  ['general', 'Explique-moi simplement comment fonctionne un modèle de langage local.'],
  ['code', 'Écris une fonction Python qui regroupe une liste par catégorie.'],
  ['math', 'Résous 3x² - 12 = 0 en détaillant les étapes.'],
]

const WELCOME = { role: 'assistant', text: 'Bonjour. Je suis Atlas, votre assistant local. Que voulez-vous explorer ?', domain: 'general' }

function Icon({ name }) {
  const paths = {
    send: <><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></>,
    trash: <><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 15H6L5 6"/><path d="M10 11v5M14 11v5"/></>,
    shield: <><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/></>,
    spark: <><path d="m12 3-1.6 4.4L6 9l4.4 1.6L12 15l1.6-4.4L18 9l-4.4-1.6Z"/><path d="m5 16-.8 2.2L2 19l2.2.8L5 22l.8-2.2L8 19l-2.2-.8Z"/></>,
    copy: <><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></>,
    power: <><path d="M12 2v10"/><path d="M18.4 6.6a8 8 0 1 1-12.8 0"/></>,
    plus: <><path d="M12 5v14M5 12h14"/></>,
    history: <><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/></>,
    up: <><path d="M7 10v10H3V10h4ZM7 18c4 2 7 2 11 1l2-7a2 2 0 0 0-2-2h-4l1-4c.2-2-2-3-3-1l-5 7"/></>,
    down: <><path d="M7 14V4H3v10h4ZM7 6c4-2 7-2 11-1l2 7a2 2 0 0 1-2 2h-4l1 4c.2 2-2 3-3 1l-5-7"/></>,
  }
  return <svg viewBox="0 0 24 24" aria-hidden="true">{paths[name]}</svg>
}

function FormattedMessage({ text }) {
  const parts = text.split(/(```[\s\S]*?```)/g)
  return parts.map((part, index) => {
    if (!part.startsWith('```')) return <span key={index}>{part}</span>
    const clean = part.replace(/^```[^\n]*\n?/, '').replace(/```$/, '')
    return (
      <div className="code-block" key={index}>
        <button onClick={() => navigator.clipboard?.writeText(clean)} title="Copier le code">
          <Icon name="copy" /> Copier
        </button>
        <pre><code>{clean}</code></pre>
      </div>
    )
  })
}

function App() {
  const [status, setStatus] = useState(null)
  const [route, setRoute] = useState('auto')
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [stopping, setStopping] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [conversations, setConversations] = useState([])
  const [sessionId, setSessionId] = useState(() => sessionStorage.getItem('atlas-session') || '')
  const [messages, setMessages] = useState([WELCOME])
  const endRef = useRef(null)
  const textareaRef = useRef(null)

  useEffect(() => {
    fetch('/api/status').then((response) => response.json()).then(setStatus).catch(() => setStatus({ ready: false }))
    refreshConversations()
    if (sessionId) loadConversation(sessionId)
    // Restore once from browser storage; later conversation changes are explicit actions.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (messages.length > 1 || busy) endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, busy])

  async function request(path, body, method = 'POST') {
    const response = await fetch(path, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(data.detail || 'La requête a échoué.')
    return data
  }

  async function refreshConversations() {
    try {
      const data = await request('/api/conversations', null, 'GET')
      setConversations(data.conversations)
    } catch { /* The chat remains usable if history cannot be listed. */ }
  }

  async function loadConversation(identifier) {
    try {
      const data = await request(`/api/conversations/${encodeURIComponent(identifier)}`, null, 'GET')
      setSessionId(data.id)
      sessionStorage.setItem('atlas-session', data.id)
      setMessages(data.messages.length ? data.messages.map((item) => ({
        id: item.id, role: item.role, text: item.content, domain: item.domain, feedback: item.feedback,
      })) : [WELCOME])
      setPending(false)
      setHistoryOpen(false)
    } catch {
      newConversation()
    }
  }

  function newConversation() {
    sessionStorage.removeItem('atlas-session')
    setSessionId('')
    setMessages([WELCOME])
    setPending(false)
    setError('')
    setHistoryOpen(false)
  }

  async function send(message = input, forcedRoute = route) {
    const clean = message.trim()
    if (!clean || busy || pending) return
    setInput('')
    setError('')
    setBusy(true)
    setMessages((current) => [...current, { role: 'user', text: clean }])
    try {
      const data = await request('/api/chat', { message: clean, session_id: sessionId || null, domain: forcedRoute })
      setSessionId(data.session_id)
      sessionStorage.setItem('atlas-session', data.session_id)
      setPending(data.confirmation_required)
      setMessages((current) => [...current, {
        id: data.assistant_message_id, role: 'assistant', text: data.answer, domain: data.domain, confidence: data.confidence,
        confirmation: data.confirmation_required, tool: data.pending_tool,
      }])
      refreshConversations()
    } catch (exception) {
      setError(exception.message)
    } finally {
      setBusy(false)
      textareaRef.current?.focus()
    }
  }

  async function confirm(approved) {
    if (!sessionId || busy) return
    setBusy(true)
    setError('')
    try {
      const data = await request('/api/confirm', { session_id: sessionId, approved })
      setPending(false)
      setMessages((current) => [...current, { id: data.assistant_message_id, role: 'assistant', text: data.answer, domain: data.domain }])
      refreshConversations()
    } catch (exception) {
      setError(exception.message)
    } finally {
      setBusy(false)
    }
  }

  async function clearConversation() {
    if (sessionId) await request(`/api/sessions/${encodeURIComponent(sessionId)}`, null, 'DELETE').catch(() => {})
    sessionStorage.removeItem('atlas-session')
    setSessionId('')
    setPending(false)
    setError('')
    setMessages([{ ...WELCOME, text: 'Conversation effacée. Nous repartons de zéro.' }])
    refreshConversations()
  }

  async function rateMessage(message, rating) {
    if (!sessionId || !message.id) return
    let preferred = ''
    if (rating === 'negative') {
      preferred = window.prompt('Facultatif : quelle réponse aurait été meilleure ?', '') || ''
    }
    try {
      const data = await request(`/api/conversations/${encodeURIComponent(sessionId)}/feedback`, {
        message_id: message.id, rating, preferred_response: preferred,
      })
      setMessages((current) => current.map((item) => item.id === message.id ? { ...item, feedback: data.feedback } : item))
    } catch (exception) {
      setError(exception.message)
    }
  }

  async function prepareFineTuning() {
    try {
      const data = await request('/api/fine-tuning/prepare', {})
      window.alert(`${data.examples} exemple(s) validé(s) préparé(s) pour l’amélioration du modèle.`)
    } catch (exception) {
      setError(exception.message)
    }
  }

  async function stopAtlas() {
    if (!window.confirm('Arrêter complètement Atlas et le serveur de modèles ?')) return
    setStopping(true)
    setError('')
    try {
      await request('/api/shutdown', { confirm: true })
      setStatus({ ready: false })
      setMessages((current) => [...current, {
        role: 'assistant',
        text: 'Atlas est arrêté. Vous pouvez fermer cet onglet.',
        domain: 'general',
      }])
    } catch (exception) {
      setStopping(false)
      setError(exception.message)
    }
  }

  function keyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      send()
    }
  }

  return (
    <main className="app-shell">
      <header>
        <div className="brand">
          <div className="brand-mark"><span /></div>
          <div><strong>ATLAS</strong><small>Assistant local</small></div>
        </div>
        <div className="header-actions">
          <div className={`status ${status?.ready ? 'online' : 'offline'}`}>
            <span />{status?.ready ? 'Modèles prêts' : 'Serveur modèle arrêté'}
          </div>
          <button className="icon-button" onClick={() => setHistoryOpen((value) => !value)} title="Historique des conversations">
            <Icon name="history" />
          </button>
          <button className="icon-button" onClick={clearConversation} title="Effacer la conversation">
            <Icon name="trash" />
          </button>
          <button className="icon-button stop-button" onClick={stopAtlas} disabled={stopping} title="Arrêter Atlas">
            <Icon name="power" />
          </button>
        </div>
      </header>

      <aside className={`history-panel ${historyOpen ? 'open' : ''}`}>
        <div className="history-heading">
          <div><strong>Conversations</strong><small>Stockées uniquement sur cet appareil</small></div>
          <button onClick={newConversation}><Icon name="plus" /> Nouveau</button>
        </div>
        <div className="history-list">
          {conversations.map((conversation) => (
            <button key={conversation.id} className={conversation.id === sessionId ? 'active' : ''} onClick={() => loadConversation(conversation.id)}>
              <strong>{conversation.title}</strong>
              <small>{conversation.message_count} messages</small>
            </button>
          ))}
          {!conversations.length && <p>Aucune conversation enregistrée.</p>}
        </div>
        <button className="tuning-button" onClick={prepareFineTuning}>Préparer les exemples validés</button>
      </aside>

      <section className="conversation" aria-live="polite">
        <div className="intro">
          <div className="eyebrow"><Icon name="shield" /> Privé · local · adaptatif</div>
          <h1>Une conversation,<br/><em>plusieurs expertises.</em></h1>
          <p>Atlas choisit le modèle adapté à votre demande. Vous pouvez aussi fixer le domaine manuellement.</p>
        </div>

        {messages.length === 1 && (
          <div className="starters">
            {STARTER_MESSAGES.map(([domain, text]) => (
              <button key={domain} onClick={() => { setRoute(domain); send(text, domain) }}>
                <span>{domain === 'general' ? 'Général' : domain === 'code' ? 'Code' : 'Maths'}</span>{text}
              </button>
            ))}
          </div>
        )}

        <div className="messages">
          {messages.map((message, index) => (
            <article className={`message ${message.role}`} key={`${message.role}-${index}`}>
              <div className="avatar">{message.role === 'assistant' ? <Icon name="spark" /> : 'V'}</div>
              <div className="message-body">
                <div className="message-meta">
                  <strong>{message.role === 'assistant' ? 'Atlas' : 'Vous'}</strong>
                  {message.domain && <span className={`route-tag ${message.domain}`}>{message.domain}</span>}
                </div>
                <div className="message-text"><FormattedMessage text={message.text} /></div>
                {message.role === 'assistant' && message.id && !message.confirmation && (
                  <div className="feedback-actions">
                    <span>Cette réponse vous aide ?</span>
                    <button className={message.feedback?.rating === 'positive' ? 'selected' : ''} onClick={() => rateMessage(message, 'positive')} title="Réponse utile"><Icon name="up" /></button>
                    <button className={message.feedback?.rating === 'negative' ? 'selected' : ''} onClick={() => rateMessage(message, 'negative')} title="Réponse à corriger"><Icon name="down" /></button>
                  </div>
                )}
                {message.confirmation && (
                  <div className="confirmation">
                    <p>L’outil <code>{message.tool}</code> veut modifier vos données.</p>
                    <button className="approve" onClick={() => confirm(true)}>Confirmer</button>
                    <button onClick={() => confirm(false)}>Annuler</button>
                  </div>
                )}
              </div>
            </article>
          ))}
          {busy && <div className="thinking"><span/><span/><span/> Atlas réfléchit</div>}
          {error && <div className="error"><strong>Impossible de répondre.</strong> {error}</div>}
          {!status?.ready && status && (
            <div className="notice">Démarrez d’abord <code>atlas-model-server --profile auto</code>, puis rechargez cette page.</div>
          )}
          <div ref={endRef} />
        </div>
      </section>

      <footer>
        <div className="composer">
          <div className="route-picker" aria-label="Choix du modèle">
            {ROUTES.map(([value, label]) => (
              <button key={value} className={route === value ? 'active' : ''} onClick={() => setRoute(value)}>{label}</button>
            ))}
          </div>
          <div className="input-row">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={keyDown}
              placeholder={pending ? 'Confirmez ou annulez l’action en attente…' : 'Écrivez votre message…'}
              rows="1"
              maxLength="12000"
              disabled={busy || pending || stopping}
              aria-label="Message"
            />
            <button className="send" onClick={() => send()} disabled={!input.trim() || busy || pending || stopping} title="Envoyer">
              <Icon name="send" />
            </button>
          </div>
          <small>Entrée pour envoyer · Maj + Entrée pour une nouvelle ligne · historique local privé</small>
        </div>
      </footer>
    </main>
  )
}

export default App
