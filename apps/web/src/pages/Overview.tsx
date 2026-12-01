import {
  AudioLines,
  ArrowUpRight,
  Mail,
  BriefcaseBusiness,
  CalendarDays,
  Bell,
  FileText,
  ArrowDown,
  Link2,
} from "lucide-react";
import { date, type Dashboard } from "../api";
import { Label, Empty, External } from "../components/ui";
import { JobCard } from "../components/JobCard";
import { sourceNames, type Page } from "../navigation";
export function Overview({
  data,
  navigate,
}: {
  data: Dashboard;
  navigate: (page: Page) => void;
}) {
  return (
    <>
      <section className="hero">
        <div>
          <Label>A CLEARER VIEW OF YOUR DAY</Label>
          <h1>
            Everything in its place<span>.</span>
          </h1>
          <p>Your priorities, opportunities and next steps. All together.</p>
        </div>
        <button className="secondary" onClick={() => navigate("/voice")}>
          <AudioLines size={19} />
          Ask Ayllin
          <ArrowUpRight size={16} />
        </button>
      </section>
      <section className="metrics" aria-label="Workspace summary">
        {[
          {
            icon: Mail,
            label: "Vacancy emails",
            value: data.job_count,
            note: `${data.job_groups} grouped conversations`,
          },
          {
            icon: BriefcaseBusiness,
            label: "Top match",
            value: data.jobs[0]?.relevance_score ?? "—",
            note: "Resume overlap points · not a probability",
          },
          {
            icon: CalendarDays,
            label: "Upcoming deadlines",
            value: data.deadline_count,
            note: "Due within the next 7 days",
          },
          {
            icon: Bell,
            label: "Job email alerts",
            value: data.notifications.enabled ? "On" : "Off",
            note: "Gmail checks every 3 hours",
          },
        ].map(({ icon: Icon, label, value, note }) => (
          <article className="metric" key={label}>
            <div>
              <span>{label}</span>
              <Icon size={18} />
            </div>
            <strong>{value}</strong>
            <small>{note}</small>
          </article>
        ))}
      </section>
      <div className="columns">
        <div className="main-column">
          <section className="panel priority-panel">
            <div className="section-heading">
              <div>
                <Label>START HERE</Label>
                <h2>Your next moves</h2>
              </div>
              <span className="soft-badge">
                {data.priorities.length} priorities
              </span>
            </div>
            {data.priorities.length ? (
              data.priorities.map((p, index) => (
                <div className="priority" key={`${p.category}-${p.title}`}>
                  <span
                    className={`priority-number ${p.urgency === "Overdue" ? "urgent" : ""}`}
                  >
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div>
                    <span className="category">{p.category}</span>
                    <h3>
                      <External href={p.url}>{p.title}</External>
                    </h3>
                    <p>{p.reason}</p>
                  </div>
                  <span className="priority-badge">{p.urgency}</span>
                </div>
              ))
            ) : (
              <Empty>No pending priorities in your connected data.</Empty>
            )}
          </section>
          <section className="panel">
            <div className="section-heading">
              <div>
                <Label>OPPORTUNITIES FOR YOU</Label>
                <h2>A closer match</h2>
              </div>
              <button
                className="text-button"
                onClick={() => navigate("/job-emails")}
              >
                View all
                <ArrowUpRight size={15} />
              </button>
            </div>
            <p className="section-description">
              Ranked against your saved resume. Review each role’s requirements.
            </p>
            {data.jobs.length ? (
              data.jobs
                .slice(0, 3)
                .map((job, index) => (
                  <JobCard key={job.id} job={job} index={index} />
                ))
            ) : (
              <Empty>
                No vacancy emails imported yet. Connect Gmail to get started.
              </Empty>
            )}
          </section>
        </div>
        <div className="side-column">
          <section className="resume-panel">
            <div className="section-heading">
              <span className="round-icon">
                <FileText size={21} />
              </span>
              <Label>YOUR FOUNDATION</Label>
            </div>
            <h2>
              A profile with
              <br />a point of view.
            </h2>
            <p>{data.resume.summary}</p>
            <div className="skills">
              {data.resume.skills.slice(0, 8).map((skill) => (
                <span key={skill}>{skill}</span>
              ))}
            </div>
            {data.resume.documents.map((doc) => (
              <External
                key={doc.url}
                href={doc.available ? doc.url : undefined}
                className="resume-document"
              >
                <FileText size={15} />
                <span>{doc.name}</span>
                <ArrowDown size={15} />
              </External>
            ))}
          </section>
          <section className="panel sources-panel">
            <div className="section-heading">
              <h2>In the loop</h2>
              <Link2 size={18} />
            </div>
            {data.sources.map((source) => (
              <div className="source-row" key={source.provider}>
                <span className="source-initial">
                  {sourceNames[source.provider]?.[0]}
                </span>
                <div>
                  <strong>{sourceNames[source.provider]}</strong>
                  <small>
                    {source.state === "connected"
                      ? `Updated ${date(source.last_success)}`
                      : source.state.replaceAll("_", " ")}
                  </small>
                </div>
                <i
                  className={
                    source.state === "connected" && !source.stale
                      ? "status-dot"
                      : "status-dot muted"
                  }
                />
              </div>
            ))}
            <button
              className="text-button"
              onClick={() => navigate("/connections")}
            >
              Manage connections
              <ArrowUpRight size={15} />
            </button>
          </section>
          <section className="panel">
            <div className="section-heading">
              <h2>On the horizon</h2>
              <CalendarDays size={18} />
            </div>
            {data.timeline.length ? (
              data.timeline.slice(0, 4).map((item) => (
                <div
                  className="timeline-item"
                  key={`${item.kind}-${item.external_id}`}
                >
                  <small>{date(item.starts_at)}</small>
                  <strong>
                    <External href={item.source_url}>{item.title}</External>
                  </strong>
                  <p>{item.context}</p>
                </div>
              ))
            ) : (
              <Empty>
                Connected deadlines and calendar events will appear here.
              </Empty>
            )}
          </section>
          <div className="worker-note">
            <i
              className={
                data.worker_healthy ? "status-dot" : "status-dot muted"
              }
            />
            {data.worker_healthy
              ? "Background worker is online"
              : "Background worker needs attention"}
          </div>
        </div>
      </div>
    </>
  );
}
