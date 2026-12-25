import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Avatar, Icon } from '../ui.jsx';

function ago(iso, now) {
  const minutes = Math.floor((now - new Date(iso).getTime()) / 60_000);
  return !(minutes >= 1) ? 'now' : minutes < 60 ? `${minutes}m ago` : minutes < 1440 ? `${Math.floor(minutes / 60)}h ago` : `${Math.floor(minutes / 1440)}d ago`;
}

export default function Chat({ matchId, messages, addChat, session, call, needLogin }) {
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [now, setNow] = useState(Date.now());
  const [sending, setSending] = useState(false);
  const list = useRef(null);
  const atBottom = useRef(true);

  useLayoutEffect(() => { if (atBottom.current && list.current) list.current.scrollTop = list.current.scrollHeight; }, [messages]);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 30_000); return () => clearInterval(t); }, []);

  const send = async (event) => {
    event.preventDefault();
    if (!session) return needLogin();
    if (!text.trim() || sending) return;
    setSending(true);
    try {
      const { message } = await call(`/matches/${matchId}/chat`, { text: text.trim() });
      atBottom.current = true;
      addChat([message]);
      setText('');
      setError('');
    } catch (e) { setError(e.message); }
    finally { setSending(false); }
  };

  return (
    <div className="chatbox">
      <ul ref={list} className="chat" role="log" aria-label="Chat messages"
        onScroll={(e) => { const el = e.currentTarget; atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60; }}>
        <li className="system"><div className="bubble"><span className="tag">Moderator</span><p>Please keep the chat respectful 🙏</p></div></li>
        {messages.map((m) => (
          <li key={m.id} className={m.userId === session?.user.id ? 'mine' : ''}>
            <Avatar name={m.name} />
            <div className="bubble"><b>{m.name}</b> <small>{ago(m.createdAt, now)}</small><p>{m.text}</p></div>
          </li>
        ))}
      </ul>
      <p className="msg bad" role="status">{error}</p>
      <form className="composer" onSubmit={send}>
        <label className="sr" htmlFor="chat-text">Message</label>
        <input id="chat-text" maxLength={280} autoComplete="off" placeholder={sending ? 'Sending…' : 'Type a message…'} value={text} disabled={sending} onChange={(e) => setText(e.target.value)} />
        <span className="char-count" aria-label={`${text.length} of 280 characters`}>{text.length > 240 ? `${text.length}/280` : ''}</span>
        <button type="submit" className="round" aria-label={sending ? 'Sending message' : 'Send'} disabled={sending}><Icon name="send" /></button>
      </form>
    </div>
  );
}
