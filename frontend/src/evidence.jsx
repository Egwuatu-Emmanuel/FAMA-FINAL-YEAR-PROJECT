import React, {useEffect, useState} from 'react';

export function GuideStatus() {
  const [attempt, setAttempt] = useState(0);
  const [summary, setSummary] = useState('Checking guide…');
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      setSummary('Checking guide…');
      try {
        const response = await fetch('/api/day3/guide-status', {
          signal:controller.signal, cache:'no-store'
        });
        if (!response.ok) throw Error('Status unavailable');
        const data = await response.json();
        if (!data.ready || !Number.isInteger(data.page_count) ||
            !Number.isInteger(data.passage_count) || !['approved','pending'].includes(data.review_status))
          throw Error('Unexpected status');
        if (!controller.signal.aborted) setSummary(
          data.version + ' · ' + data.page_count + ' pages · ' + data.passage_count +
          ' passages · ' + (data.review_status === 'pending' ? 'Pending review' : 'Approved'));
      } catch {
        if (!controller.signal.aborted) setSummary('Guide status unavailable. Check the API and PDF import.');
      }
    }
    load();
    return () => controller.abort();
  }, [attempt]);
  return <div className="guide-info">
    <span role="status">{summary}</span>
    <button type="button" onClick={() => setAttempt(n => n + 1)}>Refresh status</button>
  </div>;
}

export function matchesCitation(data, id, source, text) {
  if (!data || data.center_id !== id || data.source_id !== source.source_id ||
      data.version !== source.version || data.printed_page !== source.printed_page ||
      data.review_status !== source.review_status || data.section !== source.section ||
      data.pdf_page !== source.pdf_page || !Array.isArray(data.items) ||
      data.items.length < 1 || data.items.length > 3) return false;
  const center = data.items.filter(item => item?.position === 'match');
  return center.length === 1 && center[0].id === id && center[0].text === text &&
    data.items.every(item => item && typeof item.text === 'string' &&
      typeof item.id === 'string' && ['before','match','after'].includes(item.position));
}

export function Nearby({id, source, text}) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState(null);
  const [problem, setProblem] = useState('');
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    async function fetchWindow() {
      try {
        const response = await fetch('/api/day6/context/' + encodeURIComponent(id), {
          signal:controller.signal, cache:'no-store'
        });
        if (!response.ok) throw Error('No context');
        const data = await response.json();
        if (!matchesCitation(data, id, source, text)) throw Error('Source changed');
        if (!controller.signal.aborted) setItems(data.items);
      } catch {
        if (!controller.signal.aborted) setProblem(
          'Could not verify this passage. Check the source PDF or retry the search.');
      }
    }
    fetchWindow();
    return () => controller.abort();
  }, [open, id, source, text]);
  return <div className="nearby">
    <button type="button" aria-expanded={open} onClick={() => {
      setItems(null); setProblem(''); setOpen(!open);
    }}>{open ? 'Hide context' : 'Read nearby sentences'}</button>
    {open && <section aria-live="polite" aria-label="Passage context">
      {problem ? <p>{problem}</p> : !items ? <p>Loading context…</p> : <>
        {items.length === 1 && <p>No other sentence in this section on the same page.</p>}
        {items.map(item => <p key={item.id} className={'line-' + item.position}>
          <strong>{{before:'Before',match:'Matched passage',after:'After'}[item.position]}</strong>
          {item.text}
        </p>)}
      </>}
    </section>}
  </div>;
}
