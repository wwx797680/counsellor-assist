import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { enquiryFacets, listEnquiries } from "../api";
import { formatDay, pillClass } from "../format";

const PAGE_SIZE = "8";

export function EnquiriesPage() {
  const [params, setParams] = useSearchParams();
  const facets = useQuery({ queryKey: ["facets"], queryFn: enquiryFacets });
  const query = new URLSearchParams(params);
  if (!query.get("page")) query.set("page", "1");
  query.set("page_size", PAGE_SIZE);
  const enquiries = useQuery({
    queryKey: ["enquiries", query.toString()],
    queryFn: () => listEnquiries(query),
  });

  function update(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  const page = Number(params.get("page") || "1");
  const total = enquiries.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / Number(PAGE_SIZE)));

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <p className="eyebrow">Students</p>
          <h1>Enquiries</h1>
        </div>
        <Link className="button" to="/enquiries/new">
          New enquiry
        </Link>
      </header>
      <div className="filters">
        <input
          placeholder="Search name or email"
          value={params.get("q") ?? ""}
          onChange={(event) => update("q", event.target.value)}
        />
        <select value={params.get("status") ?? ""} onChange={(event) => update("status", event.target.value)}>
          <option value="">All statuses</option>
          {facets.data?.statuses.map((status) => (
            <option key={status} value={status}>
              {status}
            </option>
          ))}
        </select>
        <select value={params.get("course") ?? ""} onChange={(event) => update("course", event.target.value)}>
          <option value="">All courses</option>
          {facets.data?.courses.map((course) => (
            <option key={course} value={course}>
              {course}
            </option>
          ))}
        </select>
        <select
          value={params.get("nationality") ?? ""}
          onChange={(event) => update("nationality", event.target.value)}
        >
          <option value="">All nationalities</option>
          {facets.data?.nationalities.map((nationality) => (
            <option key={nationality} value={nationality}>
              {nationality}
            </option>
          ))}
        </select>
        <select
          value={params.get("assigned_counsellor_id") ?? ""}
          onChange={(event) => update("assigned_counsellor_id", event.target.value)}
        >
          <option value="">All counsellors</option>
          {facets.data?.counsellors.map((counsellor) => (
            <option key={counsellor.id} value={counsellor.id}>
              {counsellor.name}
            </option>
          ))}
        </select>
        <input
          type="date"
          value={params.get("date_from") ?? ""}
          onChange={(event) => update("date_from", event.target.value)}
          aria-label="From date"
        />
        <input
          type="date"
          value={params.get("date_to") ?? ""}
          onChange={(event) => update("date_to", event.target.value)}
          aria-label="To date"
        />
      </div>
      {enquiries.isLoading && <p className="muted">Loading enquiries…</p>}
      {enquiries.isError && <p className="form-error">{enquiries.error.message}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Student</th>
              <th>Course</th>
              <th>Intake</th>
              <th>Nationality</th>
              <th>Status</th>
              <th>Counsellor</th>
              <th>Opened</th>
            </tr>
          </thead>
          <tbody>
            {enquiries.data?.items.map((enquiry) => (
              <tr key={enquiry.id}>
                <td>
                  <Link to={`/enquiries/${enquiry.id}`}>{enquiry.student_name}</Link>
                  <small>{enquiry.email}</small>
                </td>
                <td>{enquiry.course}</td>
                <td>{enquiry.intake}</td>
                <td>{enquiry.nationality}</td>
                <td>
                  <span className={pillClass(enquiry.status)}>{enquiry.status}</span>
                </td>
                <td>{enquiry.assigned_counsellor_name}</td>
                <td>{formatDay(enquiry.created_at.slice(0, 10))}</td>
              </tr>
            ))}
            {enquiries.data?.items.length === 0 && (
              <tr>
                <td colSpan={7} className="muted">
                  No enquiries match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="pager">
        <button type="button" className="ghost" disabled={page <= 1} onClick={() => update("page", String(page - 1))}>
          Previous
        </button>
        <span>
          Page {page} of {pages}
        </span>
        <button
          type="button"
          className="ghost"
          disabled={page >= pages}
          onClick={() => update("page", String(page + 1))}
        >
          Next
        </button>
      </div>
    </div>
  );
}
