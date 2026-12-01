import { useState, useEffect } from "react";
import { api, type Jobs } from "../api";
import { Label, Empty } from "../components/ui";
import { JobCard } from "../components/JobCard";
export function JobPage({ onUnauthorized }: { onUnauthorized: () => void }) {
  const [jobs, setJobs] = useState<Jobs | null>(null);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  useEffect(() => {
    const c = new AbortController();
    api<Jobs>("/job-emails", { signal: c.signal })
      .then(setJobs)
      .catch((e) => {
        if (e.name === "AbortError") return;
        if (e.status === 401) onUnauthorized();
        else setError(e.message);
      });
    return () => c.abort();
  }, [onUnauthorized]);
  return (
    <>
      <section className="hero">
        <div>
          <Label>YOUR NEXT CHAPTER</Label>
          <h1>
            Opportunity, in focus<span>.</span>
          </h1>
          <p>Vacancy emails ordered by evidence of overlap with your resume.</p>
        </div>
      </section>
      <div className="panel">
        <div className="section-heading">
          <h2>
            {jobs ? `${jobs.group_count} grouped matches` : "Loading matches…"}
          </h2>
          <label className="search">
            <span className="sr-only">Filter job emails</span>
            <input
              placeholder="Filter by role or skill"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {jobs && (
          <>
            <p className="section-description">
              {jobs.email_count} emails · Newest repeated alerts kept · Scores
              are relevance heuristics
            </p>
            {jobs.emails
              .filter((job) =>
                `${job.subject} ${job.sender} ${job.reasons.join(" ")}`
                  .toLowerCase()
                  .includes(query.toLowerCase()),
              )
              .map((job, index) => (
                <JobCard key={job.id} job={job} index={index} />
              ))}
            {!jobs.emails.length && (
              <Empty>No vacancy emails have been imported.</Empty>
            )}
            <p className="fine-print">{jobs.note}</p>
          </>
        )}
      </div>
    </>
  );
}
