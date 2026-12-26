import React, { useState } from 'react';
import { createRoot } from 'react-dom/client';
import './day1.css';
import { GuideStatus, Nearby } from './evidence.jsx';

const guides = {
  practice: {label: 'Practice notebook', url: '/api/retrieve', mode: 'practice',
             sample: 'What is on the harvest label?'},
  maize: {label: 'IITA maize guide · review', url: '/api/day2/retrieve', mode: 'iita_review',
          sample: 'What colour does the maize silk turn when fresh maize is ready to harvest?'}
};

const examples = [
  ['Row spacing', 'How far apart should I plant maize rows?'],
  ['Storage pests', 'Which storage pests damage maize?'],
  ['Rainfall', 'What rainfall range is adequate for maize?'],
];

const notes = {
  unsupported_crop: 'This guide covers maize only. Please ask about maize.',
  price_lookup_outside_guide: 'The guide has no live market prices. Try a maize production question.'
};

function PassageSearch() {
  const [selection, setSelection] = useState('practice');
  const [question, setQuestion] = useState(guides.practice.sample);
  const [matches, setMatches] = useState([]);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const guide = guides[selection];

  function clearResults() {
    setMessage('');
    setMatches([]);
  }

  function selectGuide(event) {
    const key = event.target.value;
    setSelection(key);
    setQuestion(guides[key].sample);
    clearResults();
  }

  async function submit(event) {
    event.preventDefault();
    if (!question.trim() || busy) return;
    setBusy(true);
    setMatches([]);
    setMessage('Searching…');
    try {
      const response = await fetch(guide.url, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({question: question.trim(), channel: 'web', language: 'en'})
      });
      if (response.status === 404 || response.status === 405) {
        setMessage('Search route missing. Check the backend branch and restart the server.');
        return;
      }
      if (response.status === 503) {
        setMessage('Guide unavailable. Ask the team lead to check the local PDF import.');
        return;
      }
      if (!response.ok) throw new Error('Request failed');
      const data = await response.json();
      if (data.mode !== guide.mode || !Array.isArray(data.matches)) throw new Error('Unexpected response');
      setMatches(data.matches);
      setMessage(data.matches.length ? 'Matching passages'
        : notes[data.reason] || 'No matching passage in this source.');
    } catch {
      setMessage('Could not reach the search service. Check the backend and try again.');
    } finally {
      setBusy(false);
    }
  }

  return <main>
    <header><span className="brand">FAMA</span><span>Farmer Advisory and Market Assistant</span></header>
    <h1>Search a farming guide</h1>
    <form onSubmit={submit}>
      <label htmlFor="guide">Source</label>
      <select id="guide" onChange={selectGuide} value={selection} disabled={busy}>
        {Object.entries(guides).map(([key, item]) =>
          <option key={key} value={key}>{item.label}</option>)}
      </select>
      <p className="intro">{selection === 'maize'
        ? 'For team review. Check each passage on the cited PDF page.'
        : 'This notebook contains fictional entries for testing.'}</p>
      {selection === 'maize' && <>
        <GuideStatus />
        <div className="examples" role="group" aria-label="Example questions">
          {examples.map(([title, text]) => <button key={title} type="button"
            disabled={busy} onClick={() => {setQuestion(text); clearResults();}}>
            {title}
          </button>)}
        </div>
      </>}
      <label htmlFor="question">Your question</label>
      <textarea id="question" required maxLength={500} rows="3" value={question}
        onChange={event => {
          setQuestion(event.target.value);
          clearResults();
        }} disabled={busy} />
      <div className="actions">
        <button type="submit" disabled={busy || !question.trim()}>{busy ? 'Searching…'
          : selection === 'maize' ? 'Search maize guide' : 'Find passages'}</button>
        <button className="sample" type="button" disabled={busy} onClick={() => {
          setQuestion(guide.sample);
          clearResults();
        }}>{selection === 'maize' ? 'Try the silk question' : 'Restore example'}</button>
      </div>
    </form>
    <p className={matches.length ? "status" : "status info"} role="status">{message}</p>
    {matches.map(({chunk_id, heading, text, source}) => <article key={chunk_id}>
      <h2>{heading}</h2><p>{text}</p>
      {selection === 'maize' ? <>
        <p className="citation">{source.title} · {source.publisher} · {source.version}</p>
        <a href={source.url + '&view=FitH'} target="_blank" rel="noreferrer">
          Open printed page {source.printed_page} (PDF page {source.pdf_page})
        </a>
        <Nearby id={chunk_id} source={source} text={text} />
        <details><summary>Page help</summary>
          If the viewer opens on the cover, go to PDF page {source.pdf_page}.
          Check the number printed on the page is {source.printed_page}. Choose Fit to width if needed.
        </details>
      </> : <a href={source.url}>Open source · {source.title} / {source.section}</a>}
    </article>)}
  </main>;
}

createRoot(document.getElementById('root')).render(<PassageSearch />);
