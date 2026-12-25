import { useEffect, useRef, useState } from 'react';
import { Icon, Robot, TopBar } from '../ui.jsx';

const SUGGESTIONS = ['Who is the top scorer?', "What's the run rate?", 'How many runs came in the last over?', 'Who has taken the most wickets?'];
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

export default function Ask({ matchId, session, call, needLogin, answers, setAnswers }) {
  const [question, setQuestion] = useState('');
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  useEffect(() => { if (answers.length) end.current?.scrollIntoView({ block: 'nearest' }); }, [answers]);

  const ask = async (q, spoken = false) => {
    if (!session) return needLogin();
    if (busy) return;
    setBusy(true);
    const id = `${Date.now()}-${Math.random()}`;
    setAnswers((list) => [...list, { id, q, a: 'Checking the scorecard…' }].slice(-20));
    const finish = (a) => setAnswers((list) => list.map((x) => (x.id === id ? { ...x, a } : x)));
    try {
      const { answer } = await call(`/matches/${matchId}/ask`, { question: q });
      finish(answer);
      if (spoken && window.speechSynthesis) speechSynthesis.speak(new SpeechSynthesisUtterance(answer));
    } catch (e) { finish(e.message); }
    finally { setBusy(false); }
  };

  const listen = () => {
    if (!session) return needLogin();
    const rec = new Recognition();
    rec.lang = 'en-IN';
    rec.onresult = (e) => ask(e.results[0][0].transcript, true);
    rec.onerror = () => setAnswers((list) => [...list, { id: `${Date.now()}`, q: 'Voice', a: "Couldn't hear that. Check microphone permission or type the question." }]);
    rec.onend = () => setListening(false);
    setListening(true);
    rec.start();
  };

  return (
    <>
      <TopBar title="Ask the Match" />
      <div className="assistant">
        <Robot />
        <h2>Your cricket AI assistant</h2>
        <p className="muted">Answers come from this match's ball-by-ball record.</p>
      </div>
      <div className="chips">{SUGGESTIONS.map((s) => <button key={s} type="button" disabled={busy} onClick={() => ask(s)}>{s}</button>)}</div>
      <ul className="talk" aria-live="polite">
        {answers.map((x) => (
          <li key={x.id}>
            <p className="q">{x.q}</p>
            <div className="a"><span className="gold" aria-hidden="true">★</span><p>{x.a}</p></div>
          </li>
        ))}
        <li ref={end} />
      </ul>
      <form className="composer docked" onSubmit={(e) => { e.preventDefault(); if (!question.trim()) return; ask(question.trim()); if (session) setQuestion(''); }}>
        <label className="sr" htmlFor="ask-text">Your question</label>
        <input id="ask-text" maxLength={300} autoComplete="off" placeholder={busy ? 'Waiting for the match AI…' : 'Ask a question…'} value={question} disabled={busy} onChange={(e) => setQuestion(e.target.value)} />
        {Recognition && <button type="button" className="round ghost" aria-label="Ask by voice" disabled={listening || busy} onClick={listen}><Icon name="mic" /></button>}
        <button type="submit" className="round" aria-label={busy ? 'Question in progress' : 'Ask'} disabled={busy}><Icon name="send" /></button>
      </form>
      {busy && <p className="assistant-status" role="status">Checking stored match data…</p>}
    </>
  );
}
