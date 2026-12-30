import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AlphaDesk AI",
  description: "Personal Multi-Agent Trading Command Center",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#0B0E14] text-gray-100 antialiased">
        {children}
      </body>
    </html>
  );
}
