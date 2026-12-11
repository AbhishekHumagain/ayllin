import { useState } from "react";
import { downloadNetryxa } from "../api";

export function NetryxaDownload() {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [downloaded, setDownloaded] = useState("");

  async function download() {
    const projectName = name.trim();
    setError("");
    setDownloaded("");
    if (!/^[A-Z][A-Za-z0-9]{1,49}$/.test(projectName)) {
      setError(
        "Use 2–50 letters or digits, starting with an uppercase letter, such as MyProject.",
      );
      return;
    }
    setBusy(true);
    try {
      const archive = await downloadNetryxa(projectName);
      const url = URL.createObjectURL(archive);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${projectName}.zip`;
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(URL.revokeObjectURL.bind(URL, url), 1000);
      setDownloaded(projectName);
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="netryxa-download"
      onSubmit={(event) => {
        event.preventDefault();
        if (!busy) void download();
      }}
    >
      <label htmlFor="netryxa-name">Project name</label>
      <input
        id="netryxa-name"
        autoFocus
        value={name}
        onChange={(event) => {
          setName(event.target.value);
          setError("");
          setDownloaded("");
        }}
        placeholder="MyProject"
        autoComplete="off"
        minLength={2}
        maxLength={50}
        required
        disabled={busy}
        aria-describedby="netryxa-name-help"
      />
      <p id="netryxa-name-help">
        Use 2–50 letters or digits, starting with an uppercase letter. The
        solution, projects, namespaces and configuration will use this name.
      </p>
      {name.trim() && (
        <p className="netryxa-preview">
          Download: <strong>{name.trim()}.zip</strong>
        </p>
      )}
      <button className="primary" type="submit" disabled={busy || !name.trim()}>
        {busy ? "Preparing your project…" : "Download project ZIP"}
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {downloaded && (
        <p role="status">Your download is ready: {downloaded}.zip.</p>
      )}
    </form>
  );
}
