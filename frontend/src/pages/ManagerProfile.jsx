import { useEffect, useState } from "react";

import api, { getErrorMessage } from "../services/api";
import { ROLE_LABELS } from "../routes/roleRoutes";

const dateTime = (value) => (value ? new Date(value).toLocaleString() : "—");

export default function ManagerProfile() {
  const [profile, setProfile] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get("/managers/me/");
        setProfile(data);
      } catch (err) {
        setError(getErrorMessage(err));
      }
    })();
  }, []);

  return (
    <>
      <h2 className="mb-4">My Profile</h2>

      {!profile ? (
        <p className="text-muted">{error || "Loading…"}</p>
      ) : (
        <div className="row g-3">
          <div className="col-12 col-lg-6">
            <div className="card shadow-sm h-100">
              <div className="card-body">
                <h5 className="mb-3">Account</h5>
                <dl className="row mb-0">
                  <dt className="col-5">Username</dt>
                  <dd className="col-7">{profile.username}</dd>

                  <dt className="col-5">Full Name</dt>
                  <dd className="col-7">
                    {`${profile.first_name} ${profile.last_name}`.trim() || "—"}
                  </dd>

                  <dt className="col-5">Email</dt>
                  <dd className="col-7 text-break">{profile.email || "—"}</dd>

                  <dt className="col-5">Phone</dt>
                  <dd className="col-7">{profile.phone_number || "—"}</dd>

                  <dt className="col-5">Role</dt>
                  <dd className="col-7">{ROLE_LABELS[profile.role]}</dd>

                  <dt className="col-5">Date Joined</dt>
                  <dd className="col-7">{dateTime(profile.date_joined)}</dd>

                  <dt className="col-5">Last Login</dt>
                  <dd className="col-7">{dateTime(profile.last_login)}</dd>

                  <dt className="col-5">Manager Since</dt>
                  <dd className="col-7">{dateTime(profile.created_at)}</dd>

                  <dt className="col-5">Created By</dt>
                  <dd className="col-7">{profile.created_by_admin_name || "—"}</dd>
                </dl>
              </div>
            </div>
          </div>

          <div className="col-12 col-lg-6">
            <div className="card shadow-sm h-100">
              <div className="card-body">
                <h5 className="mb-3">My Team ({profile.team_count})</h5>

                {profile.team.length === 0 ? (
                  <p className="text-muted mb-0">No staff assigned yet</p>
                ) : (
                  <table className="table table-sm align-middle mb-0">
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Designation</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {profile.team.map((member) => (
                        <tr key={member.id}>
                          <td>{member.full_name}</td>
                          <td>{member.designation}</td>
                          <td>
                            <span
                              className={`badge ${
                                member.status === "ACTIVE" ? "bg-success" : "bg-secondary"
                              }`}
                            >
                              {member.status === "ACTIVE" ? "Active" : "Inactive"}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
