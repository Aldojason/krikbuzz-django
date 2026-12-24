import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';

export default function AuthDialog({ open, onClose, onLogin }) {
  const dialog = useRef(null);
  const [signup, setSignup] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open && !dialog.current.open) { setError(''); dialog.current.showModal(); }
    if (!open && dialog.current.open) dialog.current.close();
  }, [open]);

  const submit = async (event) => {
    event.preventDefault();
    const form = event.target;
    setBusy(true);
    try {
      onLogin(await api(`/auth/${signup ? 'signup' : 'login'}`, { body: Object.fromEntries(new FormData(form)) }));
      form.reset();
      onClose();
    } catch (e) { setError(e.message); }
    setBusy(false);
  };

  return (
    <dialog ref={dialog} aria-labelledby="auth-title" onClose={onClose}>
      <form noValidate onSubmit={submit}>
        <h2 id="auth-title">{signup ? 'Create account' : 'Log in'}</h2>
        {signup && <label>Name <input name="name" autoComplete="nickname" maxLength={40} /></label>}
        <label>Email <input name="email" type="email" autoComplete="email" /></label>
        <label>Password <input name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'} /></label>
        <p className="msg bad" role="alert">{error}</p>
        <button type="submit" disabled={busy}>{signup ? 'Create account' : 'Log in'}</button>
        <button type="button" className="link" onClick={() => { setSignup(!signup); setError(''); }}>
          {signup ? 'Have an account? Log in' : 'New here? Create an account'}
        </button>
        <button type="button" className="link" onClick={onClose}>Keep watching</button>
      </form>
    </dialog>
  );
}
