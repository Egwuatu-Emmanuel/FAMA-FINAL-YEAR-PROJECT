import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';
import './day1.css';

function PassageSearch() {
  const [question, setQuestion] = useState('What is on the harvest label?');
  const [matches, setMatches] = useState([]);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (!question.trim() || busy) return;
    setBusy(true);
    setMatches([]);
    setMessage('Searching…');
    try {
      const response = await fetch('/api/retrieve', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: question.trim(), channel: 'web', language: 'en' })
      });
      if (!response.ok) throw new Error('API error');
      const data = await response.json();
      setMatches(data.matches);
      setMessage(data.matches.length ? 'Matching passages' : 'No matching passage in the practice notebook.');
    } catch {
      setMessage('Could not reach the search service. Start the FAMA backend and try again.');
    } finally {
      setBusy(false);
    }
  }

  return <main>
    <header><span className="brand">FAMA</span><span>Farmer Advisory and Market Assistant</span></header>
    <h1>Search the practice notebook</h1>
    <p className="intro">Day 1 uses fictional notebook entries to test how a farmer finds and checks a source.</p>
    <form onSubmit={submit}>
      <label htmlFor="question">Your question</label>
      <textarea id="question" required maxLength={500} rows="2" value={question}
        onChange={e => setQuestion(e.target.value)} disabled={busy} />
      <button disabled={busy || !question.trim()}>Find passages</button>
    </form>
    <p role="status">{message}</p>
    {matches.map(item => <article key={item.chunk_id}>
      <h2>{item.heading}</h2><p>{item.text}</p>
      <a href={item.source.url}>Open source · {item.source.title} / {item.source.section}</a>
    </article>)}
  </main>;
}

createRoot(document.getElementById('root')).render(<PassageSearch />);
