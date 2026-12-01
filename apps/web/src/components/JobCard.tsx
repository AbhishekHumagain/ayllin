import { ArrowUpRight } from "lucide-react";
import type { Job } from "../api";
import { External } from "./ui";
export function JobCard({ job, index }: { job: Job; index: number }) {
  return (
    <article className="job-card">
      <div className="job-index">{String(index + 1).padStart(2, "0")}</div>
      <div className="job-content">
        <div className="card-meta">
          <span>{job.sender.replace(/<.*>/, "").trim() || "Job alert"}</span>
          <span>{job.match_band}</span>
        </div>
        <h3>
          <External href={job.url}>{job.role_title || job.subject}</External>
        </h3>
        <p>
          {job.reasons[0] || "Review this email to learn more about the role."}
        </p>
        <div className="job-tags">
          <span>{job.relevance_score} overlap points</span>
          <span>
            {job.repeats > 1 ? `${job.repeats} related emails` : job.evidence}
          </span>
        </div>
        <details>
          <summary>Why this match?</summary>
          {job.reasons.map((reason) => (
            <p key={reason}>{reason}</p>
          ))}
          {job.gaps.map((gap) => (
            <p className="gap" key={gap}>
              {gap}
            </p>
          ))}
        </details>
      </div>
      <External className="icon-link" href={job.url}>
        <ArrowUpRight size={20} />
        <span className="sr-only">Open job email</span>
      </External>
    </article>
  );
}
