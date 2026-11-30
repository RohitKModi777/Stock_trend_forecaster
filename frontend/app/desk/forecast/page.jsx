import { ForecastView } from "../../../components/ForecastView";

export const metadata = {
  title: "Forecast",
  description: "Ensemble next close, model prints, confidence corridor, and factor notes.",
};

export default function ForecastPage() {
  return <ForecastView />;
}
