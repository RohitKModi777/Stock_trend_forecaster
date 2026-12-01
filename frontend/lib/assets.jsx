export const BENCHMARKS = {
  AAPL: { name: "Apple Inc.", exchange: "NASDAQ", currency: "$", type: "Tech Giant" },
  MSFT: { name: "Microsoft Corporation", exchange: "NASDAQ", currency: "$", type: "Cloud & Software" },
  NVDA: { name: "NVIDIA Corporation", exchange: "NASDAQ", currency: "$", type: "AI & Semiconductor" },
  GOOGL: { name: "Alphabet Inc.", exchange: "NASDAQ", currency: "$", type: "Search & Cloud" },
  AMZN: { name: "Amazon.com Inc.", exchange: "NASDAQ", currency: "$", type: "E-Commerce & Cloud" },
  TSLA: { name: "Tesla Inc.", exchange: "NASDAQ", currency: "$", type: "EV & Clean Energy" },
  META: { name: "Meta Platforms Inc.", exchange: "NASDAQ", currency: "$", type: "Social Tech" },
  NFLX: { name: "Netflix Inc.", exchange: "NASDAQ", currency: "$", type: "Streaming Media" },
  AMD: { name: "Advanced Micro Devices", exchange: "NASDAQ", currency: "$", type: "Semiconductor" },
  SPY: { name: "SPDR S&P 500 ETF Trust", exchange: "NYSE Arca", currency: "$", type: "Market Index ETF" },
  QQQ: { name: "Invesco QQQ Trust", exchange: "NASDAQ", currency: "$", type: "Nasdaq 100 ETF" },
  "RELIANCE.NS": { name: "Reliance Industries Ltd.", exchange: "NSE", currency: "₹", type: "Energy & Conglomerate" },
  "TCS.NS": { name: "Tata Consultancy Services", exchange: "NSE", currency: "₹", type: "IT & Tech Consulting" },
  "HDFCBANK.NS": { name: "HDFC Bank Limited", exchange: "NSE", currency: "₹", type: "Private Banking" },
  "INFY.NS": { name: "Infosys Limited", exchange: "NSE", currency: "₹", type: "Enterprise IT Services" },
  "ICICIBANK.NS": { name: "ICICI Bank Limited", exchange: "NSE", currency: "₹", type: "Commercial Banking" },
  "SBIN.NS": { name: "State Bank of India", exchange: "NSE", currency: "₹", type: "Public Sector Banking" },
  "TMPV.NS": { name: "Tata Motors Passenger Vehicles", exchange: "NSE", currency: "₹", type: "Automobile & EV" },
  "ITC.NS": { name: "ITC Limited", exchange: "NSE", currency: "₹", type: "Consumer Goods / FMCG" },
  "BHARTIARTL.NS": { name: "Bharti Airtel Limited", exchange: "NSE", currency: "₹", type: "Telecommunications" },
  "WIPRO.NS": { name: "Wipro Limited", exchange: "NSE", currency: "₹", type: "Global IT Services" },
  "BAJFINANCE.NS": { name: "Bajaj Finance Limited", exchange: "NSE", currency: "₹", type: "NBFC & Lending" },
  "BTC-USD": { name: "Bitcoin USD", exchange: "Crypto", currency: "$", type: "Digital Currency" },
};

export const MODEL_BLEND = [
  {
    key: "timesfm",
    label: "TimesFM 3.0",
    weight: 40,
    detail: "Google TimesFM 3.0 time-series foundation model with 512-horizon patch tokenization, zero-shot autoregressive prediction, and volatility scaling.",
  },
  {
    key: "lstm",
    label: "LSTM",
    weight: 35,
    detail: "Trained 60-day sequence deep neural network (lstm_model.keras) predicting non-linear temporal dynamics and momentum continuation.",
  },
  {
    key: "arima",
    label: "ARIMA",
    weight: 25,
    detail: "Trained autoregressive integrated moving average (arima_model.pkl) capturing mean-reverting trend drift and stationary price variance.",
  },
];

export const DISCLAIMER =
  "Model output is a research estimate of the next session close. It is not investment advice, a solicitation, or a guarantee of any result.";

export function benchmarkName(ticker) {
  return BENCHMARKS[ticker]?.name || "Custom symbol";
}
