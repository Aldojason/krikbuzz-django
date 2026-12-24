import { useRef, useState } from 'react';

const SUGGESTIONS = ['Who is the top scorer?', 'What is the score?', 'How many runs came in the last over?', 'Who has taken the most wickets?'];
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

export default function Ask({ matchId, session, call, needLogin }) {
  const [question, setQuestion] = useState('');
  const [answers, setAnswers] = useState([]);
  const [listening, setListening] = useState(false);
  const nextId = useRef(0);

  const ask = async (q, spoken = false) => {
    if (!session) return needLogin();
    const id = nextId.current++;
    setAnswers((list) => [{ id, q, a: 'Checking the scorecard…' }, ...list].slice(0, 20));
    const finish = (a) => setAnswers((list) => list.map((x) => (x.id === id ? { ...x, a } : x)));
    try {
      const { answer } = await call(`/matches/${matchId}/ask`, { question: q });
      finish(answer);
      if (spoken && window.speechSynthesis) speechSynthesis.speak(new SpeechSynthesisUtterance(answer));
    } catch (e) { finish(e.message); }
  };

  const listen = () => {
    if (!session) return needLogin();
    const rec = new Recognition();
    rec.lang = 'en-IN';
    rec.onresult = (e) => ask(e.results[0][0].transcript, true);
    rec.onerror = () => setAnswers((list) => [{ id: nextId.current++, q: 'Voice', a: "Couldn't hear that. Check microphone permission or type the question." }, ...list]);
    rec.onend = () => setListening(false);
    setListening(true);
    rec.start();
  };

  return (
    <>
      <h2>Ask the match</h2>
      <p className="muted">Answers come from this game's ball-by-ball record.</p>
      <div className="chips">{SUGGESTIONS.map((s) => <button key={s} type="button" onClick={() => ask(s)}>{s}</button>)}</div>
      <form className="composer" onSubmit={(e) => { e.preventDefault(); if (!question.trim()) return; ask(question.trim()); if (session) setQuestion(''); }}>
        <label className="sr" htmlFor="ask-text">Your question</label>
        <input id="ask-text" maxLength={300} autoComplete="off" placeholder="How many sixes so far?" value={question} onChange={(e) => setQuestion(e.target.value)} />
        {Recognition && <button type="button" aria-label="Ask by voice" disabled={listening} onClick={listen}>🎤</button>}
        <button type="submit">Ask</button>
      </form>
      <ul className="answers" aria-live="polite">
        {answers.map((x) => <li key={x.id}><p className="q">{x.q}</p><p>{x.a}</p></li>)}
      </ul>
    </>
  );
}
