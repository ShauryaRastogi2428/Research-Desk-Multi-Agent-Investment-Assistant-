import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "The Research Desk — Multi-Agent Investment Intelligence",
  description:
    "Evidence-grounded multi-agent investment research, contradiction detection, and Bull-vs-Bear debate engine.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={inter.className}>
      <body className="min-h-screen bg-[#0b0d18] text-slate-100 antialiased">
        {children}
      </body>
    </html>
  );
}
