const backend = (process.env.API_BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
export default {
  async rewrites() { return [{ source: "/api/:path*", destination: backend + "/:path*" }]; },
  poweredByHeader: false,
  async headers() { return [{source:"/:path*",headers:[
    {key:"X-Content-Type-Options",value:"nosniff"},
    {key:"X-Frame-Options",value:"DENY"},
    {key:"Referrer-Policy",value:"no-referrer"}
  ]}]; }
};
