import { OverviewView } from "../../components/OverviewView";

export const metadata = {
  title: "Overview",
  description: "Quote, session range, recent closes, and the next-session blend for the selected symbol.",
};

export default function OverviewPage() {
  return <OverviewView />;
}
