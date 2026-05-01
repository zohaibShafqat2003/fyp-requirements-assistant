import type { Metadata } from "next";
import { Space_Grotesk, IBM_Plex_Sans, IBM_Plex_Mono } from "next/font/google";
import { ThemeProvider } from "@/components/ThemeProvider";
import { NavBar } from "@/components/NavBar";
import { ThemeToggleFab } from "@/components/ThemeToggleFab";
import "./globals.css";

const ibmPlexSans = IBM_Plex_Sans({
  variable: "--font-sans",
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
});
const spaceGrotesk = Space_Grotesk({
  variable: "--font-display",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});
const ibmPlexMono = IBM_Plex_Mono({
  variable: "--font-mono",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  title: "AIMARES — AI Requirements Assistant",
  description: "Requirements Intelligence Form — Transform project context into structured, verifiable requirements.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className={`${ibmPlexSans.variable} ${spaceGrotesk.variable} ${ibmPlexMono.variable} font-sans antialiased h-screen overflow-hidden bg-page text-text-1`} suppressHydrationWarning>
        <ThemeProvider>
          <div className="flex flex-col h-full">
            <NavBar />
            <div className="flex-1 overflow-hidden">
              {children}
            </div>
            <ThemeToggleFab />
          </div>
        </ThemeProvider>
      </body>
    </html>
  );
}
