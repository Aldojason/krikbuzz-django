import { useEffect, useLayoutEffect, useRef, useState } from 'react';

export default function Chat({ matchId, messages, addChat, session, call, needLogin, active }) {
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const list = useRef(null);
  const atBottom = useRef(true);

  useLayoutEffect(() => { if (atBottom.current && list.current) list.current.scrollTop = list.current.scrollHeight; }, [messages]);
  useEffect(() => { if (active) list.current.scrollTop = list.current.scrollHeight; }, [active]);

  const send = async (event) => {
    event.preventDefault();
    if (!session) return needLogin();
    if (!text.trim()) return;
    try {
      const { message } = await call(`/matches/${matchId}/chat`, { text: text.trim() });
      atBottom.current = true;
      addChat([message]);
      setText('');
      setError('');
    } catch (e) { setError(e.message); }
  };

  return (
    <>
      <h2 className="sr">Fan chat</h2>
      <ul ref={list} className="chat" role="log" aria-label="Chat messages"
        onScroll={(e) => { const el = e.currentTarget; atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60; }}>
        {!messages.length && <li className="placeholder">No messages yet. Start the conversation.</li>}
        {messages.map((m) => <li key={m.id}><b>{m.name}</b>{m.text}</li>)}
      </ul>
      <p className="msg bad" role="status">{error}</p>
      <form className="composer" onSubmit={send}>
        <label className="sr" htmlFor="chat-text">Message</label>
        <input id="chat-text" maxLength={280} autoComplete="off" placeholder="Say something about the match" value={text} onChange={(e) => setText(e.target.value)} />
        <button type="submit">Send</button>
      </form>
    </>
  );
}
