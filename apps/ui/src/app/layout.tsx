import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "AIMARES — AI Requirements Assistant",
  description: "Multi-agent requirements engineering system",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased bg-gray-50 min-h-screen`}
      >
        <nav className="bg-white border-b border-gray-200 px-6 py-3">
          <div className="max-w-4xl mx-auto flex items-center justify-between">
            <a href="/" className="text-lg font-bold text-gray-900">
              🧠 AIMARES
            </a>
            <div className="flex gap-4 text-sm">
              <a href="/" className="text-gray-600 hover:text-gray-900">
                Home
              </a>
              <a href="/sessions/demo" className="text-indigo-600 hover:text-indigo-800 font-medium">
                L1 DDA Preview
              </a>
            </div>
          </div>
        </nav>
        {children}
      </body>
    </html>
  );
}
