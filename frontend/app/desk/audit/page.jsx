import { AuditView } from "../../../components/AuditView";

export const metadata = {
  title: "Audit trail",
  description: "Recent forecasts compared with settled closes.",
};

export default function AuditPage() {
  return <AuditView />;
}
