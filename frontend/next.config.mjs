/** @type {import('next').NextConfig} */
const nextConfig = {
  // Allow .jsx files as page/route/layout files in the App Router
  pageExtensions: ["jsx", "js", "tsx", "ts"],
  // The forecast route refits models on every call. Strict mode would issue that work twice in development.
  reactStrictMode: false,
};

export default nextConfig;
