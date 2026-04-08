/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Enable App Router
  experimental: {
    // Optimized for Arabic RTL
  },
  // Proxy API requests to backend
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://localhost:8015/api/:path*',
      },
    ];
  },
};

module.exports = nextConfig;
