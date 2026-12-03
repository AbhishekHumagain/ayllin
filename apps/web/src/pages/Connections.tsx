import { useState } from "react";
import { Check, RefreshCw, Link2, ShieldCheck } from "lucide-react";
import { date, post, type Dashboard } from "../api";
import { Label, Empty } from "../components/ui";
import { sourceNames } from "../navigation";
export function Connections({
  data,
  reload,
}: {
  data: Dashboard;
  reload: () => void;
}) {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [token, setToken] = useState("");
  const [provider, setProvider] = useState("canvas");
  const [webhook, setWebhook] = useState("");
  async function action(id: string, path: string, body?: unknown) {
    setBusy(id);
    setError("");
    setMessage("");
    try {
      const result = await post<{ message?: string }>(path, body);
      setMessage(
        result.message || "Sync requested. The worker will import shortly.",
      );
      setToken("");
      setWebhook("");
      reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  return (
    <>
      <section className="hero">
        <div>
          <Label>CONNECTED, ON YOUR TERMS</Label>
          <h1>
            Your world, together<span>.</span>
          </h1>
          <p>
            Account access stays on your server. You control every connection.
          </p>
        </div>
      </section>
      {message && (
        <p className="success" role="status">
          <Check size={18} />
          {message}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="connection-grid">
        {data.sources.map((source) => (
          <section className="panel connection-card" key={source.provider}>
            <div className="section-heading">
              <h2>{sourceNames[source.provider]}</h2>
              <span className="soft-badge">
                {source.state.replaceAll("_", " ")}
              </span>
            </div>
            <p>
              {source.provider === "gmail"
                ? "Vacancy headers from the latest 50 inbox messages. Checks every 3 hours."
                : source.provider === "outlook"
                  ? "Email headers and calendar events, with delegated read-only access."
                  : source.provider === "canvas"
                    ? "Courses and assignment deadlines. Your school must allow API access."
                    : "Your basic name and member ID. Job alerts arrive separately by email."}
            </p>
            <small>Last successful import: {date(source.last_success)}</small>
            {source.error && <p className="error">{source.error}</p>}
            <button
              className="secondary"
              disabled={
                !!busy ||
                ["not_connected", "needs_reauth"].includes(source.state)
              }
              onClick={() =>
                action(source.provider, `/connections/${source.provider}/sync`)
              }
            >
              <RefreshCw size={15} />
              {busy === source.provider ? "Requesting…" : "Sync now"}
            </button>
          </section>
        ))}
      </div>
      <div className="columns equal">
        <section className="panel">
          <h2>Authorize an account</h2>
          <p>
            Connections belong to the server you are using. Accounts connected
            on your Mac do not automatically appear on the deployed server.
          </p>
          <Label>MOVE EXISTING GMAIL AND LINKEDIN CONNECTIONS</Label>
          <p>
            Stop the local worker, then run this from your updated Ayllin
            project on your Mac. Enter the cloud workspace password in the
            terminal.
          </p>
          <pre>
            uv run --frozen python -m ayllin.transfer --include-profile
            --source-worker-stopped
          </pre>
          <p className="fine-print">
            This transfers existing account access and your matching profile
            over HTTPS. Local imports are paused after success. Resume PDFs,
            past email snapshots and Discord settings are not transferred.
          </p>
          <p>For a new account, authorize locally first:</p>
          <Label>GMAIL</Label>
          <pre>
            uv run --frozen python -m ayllin.connect gmail --client-file
            /absolute/path/to/google-client.json
          </pre>
          <Label>OUTLOOK</Label>
          <pre>
            uv run --frozen python -m ayllin.connect outlook --client-id
            YOUR_CLIENT_ID
          </pre>
          <p className="fine-print">
            Google requires a Desktop OAuth client with Gmail API enabled and
            your address added as a test user while the app is testing. Outlook
            requires delegated Mail.ReadBasic and Calendars.ReadBasic. Your
            credentials remain in the private data directory.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void action("token", `/connections/${provider}`, { token });
            }}
          >
            <label htmlFor="provider">API token connection</label>
            <select
              id="provider"
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
            >
              <option value="canvas">Canvas</option>
              <option value="linkedin">LinkedIn</option>
            </select>
            <label htmlFor="token">Access token</label>
            <input
              id="token"
              autoComplete="off"
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              required
            />
            <small>
              For Canvas, ask your school administrator when token creation is
              disabled.
            </small>
            <button className="primary" disabled={!!busy}>
              Save on this server
              <Link2 size={16} />
            </button>
          </form>
        </section>
        <section className="panel">
          <div className="section-heading">
            <h2>Discord alerts</h2>
            <span className="soft-badge">
              {data.notifications.enabled ? "Enabled" : "Disabled"}
            </span>
          </div>
          <p>
            Receive a count when new vacancy emails arrive. Checks with no new
            results stay quiet.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void action("discord", "/notifications/discord", {
                webhook_url: webhook,
                enabled: true,
              });
            }}
          >
            <label htmlFor="webhook">Discord channel webhook</label>
            <input
              id="webhook"
              type="password"
              autoComplete="off"
              value={webhook}
              onChange={(e) => setWebhook(e.target.value)}
              required
              placeholder={
                data.notifications.configured
                  ? "Saved securely · enter to replace"
                  : "https://discord.com/api/webhooks/…"
              }
            />
            <button className="primary" disabled={!!busy}>
              Save webhook
              <ShieldCheck size={16} />
            </button>
          </form>
          <button
            className="text-button"
            disabled={!!busy || !data.notifications.enabled}
            onClick={() => action("disable", "/notifications/discord/disable")}
          >
            Disable alerts
          </button>
          <h3>Recent notifications</h3>
          {data.notifications.recent.length ? (
            data.notifications.recent.map((alert) => (
              <div className="notification-row" key={alert.id}>
                <div>
                  <strong>
                    {alert.new_count
                      ? `${alert.new_count} new vacancy emails`
                      : "Connection test"}
                  </strong>
                  <small>{date(alert.created_at)}</small>
                </div>
                <span>{alert.discord_state}</span>
              </div>
            ))
          ) : (
            <Empty>No notifications recorded yet.</Empty>
          )}
        </section>
      </div>
    </>
  );
}
