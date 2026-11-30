"use client";

import { AdminView } from "../../../components/AdminView";
import { useAuth } from "../../../components/AuthProvider";

export default function Page() {
  const { user } = useAuth();
  if (user?.role !== "ADMIN") {
    return <p className="muted">This area is limited to administrators.</p>;
  }
  return <AdminView />;
}
