const form = document.getElementById('login-form');
form.addEventListener('submit', async event => {
  event.preventDefault();
  const button = document.getElementById('submit');
  const status = document.getElementById('login-status');
  button.disabled = true; status.textContent = 'Signing in…';
  try {
    const response = await fetch('/api/login', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({username: form.username.value.trim(), password: form.password.value}),
      signal: AbortSignal.timeout(10000)
    });
    if (response.ok) { location.assign('/'); return; }
    status.textContent = response.status === 401 ? 'Incorrect username or password. Use the password from your local password file.' : 'Sign-in failed. Please try again.';
  } catch { status.textContent = 'Cannot reach Lumi. Check that the demo is running and try again.'; }
  button.disabled = false;
});
