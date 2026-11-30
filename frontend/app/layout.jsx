import { Newsreader, Outfit } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "../components/AuthProvider";

const outfit = Outfit({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const newsreader = Newsreader({
  subsets: ["latin"],
  variable: "--font-serif",
  display: "swap",
});

export const metadata = {
  title: {
    default: "StockTrend",
    template: "%s · StockTrend",
  },
  description:
    "Next-session stock forecasts from an LSTM, gradient boosting, ridge, and ARIMA blend, with the audit trail beside the number.",
  icons: {
    icon: "/icon.svg",
  },
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0c1219",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${outfit.variable} ${newsreader.variable}`} suppressHydrationWarning>
      <head>
        <script
          id="theme-boot"
          dangerouslySetInnerHTML={{
            __html: `try{document.documentElement.dataset.theme=localStorage.getItem("st-theme")||"dark";}catch(e){document.documentElement.dataset.theme="dark";}`,
          }}
        />
      </head>
      <body suppressHydrationWarning>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
