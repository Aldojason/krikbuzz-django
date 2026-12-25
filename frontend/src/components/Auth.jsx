import { useState } from 'react';
import { api } from '../api.js';
import { TopBar } from '../ui.jsx';

export default function Auth({ onLogin }) {
  const [signup, setSignup] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    try {
      onLogin(await api(`/auth/${signup ? 'signup' : 'login'}`, { body: Object.fromEntries(new FormData(event.target)) }));
    } catch (e) { setError(e.message); setBusy(false); }
  };
  const choose = (value) => { setSignup(value); setError(''); };

  return (
    <>
      <TopBar title="Account" />
      <div className="switch" role="group" aria-label="Sign up or log in">
        <button type="button" aria-pressed={signup} onClick={() => choose(true)}>Sign Up</button>
        <button type="button" aria-pressed={!signup} onClick={() => choose(false)}>Log In</button>
      </div>
      <form className="auth" noValidate onSubmit={submit}>
        <h2>{signup ? 'Create Your Account' : 'Welcome back'}</h2>
        <p className="muted">{signup ? 'Join the Krikbuzz community!' : 'Log in to predict and chat.'}</p>
        {signup && <label><span className="sr">Full name</span><input name="name" placeholder="Full Name" autoComplete="nickname" maxLength={40} /></label>}
        <label><span className="sr">Email address</span><input name="email" type="email" placeholder="Email Address" autoComplete="email" /></label>
        <label><span className="sr">Password</span><input name="password" type="password" placeholder="Password" autoComplete={signup ? 'new-password' : 'current-password'} /></label>
        <p className="msg bad" role="alert">{error}</p>
        <button type="submit" className="primary wide" disabled={busy}>{signup ? 'Sign Up' : 'Log In'}</button>
      </form>
    </>
  );
}
