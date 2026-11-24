import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { enquiryStats } from "../api";
import { formatDay, pillClass } from "../format";

export function DashboardPage() {
  const stats = useQuery({ queryKey: ["stats"], queryFn: enquiryStats });
  if (stats.isLoading) return <p className="muted">Loading the desk numbers…</p>;
  if (stats.isError) return <p className="form-error">{stats.error.message}</p>;
  const data = stats.data!;
  const chart = data.new_per_week.map((week) => ({ label: formatDay(week.week_start), count: week.count }));
  const total = data.count_by_status.reduce((sum, item) => sum + item.count, 0);

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <p className="eyebrow">This desk</p>
          <h1>Enquiries</h1>
        </div>
        <p className="metric-total">{total} open and closed</p>
      </header>
      <section className="status-grid">
        {data.count_by_status.map((item) => (
          <article key={item.status} className="stat-card">
            <span className={pillClass(item.status)}>{item.status}</span>
            <strong>{item.count}</strong>
          </article>
        ))}
      </section>
      <section className="split">
        <article className="panel">
          <h2>New enquiries, last 8 weeks</h2>
          <div className="chart">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={chart}>
                <CartesianGrid stroke="#eadfce" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: "#5c6573", fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#5c6573", fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#9c4221" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
        <article className="panel">
          <h2>Top courses</h2>
          <ol className="rank-list">
            {data.top_courses.map((course) => (
              <li key={course.course}>
                <span>{course.course}</span>
                <strong>{course.count}</strong>
              </li>
            ))}
          </ol>
          <p className="average">
            {data.average_days_new_to_applied === null
              ? "No enquiry has reached applied yet."
              : `${data.average_days_new_to_applied} days from new to applied, across ${data.new_to_applied_sample_size} enquiries.`}
          </p>
        </article>
      </section>
    </div>
  );
}
