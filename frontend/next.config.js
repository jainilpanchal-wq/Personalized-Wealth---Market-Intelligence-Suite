/** @type {import('next').NextConfig} */
const nextConfig = {
  env: {
    // Empty string = use relative paths through nginx reverse proxy
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || '',
  },
  reactStrictMode: true,
  poweredByHeader: false,
  compress: true,
  output: 'standalone', // Required for Docker deployment
}

module.exports = nextConfig
