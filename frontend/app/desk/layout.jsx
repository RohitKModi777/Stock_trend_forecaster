import { Suspense } from "react";
import { DeskShell } from "../../components/DeskShell";

export default function DeskLayout({ children }) {
  return (
    <Suspense fallback={<div className="boot"><p>Opening the desk…</p></div>}>
      <DeskShell>{children}</DeskShell>
    </Suspense>
  );
}
